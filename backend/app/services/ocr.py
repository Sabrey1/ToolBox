import logging
import os
import re
import shutil
import struct
import threading
import time
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

import pytesseract
from PIL import Image, ImageFilter, ImageOps, UnidentifiedImageError

from app.config import (
    DEFAULT_TESSDATA_DIR,
    Settings,
    discover_tesseract_cmd,
    get_settings,
)
from app.services import khmer_ocr
from app.services.khmer_ocr import sanitize_text_line

logger = logging.getLogger(__name__)

OCR_MAX_BYTES = 10 * 1024 * 1024
OCR_MAX_PIXELS = 25_000_000
OCR_TIMEOUT_SECONDS = 45
OCR_OSD_TIMEOUT_SECONDS = 10
OCR_OSD_MIN_CONFIDENCE = 1.0
OCR_MAX_CONCURRENT_JOBS = 2

_OCR_SLOTS = threading.BoundedSemaphore(OCR_MAX_CONCURRENT_JOBS)

ALLOWED_IMAGE_FORMATS = {"PNG", "JPEG", "WEBP", "BMP", "TIFF"}
AUTO_LANGUAGE_CODE = "auto"


@dataclass(frozen=True)
class OcrLanguage:
    code: str
    label: str
    pack_codes: tuple[str, ...] = ()

    @property
    def lang_arg(self) -> str:
        return "+".join(self.pack_codes or (self.code,))


SUPPORTED_LANGUAGES: tuple[OcrLanguage, ...] = (
    OcrLanguage("eng", "English"),
    OcrLanguage("khm", "Khmer"),
    OcrLanguage("chi_sim", "Chinese (Simplified)"),
    OcrLanguage("chi_tra", "Chinese (Traditional)"),
    OcrLanguage("jpn", "Japanese"),
    OcrLanguage("kor", "Korean"),
    OcrLanguage("vie", "Vietnamese"),
    OcrLanguage("tha", "Thai"),
    OcrLanguage("fra", "French"),
    OcrLanguage("deu", "German"),
    OcrLanguage("spa", "Spanish"),
    OcrLanguage("por", "Portuguese"),
    OcrLanguage("ita", "Italian"),
    OcrLanguage("ind", "Indonesian"),
    OcrLanguage("rus", "Russian"),
    OcrLanguage("ara", "Arabic"),
    OcrLanguage("hin", "Hindi"),
)
KHMER_ENGLISH_LANGUAGE = OcrLanguage(
    "khm+eng", "Khmer + English", pack_codes=("khm", "eng")
)
LANGUAGE_OPTIONS: tuple[OcrLanguage, ...] = (
    KHMER_ENGLISH_LANGUAGE,
    *SUPPORTED_LANGUAGES,
)
LANGUAGE_BY_CODE = {language.code: language for language in LANGUAGE_OPTIONS}

LATIN_AND_KHMER_CODES = ("eng", "khm", "fra", "deu", "spa", "por", "ita", "ind", "vie")
LATIN_AND_KHMER_LANG_ARG = "+".join(LATIN_AND_KHMER_CODES)
ALL_LANGUAGES_LANG_ARG = "+".join(language.code for language in SUPPORTED_LANGUAGES)
AUTO_LANGUAGE_LABEL = f"Auto-detect (all {len(SUPPORTED_LANGUAGES)} languages)"
AUTO_LATIN_LABEL = "Auto-detected: Latin script"
AUTO_KHMER_LABEL = "Auto-detected: Khmer + English"
OCR_LATIN_MIN_CONFIDENCE = 75.0
OCR_KHMER_MIN_CONFIDENCE = 30.0
OCR_KHMER_MIN_CHARS = 5
OCR_AUTO_ROTATION_QUALITY_MARGIN = 5.0
OCR_ENHANCE_MAX_SHORT_SIDE = 140
OCR_ENHANCE_MAX_LONG_SIDE = 1400
OCR_ENHANCE_SCALE = 2
OCR_ENHANCE_THRESHOLD = 150
OCR_KHMER_SPACE_PENALTY = 0.75


class OcrError(Exception):
    """Base class for OCR failures that are safe to describe to the user."""


class OcrInvalidLanguageError(OcrError):
    pass


class OcrInvalidImageError(OcrError):
    pass


class OcrImageTooLargeError(OcrError):
    pass


class OcrUnavailableError(OcrError):
    pass


class OcrTimeoutError(OcrError):
    pass


class OcrBusyError(OcrError):
    pass


class OcrEngineError(OcrError):
    pass


@dataclass(frozen=True)
class OcrResult:
    text: str
    language: str
    language_label: str
    auto_detected: bool
    processing_ms: int
    image_width: int
    image_height: int


def normalize_language(language: str | None) -> str:
    normalized = (language or AUTO_LANGUAGE_CODE).strip().lower()
    if normalized in ("", AUTO_LANGUAGE_CODE):
        return AUTO_LANGUAGE_CODE
    if normalized not in LANGUAGE_BY_CODE:
        raise OcrInvalidLanguageError("Unsupported OCR language")
    return normalized


def _open_image(image_bytes: bytes) -> Image.Image:
    if not image_bytes:
        raise OcrInvalidImageError("The uploaded file is empty")
    if len(image_bytes) > OCR_MAX_BYTES:
        raise OcrImageTooLargeError("Image must be 10 MB or smaller")

    try:
        image = Image.open(BytesIO(image_bytes))
    except Image.DecompressionBombError as exc:
        raise OcrInvalidImageError("Image dimensions are too large") from exc
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
        EOFError,
    ) as exc:
        raise OcrInvalidImageError("The uploaded file is not a valid image") from exc

    if image.format not in ALLOWED_IMAGE_FORMATS:
        raise OcrInvalidImageError(
            "Unsupported image format. Use PNG, JPG, WebP, BMP, or TIFF"
        )

    if getattr(image, "n_frames", 1) > 1:
        raise OcrInvalidImageError("Animated or multi-page images are not supported")

    width, height = image.size
    if width <= 0 or height <= 0 or width * height > OCR_MAX_PIXELS:
        raise OcrInvalidImageError("Image dimensions are too large")

    try:
        image.load()
        image = ImageOps.exif_transpose(image)
        if image.mode in ("RGBA", "LA") or (
            image.mode == "P" and "transparency" in image.info
        ):
            rgba = image.convert("RGBA")
            background = Image.new("RGB", rgba.size, "white")
            background.paste(rgba, mask=rgba.getchannel("A"))
            image = background
        elif image.mode != "RGB":
            image = image.convert("RGB")
    except (
        OSError,
        ValueError,
        SyntaxError,
        EOFError,
        struct.error,
        Image.DecompressionBombError,
    ) as exc:
        raise OcrInvalidImageError("The uploaded file is not a valid image") from exc

    return image


def _resolve_runtime(settings: Settings, language: str) -> tuple[str, Path]:
    cmd = settings.tesseract_cmd or discover_tesseract_cmd()
    if not cmd or not (Path(cmd).is_file() or shutil.which(cmd)):
        raise OcrUnavailableError("OCR engine is not installed")

    tessdata_dir = Path(settings.tessdata_dir or DEFAULT_TESSDATA_DIR)
    if not tessdata_dir.is_dir():
        raise OcrUnavailableError("OCR language data is missing")

    language_codes = (
        tuple(language_option.code for language_option in SUPPORTED_LANGUAGES)
        if language == AUTO_LANGUAGE_CODE
        else (LANGUAGE_BY_CODE[language].pack_codes or (language,))
    )
    for code in language_codes:
        if not (tessdata_dir / f"{code}.traineddata").is_file():
            raise OcrUnavailableError(f"OCR language data is missing for {code}")

    # These variables are inherited by Tesseract's subprocesses, so paths with
    # spaces work without passing a quoted --tessdata-dir through pytesseract,
    # and each OCR job uses a single native thread.
    os.environ["TESSDATA_PREFIX"] = str(tessdata_dir)
    os.environ["OMP_THREAD_LIMIT"] = "1"
    pytesseract.pytesseract.tesseract_cmd = cmd
    return cmd, tessdata_dir


def _detect_rotation(image: Image.Image) -> int:
    try:
        osd = pytesseract.image_to_osd(
            image,
            timeout=OCR_OSD_TIMEOUT_SECONDS,
        )
    except Exception:
        return 0

    rotate = 0
    confidence = 0.0
    for line in str(osd).splitlines():
        if line.startswith("Rotate:"):
            try:
                rotate = int(line.split(":", 1)[1].strip())
            except ValueError:
                rotate = 0
        elif line.startswith("Orientation confidence:"):
            try:
                confidence = float(line.split(":", 1)[1].strip())
            except ValueError:
                confidence = 0.0

    if rotate in (90, 180, 270) and confidence >= OCR_OSD_MIN_CONFIDENCE:
        return rotate
    return 0


def _clean_text(text: str | None) -> str:
    cleaned = (text or "").replace("\x0c", "").replace("\r\n", "\n").replace("\r", "\n")
    lines: list[str] = []
    previous_blank = False
    for raw_line in cleaned.split("\n"):
        line = sanitize_text_line(raw_line)
        is_blank = not line
        if is_blank and (previous_blank or not lines):
            continue
        lines.append(line)
        previous_blank = is_blank
    while lines and not lines[-1]:
        lines.pop()
    text = "\n".join(lines)
    text = re.sub(r"\(\s+", "(", text)
    return re.sub(r"\s+\)", ")", text)


_TESSERACT_FAILURES = (
    pytesseract.TesseractNotFoundError,
    pytesseract.TesseractError,
    RuntimeError,
    OSError,
)


def _translate_tesseract_exception(exc: Exception) -> OcrError:
    if isinstance(exc, pytesseract.TesseractNotFoundError):
        return OcrUnavailableError("OCR engine is not installed")
    if isinstance(exc, pytesseract.TesseractError):
        message = str(exc).lower()
        if (
            "failed loading language" in message
            or "couldn't load any languages" in message
            or "error opening data file" in message
        ):
            return OcrUnavailableError("OCR language data is missing")
        return OcrEngineError("OCR engine could not read this image")
    if isinstance(exc, RuntimeError) and "timeout" in str(exc).lower():
        return OcrTimeoutError("OCR timed out while reading the image")
    return OcrEngineError("OCR engine could not read this image")


def _run_tesseract(image: Image.Image, language_arg: str, config: str) -> str:
    try:
        return pytesseract.image_to_string(
            image,
            lang=language_arg,
            config=config,
            timeout=OCR_TIMEOUT_SECONDS,
        )
    except _TESSERACT_FAILURES as exc:
        raise _translate_tesseract_exception(exc) from exc


def _is_khmer_letter(char: str) -> bool:
    code = ord(char)
    return 0x1780 <= code <= 0x17D3 or code in (0x17DC, 0x17DD)


def _khmer_internal_space_count(text: str) -> int:
    count = 0
    for match in re.finditer(r"\s+", text):
        before = text[: match.start()].rstrip()
        after = text[match.end() :].lstrip()
        if before and after and _is_khmer_letter(before[-1]) and _is_khmer_letter(after[0]):
            count += 1
    return count


def _visible_character_count(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def _khmer_letter_count(text: str) -> int:
    return sum(1 for char in text if _is_khmer_letter(char))


def _candidate_quality(text: str, confidence: float) -> float:
    return confidence - OCR_KHMER_SPACE_PENALTY * _khmer_internal_space_count(text)


def _should_try_enhanced_khmer_english(image: Image.Image, language: str) -> bool:
    if language != KHMER_ENGLISH_LANGUAGE.code:
        return False
    short_side, long_side = sorted(image.size)
    return (
        short_side <= OCR_ENHANCE_MAX_SHORT_SIDE
        and long_side <= OCR_ENHANCE_MAX_LONG_SIDE
    )


def _enhance_khmer_english_image(image: Image.Image) -> Image.Image:
    gray = ImageOps.grayscale(image)
    scaled = gray.resize(
        (image.width * OCR_ENHANCE_SCALE, image.height * OCR_ENHANCE_SCALE),
        Image.Resampling.LANCZOS,
    )
    contrast = ImageOps.autocontrast(scaled)
    denoised = contrast.filter(ImageFilter.MedianFilter(3))
    return denoised.point(
        lambda pixel: 255 if pixel > OCR_ENHANCE_THRESHOLD else 0
    )


def _run_tesseract_data(
    image: Image.Image, language_arg: str, config: str
) -> tuple[str, float]:
    """Run OCR once and return reconstructed text plus average word confidence."""
    try:
        data = pytesseract.image_to_data(
            image,
            lang=language_arg,
            config=config,
            output_type=pytesseract.Output.DICT,
            timeout=OCR_TIMEOUT_SECONDS,
        )
    except _TESSERACT_FAILURES as exc:
        raise _translate_tesseract_exception(exc) from exc

    texts = data.get("text") or []
    confidences = data.get("conf") or []
    blocks = data.get("block_num") or []
    paragraphs = data.get("par_num") or []
    line_numbers = data.get("line_num") or []

    line_texts: list[str] = []
    current_key = None
    current_words: list[str] = []
    confidence_values: list[float] = []

    for index, raw_word in enumerate(texts):
        word = (raw_word or "").strip()
        if not word:
            continue
        key = (
            blocks[index] if index < len(blocks) else 0,
            paragraphs[index] if index < len(paragraphs) else 0,
            line_numbers[index] if index < len(line_numbers) else 0,
        )
        if current_key is not None and key != current_key:
            line_texts.append(" ".join(current_words))
            current_words = []
        current_key = key
        current_words.append(word)

        try:
            confidence = float(confidences[index])
        except (IndexError, TypeError, ValueError):
            confidence = -1.0
        if confidence >= 0:
            confidence_values.append(confidence)

    if current_words:
        line_texts.append(" ".join(current_words))

    average_confidence = (
        sum(confidence_values) / len(confidence_values) if confidence_values else 0.0
    )
    return "\n".join(line_texts), average_confidence


def _try_khmer_ocr(image: Image.Image) -> khmer_ocr.KhmerOcrResult | None:
    """Run the dedicated Chakkhu engine, returning None when unavailable or empty."""
    try:
        result = khmer_ocr.recognize_khmer(image)
        if not result.text.strip():
            return None
        return result
    except khmer_ocr.KhmerOcrUnavailableError as exc:
        logger.info("Khmer OCR model unavailable; using Tesseract fallback: %s", exc)
        return None
    except khmer_ocr.KhmerOcrError as exc:
        logger.warning("Khmer OCR failed; using Tesseract fallback: %s", exc)
        return None
    except Exception:
        logger.exception("Unexpected Khmer OCR error; using Tesseract fallback")
        return None


def _run_khmer_english_ocr(image: Image.Image, config: str) -> str:
    language_arg = KHMER_ENGLISH_LANGUAGE.lang_arg
    baseline_text, baseline_confidence = _run_tesseract_data(
        image, language_arg, config
    )
    if not _should_try_enhanced_khmer_english(image, KHMER_ENGLISH_LANGUAGE.code):
        return baseline_text

    try:
        enhanced_text, enhanced_confidence = _run_tesseract_data(
            _enhance_khmer_english_image(image), language_arg, config
        )
    except OcrError:
        return baseline_text

    if (
        _visible_character_count(enhanced_text) >= _visible_character_count(baseline_text)
        and _candidate_quality(enhanced_text, enhanced_confidence)
        > _candidate_quality(baseline_text, baseline_confidence)
    ):
        return enhanced_text
    return baseline_text


def _is_credible_auto_candidate(text: str, confidence: float) -> bool:
    """True when a first-pass result looks like real Latin or Khmer text."""
    if _visible_character_count(text) < 1:
        return False
    if (
        _khmer_letter_count(text) >= OCR_KHMER_MIN_CHARS
        and confidence >= OCR_KHMER_MIN_CONFIDENCE
    ):
        return True
    return confidence >= OCR_LATIN_MIN_CONFIDENCE


def _run_auto_first_pass(
    image: Image.Image, rotation: int, config: str
) -> tuple[Image.Image, str, float]:
    """Trust OSD rotation unless the upright image has clearly better real text.

    Non-Latin scripts (for example rotated Chinese/Japanese/Korean) produce
    low-confidence transliteration in the Latin+Khmer first pass for both
    orientations. In that case OSD stays authoritative so the all-language
    fallback still receives the correctly rotated image.
    """
    if not rotation:
        text, confidence = _run_tesseract_data(
            image, LATIN_AND_KHMER_LANG_ARG, config
        )
        return image, text, confidence

    rotated_image = image.rotate(-rotation, expand=True)
    rotated_text, rotated_confidence = _run_tesseract_data(
        rotated_image, LATIN_AND_KHMER_LANG_ARG, config
    )
    upright_text, upright_confidence = _run_tesseract_data(
        image, LATIN_AND_KHMER_LANG_ARG, config
    )

    rotated_credible = _is_credible_auto_candidate(
        rotated_text, rotated_confidence
    )
    upright_credible = _is_credible_auto_candidate(
        upright_text, upright_confidence
    )
    upright_clearly_better = (
        _visible_character_count(upright_text)
        >= _visible_character_count(rotated_text)
        and _candidate_quality(upright_text, upright_confidence)
        > _candidate_quality(rotated_text, rotated_confidence)
        + OCR_AUTO_ROTATION_QUALITY_MARGIN
    )
    if upright_credible and (not rotated_credible or upright_clearly_better):
        return image, upright_text, upright_confidence
    return rotated_image, rotated_text, rotated_confidence


def run_ocr(
    image_bytes: bytes,
    language: str | None = AUTO_LANGUAGE_CODE,
    settings: Settings | None = None,
) -> OcrResult:
    settings = settings or get_settings()
    normalized_language = normalize_language(language)
    if not _OCR_SLOTS.acquire(blocking=False):
        raise OcrBusyError("OCR is busy right now. Please try again in a moment.")
    try:
        return _run_ocr_with_slot(image_bytes, normalized_language, settings)
    finally:
        _OCR_SLOTS.release()


def _run_ocr_with_slot(
    image_bytes: bytes,
    normalized_language: str,
    settings: Settings,
) -> OcrResult:
    started = time.perf_counter()

    image = _open_image(image_bytes)
    _resolve_runtime(settings, normalized_language)

    rotation = _detect_rotation(image)
    manual_khmer = normalized_language in ("khm", KHMER_ENGLISH_LANGUAGE.code)
    config = "--psm 3"

    if normalized_language == AUTO_LANGUAGE_CODE:
        auto_detected = True
        image, first_text, first_confidence = _run_auto_first_pass(
            image, rotation, config
        )
        khmer_chars = _khmer_letter_count(first_text)

        if (
            khmer_chars >= OCR_KHMER_MIN_CHARS
            and first_confidence >= OCR_KHMER_MIN_CONFIDENCE
        ):
            khmer_result = _try_khmer_ocr(image)
            raw_text = khmer_result.text if khmer_result is not None else first_text
            language_label = AUTO_KHMER_LABEL
        elif first_confidence >= OCR_LATIN_MIN_CONFIDENCE:
            raw_text = first_text
            language_label = AUTO_LATIN_LABEL
        else:
            raw_text = _run_tesseract(image, ALL_LANGUAGES_LANG_ARG, config)
            language_label = AUTO_LANGUAGE_LABEL
    else:
        auto_detected = False
        if rotation and not manual_khmer:
            image = image.rotate(-rotation, expand=True)
        selected_language = LANGUAGE_BY_CODE[normalized_language]
        language_label = selected_language.label
        if manual_khmer:
            khmer_result = _try_khmer_ocr(image)
            if khmer_result is not None:
                raw_text = khmer_result.text
            elif normalized_language == KHMER_ENGLISH_LANGUAGE.code:
                raw_text = _run_khmer_english_ocr(image, config)
            else:
                raw_text = _run_tesseract(image, "khm", config)
        else:
            raw_text = _run_tesseract(image, selected_language.lang_arg, config)

    cleaned_text = _clean_text(raw_text)
    elapsed_ms = max(0, round((time.perf_counter() - started) * 1000))

    return OcrResult(
        text=cleaned_text,
        language=normalized_language,
        language_label=language_label,
        auto_detected=auto_detected,
        processing_ms=elapsed_ms,
        image_width=image.width,
        image_height=image.height,
    )
