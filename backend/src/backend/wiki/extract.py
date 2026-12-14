"""Extract citable text from lecture PDFs and PowerPoint presentations."""

from collections.abc import Iterator
from pathlib import Path
import re
from uuid import uuid4

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pypdf import PdfReader


MAX_PASSAGE_CHARS = 4000


def _chunks(text: str) -> Iterator[str]:
    text = text.strip()
    start = 0
    while start < len(text):
        end = min(start + MAX_PASSAGE_CHARS, len(text))
        if end < len(text):
            # Prefer a word boundary, but hard-split unbroken strings.
            for match in re.finditer(r"\s+", text[start:end]):
                end = start + match.end()
        chunk = text[start:end].strip()
        if chunk:
            yield chunk
        start = end


def _shape_text(shapes) -> Iterator[str]:
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _shape_text(shape.shapes)
        elif shape.has_text_frame:
            yield shape.text
        elif shape.has_table:
            for row in shape.table.rows:
                yield "\t".join(cell.text for cell in row.cells if not cell.is_spanned)


def extract(path: Path) -> tuple[list[dict], list[str]]:
    """Return ordered passages and warnings for pages or slides without text."""
    suffix = path.suffix.lower()
    if suffix not in {".pdf", ".pptx"}:
        raise ValueError(f"Unsupported file type for {path.name}. Expected PDF or PPTX.")

    passages = []
    warnings = []
    source_id = uuid4().hex

    def add(location: str, text: str) -> None:
        for chunk in _chunks(text):
            passages.append({
                "id": f"{source_id}-{len(passages) + 1}",
                "location": location,
                "text": chunk,
            })

    try:
        with path.open("rb") as stream:
            if suffix == ".pdf":
                reader = PdfReader(stream)
                if reader.is_encrypted:
                    raise ValueError("Encrypted PDFs are unsupported.")
                for number, page in enumerate(reader.pages, 1):
                    location = f"page {number}"
                    text = page.extract_text() or ""
                    if text.strip():
                        add(location, text)
                    else:
                        warnings.append(f"No extractable text on {location}.")
            else:
                for number, slide in enumerate(Presentation(stream).slides, 1):
                    location = f"slide {number}"
                    before = len(passages)
                    add(location, "\n".join(_shape_text(slide.shapes)))
                    if slide.has_notes_slide:
                        frame = slide.notes_slide.notes_text_frame
                        if frame is not None:
                            add(f"{location} notes", frame.text)
                    if len(passages) == before:
                        warnings.append(f"No extractable text on {location}.")
    except Exception as exc:
        raise ValueError(f"Could not extract {path.name}: {exc}") from exc

    if not passages:
        raise ValueError(f"No extractable text in {path.name}.")
    return passages, warnings
