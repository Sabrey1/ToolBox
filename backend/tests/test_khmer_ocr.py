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
