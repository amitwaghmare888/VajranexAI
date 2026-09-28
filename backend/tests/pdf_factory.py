"""Minimal PDF writer for tests: pages of Helvetica text, an Info dictionary and link
annotations. Produces valid PDF 1.4 with a correct cross-reference table (no dependency)."""


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_pdf(
    pages: list[str], info: dict[str, str] | None = None, links: list[str] | None = None
) -> bytes:
    """A PDF with one page per entry of `pages` (lines split on newlines; an empty string
    makes a page without text, like a scan), `info` metadata and URI links on the first page."""
    objects: list[bytes] = []

    def add(body: str) -> int:
        objects.append(body.encode("latin-1"))
        return len(objects)

    font = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    annot_ids = [
        add(
            "<< /Type /Annot /Subtype /Link /Rect [72 100 300 120] /Border [0 0 0] "
            f"/A << /S /URI /URI ({_escape(uri)}) >> >>"
        )
        for uri in links or []
    ]
    pages_id = len(objects) + 1 + 2 * len(pages)  # reserved after content and page objects
    page_ids = []
    for index, text in enumerate(pages):
        lines = [f"({_escape(line)}) Tj T*" for line in text.splitlines()]
        stream = "BT /F1 12 Tf 14 TL 72 720 Td " + " ".join(lines) + " ET" if lines else ""
        content = add(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        annots = f" /Annots [{' '.join(f'{a} 0 R' for a in annot_ids)}]" if index == 0 else ""
        page_ids.append(
            add(
                f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 {font} 0 R >> >> /Contents {content} 0 R{annots} >>"
            )
        )
    kids = " ".join(f"{p} 0 R" for p in page_ids)
    assert add(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>") == pages_id
    catalog = add(f"<< /Type /Catalog /Pages {pages_id} 0 R >>")
    entries = " ".join(f"/{key} ({_escape(value)})" for key, value in (info or {}).items())
    info_id = add(f"<< {entries} >>")

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{offset:010d} 00000 n \n" for offset in offsets).encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog} 0 R /Info {info_id} 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()
    return bytes(out)
