from __future__ import annotations

from pathlib import Path


TEXT_SUFFIXES = {".txt", ".md", ".text", ".log", ".csv"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
SUPPORTED_SUFFIXES = TEXT_SUFFIXES | IMAGE_SUFFIXES


class SourceError(ValueError):
    """Raised when a source file or screenshot cannot be read."""

    def __init__(self, message: str = "Could not read the source.") -> None:
        super().__init__(message)


def expand_sources(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in paths:
        path = Path(raw).expanduser()
        if not path.exists():
            raise SourceError(f"Source not found: {path}")
        if path.is_dir():
            found = sorted(
                candidate
                for candidate in path.rglob("*")
                if candidate.is_file() and candidate.suffix.lower() in SUPPORTED_SUFFIXES
            )
            if not found:
                raise SourceError(
                    f"No supported text or image files found in {path}. "
                    f"Supported suffixes: {', '.join(sorted(SUPPORTED_SUFFIXES))}"
                )
            files.extend(found)
        elif path.is_file():
            files.append(path)
        else:
            raise SourceError(f"Source is not a regular file or directory: {path}")
    return files


def read_source(path: Path) -> str:
    if path.suffix.lower() in IMAGE_SUFFIXES:
        return _read_image(path)
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise SourceError(
            f"Could not read {path} as UTF-8 text. Save the recruiter message as UTF-8 or pass a screenshot."
        ) from exc
    except OSError as exc:
        raise SourceError(f"Could not read {path}: {exc}") from exc


def _read_image(path: Path) -> str:
    try:
        import pytesseract
    except ImportError as exc:
        raise SourceError(
            "Image OCR requires the optional OCR extras. Install with "
            "`python3 -m pip install -e '.[ocr]'` and install the tesseract binary for your OS."
        ) from exc

    try:
        from PIL import Image
    except ImportError as exc:
        raise SourceError(
            "Image OCR requires Pillow. Install with `python3 -m pip install -e '.[ocr]'`."
        ) from exc

    try:
        with Image.open(path) as image:
            text = pytesseract.image_to_string(image)
    except Exception as exc:
        raise SourceError(
            f"Could not OCR {path}. Check that tesseract is installed and the image is readable."
        ) from exc

    if not text.strip():
        raise SourceError(f"OCR produced no text for {path}. Try a clearer screenshot or paste the text.")
    return text
