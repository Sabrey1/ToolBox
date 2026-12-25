"""Khmer + English OCR powered by the bundled Chakkhu ONNX int8 model.

Model, code, and line finder are Apache-2.0 by Ing Muyleang; see
backend/models/chakkhu/NOTICE.txt.
"""

import logging
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from app.config import Settings

logger = logging.getLogger(__name__)

CHAKKHU_DIR = Path(__file__).resolve().parents[2] / "models" / "chakkhu"
_REQUIRED_FILES = (
    "encoder.int8.onnx",
    "decoder.int8.onnx",
    "tokenizer.json",
    "chakkhu_onnx.py",
    "khnormal.py",
    "chakkhu_lines.py",
)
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


def _load_engine():
    global _ENGINE, _LINES_MODULE

    if _ENGINE is not None and _LINES_MODULE is not None:
        return _ENGINE, _LINES_MODULE

    with _ENGINE_LOCK:
        if _ENGINE is not None and _LINES_MODULE is not None:
            return _ENGINE, _LINES_MODULE

        missing = [
            name for name in _REQUIRED_FILES if not (CHAKKHU_DIR / name).is_file()
        ]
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

            engine = Chakkhu(directory, int8=True, threads=1)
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

        if not crops:
            return KhmerOcrResult(text="", confidence=0.0, line_count=0)

        readings = engine.read(crops, confidence=True, beam=4)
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
        text = str(raw_text or "").strip()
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
