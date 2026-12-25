import sys
import threading
import time
import types

import pytest
from PIL import Image

from app.services import khmer_ocr


class FakeLinesModule:
    def __init__(self, boxes):
        self.boxes = boxes
        self.calls = 0
        self.input_shape = None

    def find_lines(self, rgb):
        self.calls += 1
        self.input_shape = rgb.shape
        return self.boxes


class FakeEngine:
    def __init__(self, readings=None, error=None):
        self.readings = readings or []
        self.error = error
        self.calls = []

    def read(self, images, confidence=False, beam=4, **kwargs):
        self.calls.append(
            {
                "images": list(images),
                "confidence": confidence,
                "beam": beam,
                "kwargs": kwargs,
            }
        )
        if self.error is not None:
            raise self.error
        offset = sum(len(call["images"]) for call in self.calls[:-1])
        batch_size = len(images)
        batch = self.readings[offset : offset + batch_size]
        if len(batch) == batch_size:
            return batch
        return self.readings


def test_missing_model_files_raise_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(khmer_ocr, "CHAKKHU_DIR", tmp_path)
    monkeypatch.setattr(khmer_ocr, "_ENGINE", None)
    monkeypatch.setattr(khmer_ocr, "_LINES_MODULE", None)

    with pytest.raises(khmer_ocr.KhmerOcrUnavailableError, match="missing"):
        khmer_ocr.recognize_khmer(Image.new("RGB", (80, 80), "white"))


def test_recognize_khmer_crops_lines_and_aggregates_confidences(monkeypatch):
    lines_module = FakeLinesModule(
        [
            (10, 20, 100, 30),
            (5, 50, 20, 20),
            (0, 100, 120, 40),
            (0, 0, 5, 5),
            (-10, -10, 40, 40),
        ]
    )
    engine = FakeEngine([(" សួស្តី ", 0.9), ("", 0.5), ("ToolBox", 0.7)])
    monkeypatch.setattr(khmer_ocr, "_ENGINE", engine)
    monkeypatch.setattr(khmer_ocr, "_LINES_MODULE", lines_module)
    image = Image.new("RGBA", (140, 160), (0, 0, 0, 0))

    result = khmer_ocr.recognize_khmer(image)

    assert result.text == "សួស្តី\nToolBox"
    assert result.confidence == 0.8
    assert result.line_count == 2
    assert lines_module.calls == 1
    assert lines_module.input_shape == (160, 140, 3)
    assert len(engine.calls) == 1
    call = engine.calls[0]
    assert call["confidence"] is True
    assert call["beam"] == 4
    assert [crop.size for crop in call["images"]] == [
        (100, 30),
        (20, 20),
        (120, 40),
        (30, 30),
    ]


def test_empty_line_boxes_return_empty_result_without_reading(monkeypatch):
    engine = FakeEngine()
    lines_module = FakeLinesModule([])
    monkeypatch.setattr(khmer_ocr, "_ENGINE", engine)
    monkeypatch.setattr(khmer_ocr, "_LINES_MODULE", lines_module)

    result = khmer_ocr.recognize_khmer(Image.new("RGB", (100, 100), "white"))

    assert result.text == ""
    assert result.confidence == 0.0
    assert result.line_count == 0
    assert engine.calls == []


def test_engine_errors_are_wrapped_as_khmer_ocr_error(monkeypatch):
    engine = FakeEngine(error=RuntimeError("onnx failure"))
    lines_module = FakeLinesModule([(0, 0, 80, 30)])
    monkeypatch.setattr(khmer_ocr, "_ENGINE", engine)
    monkeypatch.setattr(khmer_ocr, "_LINES_MODULE", lines_module)

    with pytest.raises(khmer_ocr.KhmerOcrError, match="could not read"):
        khmer_ocr.recognize_khmer(Image.new("RGB", (100, 100), "white"))


def test_line_finder_errors_are_wrapped_as_khmer_ocr_error(monkeypatch):
    class BrokenLines:
        def find_lines(self, rgb):
            raise ValueError("bad image data")

    monkeypatch.setattr(khmer_ocr, "_ENGINE", FakeEngine())
    monkeypatch.setattr(khmer_ocr, "_LINES_MODULE", BrokenLines())

    with pytest.raises(khmer_ocr.KhmerOcrError, match="could not read"):
        khmer_ocr.recognize_khmer(Image.new("RGB", (100, 100), "white"))


def test_all_blank_readings_return_empty_result(monkeypatch):
    engine = FakeEngine([("   ", 0.9)])
    lines_module = FakeLinesModule([(0, 0, 80, 30)])
    monkeypatch.setattr(khmer_ocr, "_ENGINE", engine)
    monkeypatch.setattr(khmer_ocr, "_LINES_MODULE", lines_module)

    result = khmer_ocr.recognize_khmer(Image.new("RGB", (100, 100), "white"))

    assert result == khmer_ocr.KhmerOcrResult(text="", confidence=0.0, line_count=0)


def test_sanitize_text_line_strips_controls_and_keeps_khmer_marks():
    dirty = "\x00\x1b Hello\u200e សួស្តី\uf155\x08"

    assert khmer_ocr.sanitize_text_line(dirty) == "Hello សួស្តី"


def test_recognize_khmer_sanitizes_readings(monkeypatch):
    engine = FakeEngine([(" សួស្តី\x00\x1b ", 0.9), ("\u200eToolBox\uf155", 0.8)])
    lines_module = FakeLinesModule([(0, 0, 80, 30), (0, 40, 80, 30)])
    monkeypatch.setattr(khmer_ocr, "_ENGINE", engine)
    monkeypatch.setattr(khmer_ocr, "_LINES_MODULE", lines_module)

    result = khmer_ocr.recognize_khmer(Image.new("RGB", (100, 100), "white"))

    assert result.text == "សួស្តី\nToolBox"
    assert result.line_count == 2
    assert all(char == "\n" or ord(char) >= 32 for char in result.text)


def test_more_than_max_lines_raises_before_reading(monkeypatch):
    boxes = [
        (0, index * 10, 200, 9)
        for index in range(khmer_ocr.KHMER_OCR_MAX_LINES + 1)
    ]
    engine = FakeEngine()
    lines_module = FakeLinesModule(boxes)
    monkeypatch.setattr(khmer_ocr, "_ENGINE", engine)
    monkeypatch.setattr(khmer_ocr, "_LINES_MODULE", lines_module)
    image = Image.new("RGB", (300, len(boxes) * 10 + 20), "white")

    with pytest.raises(khmer_ocr.KhmerOcrError, match="too many text lines"):
        khmer_ocr.recognize_khmer(image)

    assert engine.calls == []


def test_small_pages_use_beam_search_in_small_batches(monkeypatch):
    boxes = [(0, index * 10, 200, 9) for index in range(5)]
    engine = FakeEngine([(f"line {index}", 0.9) for index in range(5)])
    lines_module = FakeLinesModule(boxes)
    monkeypatch.setattr(khmer_ocr, "_ENGINE", engine)
    monkeypatch.setattr(khmer_ocr, "_LINES_MODULE", lines_module)

    result = khmer_ocr.recognize_khmer(Image.new("RGB", (300, 100), "white"))

    assert result.line_count == 5
    assert [len(call["images"]) for call in engine.calls] == [4, 1]
    assert [call["beam"] for call in engine.calls] == [4, 4]


def test_dense_pages_use_fast_ctc_decoding_in_batches(monkeypatch):
    boxes = [(0, index * 10, 200, 9) for index in range(10)]
    engine = FakeEngine([(f"line {index}", 0.9) for index in range(10)])
    lines_module = FakeLinesModule(boxes)
    monkeypatch.setattr(khmer_ocr, "_ENGINE", engine)
    monkeypatch.setattr(khmer_ocr, "_LINES_MODULE", lines_module)

    result = khmer_ocr.recognize_khmer(Image.new("RGB", (300, 150), "white"))

    assert result.line_count == 10
    assert [len(call["images"]) for call in engine.calls] == [4, 4, 2]
    assert [call["beam"] for call in engine.calls] == [0, 0, 0]


def test_deadline_exceeded_between_batches_raises_timeout_error(monkeypatch):
    boxes = [(0, index * 10, 200, 9) for index in range(5)]
    engine = FakeEngine([(f"line {index}", 0.9) for index in range(5)])
    lines_module = FakeLinesModule(boxes)
    monkeypatch.setattr(khmer_ocr, "_ENGINE", engine)
    monkeypatch.setattr(khmer_ocr, "_LINES_MODULE", lines_module)
    clock = iter([0.0, 1.0, 999.0])
    monkeypatch.setattr(khmer_ocr.time, "monotonic", lambda: next(clock))

    with pytest.raises(khmer_ocr.KhmerOcrError, match="timed out"):
        khmer_ocr.recognize_khmer(Image.new("RGB", (300, 100), "white"))

    assert len(engine.calls) == 1


def test_corrupt_or_unloadable_model_reports_unavailable(tmp_path, monkeypatch):
    for name in khmer_ocr._REQUIRED_FILES:
        (tmp_path / name).write_text("placeholder", encoding="utf-8")

    class BrokenChakkhu:
        def __init__(self, *args, **kwargs):
            raise RuntimeError("corrupt onnx model")

    fake_chakkhu = types.ModuleType("chakkhu_onnx")
    fake_chakkhu.Chakkhu = BrokenChakkhu
    fake_lines = types.ModuleType("chakkhu_lines")
    monkeypatch.setitem(sys.modules, "chakkhu_onnx", fake_chakkhu)
    monkeypatch.setitem(sys.modules, "chakkhu_lines", fake_lines)
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(khmer_ocr, "CHAKKHU_DIR", tmp_path)
    monkeypatch.setattr(khmer_ocr, "_ENGINE", None)
    monkeypatch.setattr(khmer_ocr, "_LINES_MODULE", None)

    with pytest.raises(khmer_ocr.KhmerOcrUnavailableError, match="could not be loaded"):
        khmer_ocr.recognize_khmer(Image.new("RGB", (50, 50), "white"))


def test_engine_is_loaded_once_under_concurrent_calls(tmp_path, monkeypatch):
    for name in khmer_ocr._REQUIRED_FILES:
        (tmp_path / name).write_text("placeholder", encoding="utf-8")

    constructor_calls = []

    class SlowChakkhu:
        def __init__(self, *args, **kwargs):
            constructor_calls.append((args, kwargs))
            time.sleep(0.05)

    fake_chakkhu = types.ModuleType("chakkhu_onnx")
    fake_chakkhu.Chakkhu = SlowChakkhu
    fake_lines = types.ModuleType("chakkhu_lines")
    monkeypatch.setitem(sys.modules, "chakkhu_onnx", fake_chakkhu)
    monkeypatch.setitem(sys.modules, "chakkhu_lines", fake_lines)
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(khmer_ocr, "CHAKKHU_DIR", tmp_path)
    monkeypatch.setattr(khmer_ocr, "_ENGINE", None)
    monkeypatch.setattr(khmer_ocr, "_LINES_MODULE", None)

    barrier = threading.Barrier(2)
    results = []

    def worker():
        barrier.wait(timeout=5)
        results.append(khmer_ocr._load_engine())

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)

    assert len(constructor_calls) == 1
    assert len(results) == 2
    assert results[0][0] is results[1][0]
    assert results[0][1] is results[1][1]
    assert constructor_calls[0][1]["int8"] is True
    assert constructor_calls[0][1]["threads"] == khmer_ocr.KHMER_ENGINE_THREADS
