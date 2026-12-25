import os
import shutil
import struct
import threading
import zlib
from dataclasses import replace
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont, features
from pytesseract import TesseractError

from app.config import DEFAULT_TESSDATA_DIR, discover_tesseract_cmd
from app.services import khmer_ocr
from app.services import ocr as ocr_service
from app.services.ocr import (
    AUTO_KHMER_LABEL,
    AUTO_LANGUAGE_LABEL,
    AUTO_LATIN_LABEL,
    OcrBusyError,
    OcrEngineError,
    OcrImageTooLargeError,
    OcrInvalidImageError,
    OcrInvalidLanguageError,
    OcrTimeoutError,
    OcrUnavailableError,
    normalize_language,
    run_ocr,
)

_REAL_KHMER_RECOGNIZE = khmer_ocr.recognize_khmer
KHMER_ASSET = Path(__file__).parent / "assets" / "khmer_sample.png"
KHMER_EXPECTED_LINES = (
    "កម្ពុជាជាប្រទេសស្រស់ស្អាត",
    "យើងអាចបម្លែងរូបភាពទៅជាអក្សរ",
    "សួស្តីពី ToolBox",
    "ភាសាខ្មែរមានអក្សរស្រស់ស្អាតណាស់",
    "អរគុណសម្រាប់ការប្រើប្រាស់",
)


@pytest.fixture(autouse=True)
def disable_real_khmer_engine_by_default(monkeypatch):
    def unavailable(*args, **kwargs):
        raise khmer_ocr.KhmerOcrUnavailableError("disabled in Tesseract unit tests")

    monkeypatch.setattr(khmer_ocr, "recognize_khmer", unavailable)


EXPECTED_LANGUAGE_CODES = {
    "eng",
    "khm",
    "chi_sim",
    "chi_tra",
    "jpn",
    "kor",
    "vie",
    "tha",
    "fra",
    "deu",
    "spa",
    "por",
    "ita",
    "ind",
    "rus",
    "ara",
    "hin",
}


def make_image(width=400, height=200, mode="RGB", color="white", fmt="PNG", **save_kwargs) -> bytes:
    image = Image.new(mode, (width, height), color)
    buffer = BytesIO()
    image.save(buffer, format=fmt, **save_kwargs)
    return buffer.getvalue()


def make_bomb_png(width=20000, height=20000) -> bytes:
    def png_chunk(chunk_type: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + chunk_type
            + data
            + struct.pack(">I", zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", header)
        + png_chunk(b"IEND", b"")
    )


def make_text_image(text="Hello ToolBox OCR 2026", width=1100, height=220, fmt="PNG") -> bytes:
    font_path = None
    for candidate in (
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ):
        if Path(candidate).is_file():
            font_path = candidate
            break
    if font_path is None:
        pytest.skip("No suitable TrueType font available for the real OCR test")

    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(font_path, 46)
    draw.text((40, (height - 56) // 2), text, fill="black", font=font)
    buffer = BytesIO()
    image.save(buffer, format=fmt)
    return buffer.getvalue()


@pytest.fixture
def ocr_settings(settings, tmp_path):
    cmd = tmp_path / "tesseract.exe"
    cmd.write_bytes(b"fake executable")
    tessdata = tmp_path / "tessdata"
    tessdata.mkdir()
    for language in ocr_service.SUPPORTED_LANGUAGES:
        (tessdata / f"{language.code}.traineddata").write_bytes(b"fake data")
    return replace(settings, tesseract_cmd=str(cmd), tessdata_dir=str(tessdata))


@pytest.fixture
def fake_osd(monkeypatch):
    def fake_image_to_osd(image, lang="osd", config="", nice=0, output_type="string", timeout=0):
        return (
            "Page number: 0\n"
            "Orientation in degrees: 0\n"
            "Rotate: 0\n"
            "Orientation confidence: 5.00\n"
            "Script: Latin\n"
            "Script confidence: 10.00\n"
        )

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_osd", fake_image_to_osd)


def capture_ocr(monkeypatch, result="Extracted text", error=None):
    calls = []

    def fake_image_to_string(image, lang=None, config="", nice=0, output_type="string", timeout=0):
        calls.append(
            {
                "image": image.copy(),
                "size": image.size,
                "lang": lang,
                "config": config,
                "timeout": timeout,
            }
        )
        if error is not None:
            raise error
        return result

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_string", fake_image_to_string)
    return calls


def test_supported_language_catalog_contains_expected_packs():
    codes = {language.code for language in ocr_service.SUPPORTED_LANGUAGES}

    assert codes == EXPECTED_LANGUAGE_CODES
    assert len(ocr_service.SUPPORTED_LANGUAGES) == 17
    assert {language.code: language.label for language in ocr_service.SUPPORTED_LANGUAGES}["khm"] == "Khmer"


def test_normalize_language_accepts_auto_and_case_insensitive_codes():
    assert normalize_language(None) == "auto"
    assert normalize_language(" AUTO ") == "auto"
    assert normalize_language(" ENG ") == "eng"
    assert normalize_language("khm") == "khm"


def test_normalize_language_accepts_khmer_english_combined_option():
    assert normalize_language("khm+eng") == "khm+eng"
    assert normalize_language(" KHM+ENG ") == "khm+eng"


@pytest.mark.parametrize("language", ["xx", "en", "auto+eng", "eng+khm", "khm;rm -rf"])
def test_normalize_language_rejects_unknown_codes(language):
    with pytest.raises(OcrInvalidLanguageError):
        normalize_language(language)


def capture_data(monkeypatch, data):
    calls = []

    def fake_image_to_data(image, lang=None, config="", nice=0, output_type="dict", timeout=0):
        calls.append({"lang": lang, "config": config, "timeout": timeout, "output_type": output_type})
        return data

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_data", fake_image_to_data)
    return calls


def data_dict(texts, confs, block_nums=None, par_nums=None, line_nums=None):
    count = len(texts)
    return {
        "text": texts,
        "conf": [str(conf) for conf in confs],
        "block_num": block_nums or [1] * count,
        "par_num": par_nums or [1] * count,
        "line_num": line_nums or [1] * count,
    }


def test_auto_detect_accepts_confident_latin_text_from_first_pass(
    ocr_settings, fake_osd, monkeypatch
):
    monkeypatch.setenv("TESSDATA_PREFIX", "stale-value")
    monkeypatch.setenv("OMP_THREAD_LIMIT", "99")
    data_calls = capture_data(
        monkeypatch,
        data_dict(
            ["Hello", "world", "", "Second", "line", ""],
            [90, 80, -1, 85, 95, -1],
            line_nums=[1, 1, 1, 2, 2, 2],
        ),
    )

    def should_not_run(*args, **kwargs):
        raise AssertionError("all-language fallback should not run for confident Latin text")

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_string", should_not_run)

    result = run_ocr(make_image(), "auto", ocr_settings)

    assert data_calls[0]["lang"] == ocr_service.LATIN_AND_KHMER_LANG_ARG
    assert data_calls[0]["lang"] == "eng+khm+fra+deu+spa+por+ita+ind+vie"
    assert data_calls[0]["timeout"] == ocr_service.OCR_TIMEOUT_SECONDS
    assert data_calls[0]["config"] == "--psm 3"
    assert os.environ["TESSDATA_PREFIX"] == ocr_settings.tessdata_dir
    assert os.environ["OMP_THREAD_LIMIT"] == "1"
    assert result.text == "Hello world\nSecond line"
    assert result.language == "auto"
    assert result.language_label == AUTO_LATIN_LABEL
    assert result.auto_detected is True
    assert result.processing_ms >= 0
    assert (result.image_width, result.image_height) == (400, 200)


def test_auto_detect_accepts_khmer_text_from_first_pass(
    ocr_settings, fake_osd, monkeypatch
):
    khmer_text = "សួស្តីពី ToolBox\nកម្ពុជាជាប្រទេសស្រស់ស្អាត"
    capture_data(
        monkeypatch,
        data_dict(
            khmer_text.split(" "),
            [55] * len(khmer_text.split(" ")),
        ),
    )
    monkeypatch.setattr(
        ocr_service.pytesseract,
        "image_to_string",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("fallback should not run")),
    )

    result = run_ocr(make_image(), "auto", ocr_settings)

    assert result.text == khmer_text
    assert result.language == "auto"
    assert result.language_label == AUTO_KHMER_LABEL
    assert result.auto_detected is True


def test_auto_detect_falls_back_to_all_languages_for_weak_first_pass(
    ocr_settings, fake_osd, monkeypatch
):
    monkeypatch.setenv("TESSDATA_PREFIX", "stale-value")
    capture_data(monkeypatch, data_dict(["gibberish"], [20]))
    calls = capture_ocr(monkeypatch, "Extracted by all languages")

    result = run_ocr(make_image(), "auto", ocr_settings)

    assert calls[0]["lang"] == "+".join(
        language.code for language in ocr_service.SUPPORTED_LANGUAGES
    )
    assert calls[0]["config"] == "--psm 3"
    assert os.environ["TESSDATA_PREFIX"] == ocr_settings.tessdata_dir
    assert calls[0]["timeout"] == ocr_service.OCR_TIMEOUT_SECONDS
    assert result.text == "Extracted by all languages"
    assert result.language == "auto"
    assert result.language_label == AUTO_LANGUAGE_LABEL
    assert result.auto_detected is True


def test_manual_khmer_uses_dedicated_chakkhu_engine(
    ocr_settings, fake_osd, monkeypatch
):
    tesseract_calls = capture_ocr(monkeypatch, "Tesseract fallback")
    recorded = {}
    dedicated = khmer_ocr.KhmerOcrResult(
        text="សួស្តីពី ToolBox\nកម្ពុជាជាប្រទេសស្រស់ស្អាត",
        confidence=0.98,
        line_count=2,
    )

    def fake_khmer(image, settings=None):
        recorded["size"] = image.size
        return dedicated

    monkeypatch.setattr(khmer_ocr, "recognize_khmer", fake_khmer)

    result = run_ocr(make_image(width=300, height=120), "khm", ocr_settings)

    assert recorded["size"] == (300, 120)
    assert result.text == dedicated.text
    assert result.language == "khm"
    assert result.language_label == "Khmer"
    assert result.auto_detected is False
    assert tesseract_calls == []


@pytest.mark.parametrize("failure", ["unavailable", "error", "unexpected", "empty"])
def test_manual_khmer_falls_back_to_tesseract(
    ocr_settings, fake_osd, monkeypatch, failure
):
    calls = capture_ocr(monkeypatch, "Tesseract Khmer fallback")

    def fake_khmer(image, settings=None):
        if failure == "unavailable":
            raise khmer_ocr.KhmerOcrUnavailableError("model missing")
        if failure == "error":
            raise khmer_ocr.KhmerOcrError("model failed")
        if failure == "unexpected":
            raise RuntimeError("unexpected engine bug")
        return khmer_ocr.KhmerOcrResult(text="", confidence=0.0, line_count=0)

    monkeypatch.setattr(khmer_ocr, "recognize_khmer", fake_khmer)

    result = run_ocr(make_image(), "khm", ocr_settings)

    assert result.text == "Tesseract Khmer fallback"
    assert result.language_label == "Khmer"
    assert len(calls) == 1
    assert calls[0]["lang"] == "khm"


def test_auto_detect_routes_khmer_to_dedicated_engine(
    ocr_settings, fake_osd, monkeypatch
):
    first_pass_text = "សួស្តីពី ToolBox\nកម្ពុជាជាប្រទេសស្រស់ស្អាត"
    capture_data(
        monkeypatch,
        data_dict(first_pass_text.split(" "), [55] * len(first_pass_text.split(" "))),
    )

    def should_not_run(*args, **kwargs):
        raise AssertionError("Tesseract OCR should not run for Khmer")

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_string", should_not_run)
    dedicated = khmer_ocr.KhmerOcrResult(
        text=first_pass_text,
        confidence=0.99,
        line_count=2,
    )
    monkeypatch.setattr(khmer_ocr, "recognize_khmer", lambda image: dedicated)

    result = run_ocr(make_image(), "auto", ocr_settings)

    assert result.text == first_pass_text
    assert result.language == "auto"
    assert result.language_label == AUTO_KHMER_LABEL
    assert result.auto_detected is True


@pytest.mark.parametrize("failure", ["unavailable", "error", "empty"])
def test_auto_detect_keeps_tesseract_khmer_when_dedicated_engine_fails(
    ocr_settings, fake_osd, monkeypatch, failure
):
    first_pass_text = "សួស្តីពី ToolBox\nកម្ពុជាជាប្រទេសស្រស់ស្អាត"
    capture_data(
        monkeypatch,
        data_dict(first_pass_text.split(" "), [55] * len(first_pass_text.split(" "))),
    )
    monkeypatch.setattr(
        ocr_service.pytesseract,
        "image_to_string",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("fallback OCR should not run")),
    )

    def fake_khmer(image, settings=None):
        if failure == "unavailable":
            raise khmer_ocr.KhmerOcrUnavailableError("model missing")
        if failure == "error":
            raise khmer_ocr.KhmerOcrError("model failed")
        return khmer_ocr.KhmerOcrResult(text="", confidence=0.0, line_count=0)

    monkeypatch.setattr(khmer_ocr, "recognize_khmer", fake_khmer)

    result = run_ocr(make_image(), "auto", ocr_settings)

    assert result.text == first_pass_text
    assert result.language_label == AUTO_KHMER_LABEL
    assert result.auto_detected is True


def test_auto_detect_trusts_osd_rotation_when_both_candidates_are_weak(
    ocr_settings, monkeypatch
):
    def rotated_osd(image, **kwargs):
        return "Rotate: 90\nOrientation confidence: 6.62\nScript: Latin\nScript confidence: 1.0\n"

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_osd", rotated_osd)
    seen_sizes = []

    def fake_image_to_data(image, lang=None, config="", nice=0, output_type="dict", timeout=0):
        call_index = len(seen_sizes)
        seen_sizes.append(image.size)
        if call_index == 0:
            return data_dict(["FER", "PICA", "Mist"], [46, 46, 46])
        return data_dict(["DES", "EX", "HE", "EVE"], [54, 54, 54])

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_data", fake_image_to_data)
    fallback = {}

    def fake_run_tesseract(image, lang, config):
        fallback.update({"size": image.size, "lang": lang})
        return "正确中文文本"

    monkeypatch.setattr(ocr_service, "_run_tesseract", fake_run_tesseract)

    result = run_ocr(make_image(width=400, height=200), "auto", ocr_settings)

    assert seen_sizes == [(200, 400), (400, 200)]
    assert fallback == {
        "size": (200, 400),
        "lang": ocr_service.ALL_LANGUAGES_LANG_ARG,
    }
    assert result.text == "正确中文文本"
    assert result.language_label == AUTO_LANGUAGE_LABEL
    assert (result.image_width, result.image_height) == (200, 400)


def test_auto_detect_rejects_wrong_osd_rotation_when_upright_khmer_is_better(
    ocr_settings, monkeypatch
):
    def wrong_osd(image, **kwargs):
        return "Rotate: 180\nOrientation confidence: 1.97\nScript: Latin\nScript confidence: 2.0\n"

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_osd", wrong_osd)
    seen_sizes = []

    def fake_image_to_data(image, lang=None, config="", nice=0, output_type="dict", timeout=0):
        call_index = len(seen_sizes)
        seen_sizes.append(image.size)
        if call_index == 0:
            # Rotated candidate is evaluated first and is garbage.
            return data_dict(["###", "???"], [10, 10])
        return data_dict(
            ["សួស្តីពី", "ToolBox", "កម្ពុជា", "ស្រស់ស្អាត", "ខ្មែរ"],
            [60, 60, 60, 60, 60],
        )

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_data", fake_image_to_data)
    dedicated = khmer_ocr.KhmerOcrResult(
        text="សួស្តីពី ToolBox\nកម្ពុជាជាប្រទេសស្រស់ស្អាត",
        confidence=0.99,
        line_count=2,
    )
    khmer_sizes = []

    def fake_khmer(image, settings=None):
        khmer_sizes.append(image.size)
        return dedicated

    monkeypatch.setattr(khmer_ocr, "recognize_khmer", fake_khmer)

    result = run_ocr(make_image(width=400, height=200), "auto", ocr_settings)

    assert seen_sizes == [(400, 200), (400, 200)]
    assert khmer_sizes == [(400, 200)]
    assert result.text == dedicated.text
    assert result.language_label == AUTO_KHMER_LABEL
    assert (result.image_width, result.image_height) == (400, 200)


def test_auto_detect_keeps_osd_rotation_when_rotated_latin_text_is_better(
    ocr_settings, monkeypatch
):
    def rotated_osd(image, **kwargs):
        return "Rotate: 90\nOrientation confidence: 1.30\nScript: Latin\nScript confidence: 4.0\n"

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_osd", rotated_osd)
    seen_sizes = []

    def fake_image_to_data(image, lang=None, config="", nice=0, output_type="dict", timeout=0):
        seen_sizes.append(image.size)
        if image.size == (200, 400):
            return data_dict(["Hello", "world"], [95, 95])
        return data_dict(["###"], [10])

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_data", fake_image_to_data)

    result = run_ocr(make_image(width=400, height=200), "auto", ocr_settings)

    assert seen_sizes == [(200, 400), (400, 200)]
    assert result.text == "Hello world"
    assert result.language_label == AUTO_LATIN_LABEL
    assert (result.image_width, result.image_height) == (200, 400)


def test_manual_language_uses_only_the_selected_pack(ocr_settings, fake_osd, monkeypatch):
    calls = capture_ocr(monkeypatch, "សួស្តី")

    result = run_ocr(make_image(), " KHM ", ocr_settings)

    assert calls[0]["lang"] == "khm"
    assert result.language == "khm"
    assert result.language_label == "Khmer"
    assert result.auto_detected is False


def test_khmer_english_option_reads_both_packs_in_one_pass(
    ocr_settings, fake_osd, monkeypatch
):
    data_calls = capture_data(
        monkeypatch, data_dict(["សួស្តី", "Hello"], [95, 95])
    )

    result = run_ocr(make_image(width=1200, height=800), "khm+eng", ocr_settings)

    assert len(data_calls) == 1
    assert data_calls[0]["lang"] == "khm+eng"
    assert data_calls[0]["config"] == "--psm 3"
    assert result.text == "សួស្តី Hello"
    assert result.language == "khm+eng"
    assert result.language_label == "Khmer + English"
    assert result.auto_detected is False
    assert (result.image_width, result.image_height) == (1200, 800)


def test_khmer_english_option_uses_enhanced_pass_for_small_strip(
    ocr_settings, fake_osd, monkeypatch
):
    calls = []

    def fake_image_to_data(image, lang=None, config="", nice=0, output_type="dict", timeout=0):
        calls.append({"size": image.size, "lang": lang, "config": config, "mode": image.mode})
        if image.size == (890, 95):
            return data_dict(["ទីកែន្លង", "អេមព្រី", "សអង្គរ"], [90, 90, 90])
        return data_dict(["ទីកន្លែង", "អេមព្រីសអង្គរ"], [90, 90])

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_data", fake_image_to_data)

    result = run_ocr(make_image(width=890, height=95), "khm+eng", ocr_settings)

    assert [call["size"] for call in calls] == [(890, 95), (1780, 190)]
    assert all(call["lang"] == "khm+eng" for call in calls)
    assert all(call["config"] == "--psm 3" for call in calls)
    assert result.text == "ទីកន្លែង អេមព្រីសអង្គរ"
    assert result.language == "khm+eng"
    assert result.language_label == "Khmer + English"
    assert (result.image_width, result.image_height) == (890, 95)


def test_khmer_english_option_keeps_baseline_when_enhanced_is_worse(
    ocr_settings, fake_osd, monkeypatch
):
    calls = []

    def fake_image_to_data(image, lang=None, config="", nice=0, output_type="dict", timeout=0):
        calls.append(image.size)
        if image.size == (890, 95):
            return data_dict(["សួស្តី", "Hello"], [95, 95])
        return data_dict(["សួស្តី", "Hallo"], [80, 80])

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_data", fake_image_to_data)

    result = run_ocr(make_image(width=890, height=95), "khm+eng", ocr_settings)

    assert calls == [(890, 95), (1780, 190)]
    assert result.text == "សួស្តី Hello"


def test_khmer_english_option_rejects_shorter_enhanced_text(
    ocr_settings, fake_osd, monkeypatch
):
    def fake_image_to_data(image, lang=None, config="", nice=0, output_type="dict", timeout=0):
        if image.size == (890, 95):
            return data_dict(["សួស្តី", "Hello", "World"], [70, 70, 70])
        return data_dict(["Hello", "World"], [99, 99])

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_data", fake_image_to_data)

    result = run_ocr(make_image(width=890, height=95), "khm+eng", ocr_settings)

    assert result.text == "សួស្តី Hello World"


def test_khmer_english_option_falls_back_to_baseline_when_enhanced_pass_fails(
    ocr_settings, fake_osd, monkeypatch
):
    def fake_image_to_data(image, lang=None, config="", nice=0, output_type="dict", timeout=0):
        if image.size == (890, 95):
            return data_dict(["សួស្តី", "Hello"], [95, 95])
        raise TesseractError(1, "Error during processing.")

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_data", fake_image_to_data)

    result = run_ocr(make_image(width=890, height=95), "khm+eng", ocr_settings)

    assert result.text == "សួស្តី Hello"


def test_khmer_english_option_skips_enhanced_pass_for_normal_pages(
    ocr_settings, fake_osd, monkeypatch
):
    data_calls = capture_data(
        monkeypatch, data_dict(["សួស្តី", "Hello"], [95, 95])
    )

    result = run_ocr(make_image(width=1200, height=800), "khm+eng", ocr_settings)

    assert len(data_calls) == 1
    assert result.text == "សួស្តី Hello"


def test_khmer_english_option_requires_both_language_packs(
    ocr_settings, fake_osd, tmp_path
):
    partial_dir = tmp_path / "partial-tessdata"
    partial_dir.mkdir()
    shutil.copy2(
        Path(ocr_settings.tessdata_dir) / "eng.traineddata",
        partial_dir / "eng.traineddata",
    )
    partial_settings = replace(ocr_settings, tessdata_dir=str(partial_dir))

    with pytest.raises(OcrUnavailableError):
        run_ocr(make_image(), "khm+eng", partial_settings)


def test_auto_detect_rotates_image_using_osd(ocr_settings, monkeypatch):
    def rotated_osd(image, **kwargs):
        return "Rotate: 90\nOrientation confidence: 5.00\nScript: Latin\nScript confidence: 9.0\n"

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_osd", rotated_osd)
    calls = capture_ocr(monkeypatch, "Rotated")

    result = run_ocr(make_image(width=400, height=200), "eng", ocr_settings)

    assert calls[0]["size"] == (200, 400)
    assert (result.image_width, result.image_height) == (200, 400)


def test_low_confidence_osd_rotation_is_ignored(ocr_settings, monkeypatch):
    def low_confidence_osd(image, **kwargs):
        return "Rotate: 180\nOrientation confidence: 0.40\nScript: Latin\nScript confidence: 1.0\n"

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_osd", low_confidence_osd)
    calls = capture_ocr(monkeypatch, "Upright")

    run_ocr(make_image(width=400, height=200), "eng", ocr_settings)

    assert calls[0]["size"] == (400, 200)


def test_sparse_low_confidence_osd_rotation_above_one_is_applied(
    ocr_settings, monkeypatch
):
    def sparse_osd(image, **kwargs):
        return "Rotate: 90\nOrientation confidence: 1.27\nScript: Latin\nScript confidence: 4.0\n"

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_osd", sparse_osd)
    calls = capture_ocr(monkeypatch, "Sparse rotated")

    result = run_ocr(make_image(width=400, height=200), "eng", ocr_settings)

    assert calls[0]["size"] == (200, 400)
    assert (result.image_width, result.image_height) == (200, 400)


def test_osd_failure_does_not_block_ocr(ocr_settings, monkeypatch):
    def failing_osd(image, **kwargs):
        raise RuntimeError("Too few characters. Skipping this page")

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_osd", failing_osd)
    calls = capture_ocr(monkeypatch, "Still works")

    result = run_ocr(make_image(width=300, height=100), "eng", ocr_settings)

    assert calls[0]["size"] == (300, 100)
    assert result.text == "Still works"


def test_transparent_png_is_composited_on_white(ocr_settings, fake_osd, monkeypatch):
    calls = capture_ocr(monkeypatch, "Transparent")

    run_ocr(make_image(width=120, height=80, mode="RGBA", color=(0, 0, 0, 0)), "eng", ocr_settings)

    captured = calls[0]["image"]
    assert captured.mode == "RGB"
    assert captured.getpixel((0, 0)) == (255, 255, 255)


def test_text_is_cleaned_and_empty_result_is_supported(ocr_settings, fake_osd, monkeypatch):
    capture_ocr(monkeypatch, "  Hello  \r\n\r\n\r\nWorld  \x0c")

    result = run_ocr(make_image(), "eng", ocr_settings)

    assert result.text == "Hello\n\nWorld"

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_string", lambda *a, **k: " \x0c\n")
    empty = run_ocr(make_image(), "eng", ocr_settings)
    assert empty.text == ""


def test_parentheses_spacing_is_normalized(ocr_settings, fake_osd, monkeypatch):
    capture_data(
        monkeypatch,
        data_dict(["( Empress", "Angkor", "Hotel", ")"], [95, 95, 95, 95]),
    )

    result = run_ocr(make_image(width=1200, height=800), "auto", ocr_settings)

    assert result.text == "(Empress Angkor Hotel)"


def test_invalid_empty_and_unsupported_images_are_rejected(ocr_settings, fake_osd):
    with pytest.raises(OcrInvalidImageError, match="empty"):
        run_ocr(b"", "auto", ocr_settings)

    with pytest.raises(OcrInvalidImageError, match="valid image"):
        run_ocr(b"this is not an image", "auto", ocr_settings)

    gif = make_image(fmt="GIF")
    with pytest.raises(OcrInvalidImageError, match="Unsupported image format"):
        run_ocr(gif, "auto", ocr_settings)


def test_decompression_bomb_png_is_rejected_as_invalid_image(ocr_settings, fake_osd):
    bomb = make_bomb_png()

    assert len(bomb) < 1024
    with pytest.raises(OcrInvalidImageError, match="dimensions"):
        run_ocr(bomb, "auto", ocr_settings)


def test_truncated_png_is_rejected_as_invalid_image(ocr_settings, fake_osd):
    valid = make_image(width=200, height=100)

    with pytest.raises(OcrInvalidImageError, match="not a valid image"):
        run_ocr(valid[: len(valid) // 2], "auto", ocr_settings)


def test_multi_frame_tiff_is_rejected(ocr_settings, fake_osd):
    first = Image.new("RGB", (80, 40), "white")
    second = Image.new("RGB", (80, 40), "white")
    buffer = BytesIO()
    first.save(buffer, format="TIFF", save_all=True, append_images=[second])

    with pytest.raises(OcrInvalidImageError, match="Animated or multi-page"):
        run_ocr(buffer.getvalue(), "auto", ocr_settings)


@pytest.mark.skipif(not features.check("webp"), reason="Pillow was built without WebP support")
def test_animated_webp_is_rejected(ocr_settings, fake_osd):
    first = Image.new("RGB", (80, 40), "white")
    second = Image.new("RGB", (80, 40), "black")
    buffer = BytesIO()
    first.save(buffer, format="WEBP", save_all=True, append_images=[second], duration=100)

    with pytest.raises(OcrInvalidImageError, match="Animated or multi-page"):
        run_ocr(buffer.getvalue(), "auto", ocr_settings)


def test_oversized_upload_is_rejected(ocr_settings, fake_osd, monkeypatch):
    monkeypatch.setattr(ocr_service, "OCR_MAX_BYTES", 32)

    with pytest.raises(OcrImageTooLargeError, match="10 MB"):
        run_ocr(make_image(), "auto", ocr_settings)


def test_excessive_pixel_count_is_rejected(ocr_settings, fake_osd, monkeypatch):
    monkeypatch.setattr(ocr_service, "OCR_MAX_PIXELS", 1_000)

    with pytest.raises(OcrInvalidImageError, match="dimensions"):
        run_ocr(make_image(width=100, height=100), "auto", ocr_settings)


def test_missing_engine_reports_unavailable(ocr_settings, fake_osd, tmp_path):
    missing_engine = replace(ocr_settings, tesseract_cmd=str(tmp_path / "missing.exe"))

    with pytest.raises(OcrUnavailableError):
        run_ocr(make_image(), "auto", missing_engine)


def test_missing_tessdata_reports_unavailable(ocr_settings, fake_osd, tmp_path):
    empty_dir = tmp_path / "empty-tessdata"
    empty_dir.mkdir()
    missing_data = replace(ocr_settings, tessdata_dir=str(empty_dir))

    with pytest.raises(OcrUnavailableError):
        run_ocr(make_image(), "auto", missing_data)


def test_busy_ocr_slots_raise_busy_error(ocr_settings, fake_osd, monkeypatch):
    slot = threading.BoundedSemaphore(1)
    assert slot.acquire(blocking=False)
    monkeypatch.setattr(ocr_service, "_OCR_SLOTS", slot)
    try:
        with pytest.raises(OcrBusyError):
            run_ocr(make_image(), "eng", ocr_settings)
    finally:
        slot.release()


def test_ocr_slot_is_released_after_success_and_failure(
    ocr_settings, fake_osd, monkeypatch
):
    slot = threading.BoundedSemaphore(1)
    monkeypatch.setattr(ocr_service, "_OCR_SLOTS", slot)
    capture_ocr(monkeypatch, "Done")

    run_ocr(make_image(), "eng", ocr_settings)
    assert slot.acquire(blocking=False) is True
    slot.release()

    capture_ocr(monkeypatch, error=RuntimeError("Tesseract process timeout"))
    with pytest.raises(OcrTimeoutError):
        run_ocr(make_image(), "eng", ocr_settings)
    assert slot.acquire(blocking=False) is True
    slot.release()


def test_timeout_is_mapped_to_timeout_error(ocr_settings, fake_osd, monkeypatch):
    capture_ocr(monkeypatch, error=RuntimeError("Tesseract process timeout"))

    with pytest.raises(OcrTimeoutError):
        run_ocr(make_image(), "eng", ocr_settings)


def test_engine_errors_are_mapped(ocr_settings, fake_osd, monkeypatch):
    capture_ocr(monkeypatch, error=TesseractError(1, "Failed loading language 'eng'"))
    with pytest.raises(OcrUnavailableError):
        run_ocr(make_image(), "eng", ocr_settings)

    capture_ocr(monkeypatch, error=TesseractError(1, "Error during processing."))
    with pytest.raises(OcrEngineError):
        run_ocr(make_image(), "eng", ocr_settings)


def _real_tesseract_available() -> bool:
    cmd = discover_tesseract_cmd()
    if not cmd:
        return False
    return (DEFAULT_TESSDATA_DIR / "eng.traineddata").is_file() and (
        DEFAULT_TESSDATA_DIR / "osd.traineddata"
    ).is_file()


def _real_chakkhu_available() -> bool:
    return all(
        (khmer_ocr.CHAKKHU_DIR / name).is_file()
        for name in ("encoder.int8.onnx", "decoder.int8.onnx", "tokenizer.json")
    ) and KHMER_ASSET.is_file()


@pytest.mark.skipif(not _real_tesseract_available(), reason="Local Tesseract engine is unavailable")
def test_real_tesseract_reads_english_image(settings):
    real_settings = replace(
        settings,
        tesseract_cmd=discover_tesseract_cmd(),
        tessdata_dir=str(DEFAULT_TESSDATA_DIR),
    )
    png = make_text_image("Hello ToolBox OCR 2026")

    result = run_ocr(png, "eng", real_settings)

    assert "ToolBox" in result.text
    assert "2026" in result.text
    assert result.language == "eng"
    assert result.auto_detected is False


@pytest.mark.skipif(not _real_tesseract_available(), reason="Local Tesseract engine is unavailable")
def test_real_tesseract_reads_image_when_tessdata_path_has_spaces(settings, tmp_path):
    spaced_dir = tmp_path / "ocr probe" / "tess data with spaces"
    spaced_dir.mkdir(parents=True)
    for name in ("eng.traineddata", "osd.traineddata"):
        shutil.copy2(DEFAULT_TESSDATA_DIR / name, spaced_dir / name)
    real_settings = replace(
        settings,
        tesseract_cmd=discover_tesseract_cmd(),
        tessdata_dir=str(spaced_dir),
    )
    png = make_text_image("Hello from spaced tessdata", width=1100, height=220)

    result = run_ocr(png, "eng", real_settings)

    assert "spaced" in result.text
    assert "tessdata" in result.text


@pytest.mark.skipif(not _real_tesseract_available(), reason="Local Tesseract engine is unavailable")
@pytest.mark.parametrize("language", ["eng", "auto"])
@pytest.mark.parametrize("clockwise_rotation", [90, 180, 270])
def test_real_tesseract_corrects_rotation_for_sparse_single_line_image(
    settings, clockwise_rotation, language
):
    real_settings = replace(
        settings,
        tesseract_cmd=discover_tesseract_cmd(),
        tessdata_dir=str(DEFAULT_TESSDATA_DIR),
    )
    upright_png = make_text_image(
        "Hello ToolBox OCR rotation check 2026", width=1200, height=240
    )
    rotated = Image.open(BytesIO(upright_png)).rotate(
        -clockwise_rotation, expand=True
    )
    buffer = BytesIO()
    rotated.save(buffer, format="PNG")

    result = run_ocr(buffer.getvalue(), language, real_settings)

    assert "ToolBox" in result.text
    assert "rotation" in result.text.lower()
    assert "2026" in result.text
    assert (result.image_width, result.image_height) == (1200, 240)
    if language == "eng":
        assert result.language_label == "English"
        assert result.auto_detected is False
    else:
        assert result.language_label == AUTO_LATIN_LABEL
        assert result.auto_detected is True


@pytest.mark.skipif(
    not (_real_tesseract_available() and _real_chakkhu_available()),
    reason="Local Tesseract or Chakkhu OCR engine is unavailable",
)
@pytest.mark.parametrize(
    ("language", "expected_label", "expected_auto"),
    [
        ("khm", "Khmer", False),
        ("khm+eng", "Khmer + English", False),
        ("auto", AUTO_KHMER_LABEL, True),
    ],
)
def test_real_chakkhu_reads_printed_khmer_sample(
    settings, monkeypatch, language, expected_label, expected_auto
):
    monkeypatch.setattr(khmer_ocr, "recognize_khmer", _REAL_KHMER_RECOGNIZE)
    real_settings = replace(
        settings,
        tesseract_cmd=discover_tesseract_cmd(),
        tessdata_dir=str(DEFAULT_TESSDATA_DIR),
    )

    result = run_ocr(KHMER_ASSET.read_bytes(), language, real_settings)

    assert result.language == language
    assert result.language_label == expected_label
    assert result.auto_detected is expected_auto
    for expected_line in KHMER_EXPECTED_LINES:
        assert expected_line in result.text
    assert result.processing_ms >= 0
