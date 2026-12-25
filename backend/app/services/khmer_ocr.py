"""Khmer + English OCR powered by the bundled Chakkhu ONNX int8 model.

Model, code, and line finder are Apache-2.0 by Ing Muyleang; see
backend/models/chakkhu/NOTICE.txt.
"""

import os
import sys
import threading
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from app.config import Settings

CHAKKHU_DIR = Path(__file__).resolve().parents[2] / "models" / "chakkhu"

KHMER_OCR_TIMEOUT_SECONDS = 45
KHMER_OCR_MAX_LINES = 80
KHMER_BEAM_MAX_LINES = 8
KHMER_READ_BATCH_SIZE = 4
KHMER_ENGINE_THREADS = max(1, min(4, os.cpu_count() or 1))

_REQUIRED_FILES = (
    "encoder.int8.onnx",
    "decoder.int8.onnx",
    "tokenizer.json",
    "chakkhu_onnx.py",
    "khnormal.py",
    "chakkhu_lines.py",
)
_UNSAFE_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Co", "Cn"})
_ENGINE_LOCK = threading.Lock()
_ENGINE = None
_LINES_MODULE = None


class KhmerOcrError(Exception):
    """The Khmer OCR engine failed to read an image."""


class KhmerOcrUnavailableError(KhmerOcrError):
    """The bundled Khmer OCR model files or runtime are unavailable."""


@dataclass(frozen=True)
class KhmerOcrResult:
    text: str
    confidence: float
    line_count: int


def sanitize_text_line(value: object) -> str:
    """Remove control/format/unassigned characters and collapse whitespace.

    Khmer combining marks (Mn/Mc) are preserved; only Unicode C* categories
    are replaced with spaces.
    """
    cleaned = "".join(
        " " if unicodedata.category(char) in _UNSAFE_CATEGORIES else char
        for char in str(value or "")
    )
    return " ".join(cleaned.split())


def _load_engine():
    global _ENGINE, _LINES_MODULE

    if _ENGINE is not None and _LINES_MODULE is not None:
        return _ENGINE, _LINES_MODULE

    with _ENGINE_LOCK:
        if _ENGINE is not None and _LINES_MODULE is not None:
            return _ENGINE, _LINES_MODULE

        try:
            missing = [
                name for name in _REQUIRED_FILES if not (CHAKKHU_DIR / name).is_file()
            ]
        except Exception as exc:
            raise KhmerOcrUnavailableError(
                "Khmer OCR model files could not be checked"
            ) from exc
        if missing:
            raise KhmerOcrUnavailableError(
                "Khmer OCR model files are missing: " + ", ".join(missing)
            )

        try:
            directory = str(CHAKKHU_DIR)
            if directory not in sys.path:
                sys.path.insert(0, directory)
            import chakkhu_lines
            from chakkhu_onnx import Chakkhu

            engine = Chakkhu(
                directory, int8=True, threads=KHMER_ENGINE_THREADS
            )
        except Exception as exc:
            raise KhmerOcrUnavailableError(
                "Khmer OCR engine could not be loaded"
            ) from exc

        _LINES_MODULE = chakkhu_lines
        _ENGINE = engine
        return _ENGINE, _LINES_MODULE


def recognize_khmer(
    image: Image.Image, settings: Settings | None = None
) -> KhmerOcrResult:
    """Find text lines on an image and read them with the Chakkhu model."""
    del settings  # Reserved for future model configuration.
    deadline = time.monotonic() + KHMER_OCR_TIMEOUT_SECONDS
    engine, lines_module = _load_engine()

    try:
        rgb_image = image.convert("RGB")
        boxes = lines_module.find_lines(np.asarray(rgb_image))

        crops = []
        for x, y, width, height in boxes:
            left = max(0, int(x))
            top = max(0, int(y))
            right = min(rgb_image.width, int(x + width))
            bottom = min(rgb_image.height, int(y + height))
            if right - left < 8 or bottom - top < 8:
                continue
            crops.append(rgb_image.crop((left, top, right, bottom)))
    except KhmerOcrError:
        raise
    except Exception as exc:
        raise KhmerOcrError("Khmer OCR engine could not read this image") from exc

    if not crops:
        return KhmerOcrResult(text="", confidence=0.0, line_count=0)

    if len(crops) > KHMER_OCR_MAX_LINES:
        raise KhmerOcrError(
            f"Khmer OCR found too many text lines ({len(crops)} > {KHMER_OCR_MAX_LINES})"
        )

    # Small images get the higher-quality beam search; dense pages switch to
    # the fast CTC-only head (~4.4% CER vs ~4.2% on the upstream hard set) to
    # stay within a bounded wall-clock budget.
    beam = 4 if len(crops) <= KHMER_BEAM_MAX_LINES else 0
    readings = []
    for start in range(0, len(crops), KHMER_READ_BATCH_SIZE):
        if time.monotonic() > deadline:
            raise KhmerOcrError("Khmer OCR timed out while reading the image")
        batch = crops[start : start + KHMER_READ_BATCH_SIZE]
        try:
            readings.extend(engine.read(batch, confidence=True, beam=beam))
        except KhmerOcrError:
            raise
        except Exception as exc:
            raise KhmerOcrError("Khmer OCR engine could not read this image") from exc

    texts: list[str] = []
    confidences: list[float] = []
    for reading in readings:
        if isinstance(reading, tuple) and len(reading) == 2:
            raw_text, raw_confidence = reading
        else:
            raw_text, raw_confidence = reading, 0.0
        text = sanitize_text_line(raw_text)
        if text:
            texts.append(text)
            try:
                confidences.append(float(raw_confidence))
            except (TypeError, ValueError):
                pass

    average_confidence = sum(confidences) / len(confidences) if confidences else 0.0
    return KhmerOcrResult(
        text="\n".join(texts),
        confidence=round(average_confidence, 4),
        line_count=len(texts),
    )
