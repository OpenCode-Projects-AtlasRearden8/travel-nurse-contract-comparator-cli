import sys
import types
from pathlib import Path

import pytest

from travelpay.sources import SourceError, expand_sources, read_source


def test_read_source_text(tmp_path):
    path = tmp_path / "offer.txt"
    path.write_text("Base: $40/hr\n", encoding="utf-8")
    assert read_source(path) == "Base: $40/hr\n"


def test_expand_directory_finds_supported_files(tmp_path):
    (tmp_path / "a.txt").write_text("Base: $40/hr", encoding="utf-8")
    (tmp_path / "b.png").write_bytes(b"not a real image")
    (tmp_path / "ignore.pdf").write_bytes(b"pdf")
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "c.md").write_text("Base: $41/hr", encoding="utf-8")

    files = expand_sources([str(tmp_path)])
    assert [path.name for path in files] == ["a.txt", "b.png", "c.md"]


def test_expand_missing_source_raises(tmp_path):
    with pytest.raises(SourceError, match="Source not found"):
        expand_sources([str(tmp_path / "missing.txt")])


def test_expand_empty_directory_raises(tmp_path):
    with pytest.raises(SourceError, match="No supported text or image files"):
        expand_sources([str(tmp_path)])


def test_read_unknown_image_reports_ocr_problem(tmp_path):
    path = tmp_path / "offer.png"
    path.write_bytes(b"not a real image")
    with pytest.raises(SourceError):
        read_source(path)


def test_read_image_uses_ocr(monkeypatch, tmp_path):
    path = tmp_path / "offer.png"
    path.write_bytes(b"fake image bytes")

    class FakeImage:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    fake_pytesseract = types.SimpleNamespace(
        image_to_string=lambda image: "Facility: OCR Offer\nBase: $40/hr\n36 hours guaranteed\n13 weeks"
    )
    fake_image_module = types.SimpleNamespace(open=lambda path: FakeImage())
    fake_pil = types.SimpleNamespace(Image=fake_image_module)

    monkeypatch.setitem(sys.modules, "pytesseract", fake_pytesseract)
    monkeypatch.setitem(sys.modules, "PIL", fake_pil)
    monkeypatch.setitem(sys.modules, "PIL.Image", fake_image_module)

    text = read_source(path)
    assert text.startswith("Facility: OCR Offer")
    assert "Base: $40/hr" in text
