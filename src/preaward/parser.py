
import pymupdf

from preaward.domain.models import Anchor, ParsedDoc, TextBlock


class PyMuPdfParser:
    """A document parser. No network, no model, no LLM."""

    def parse(self, path: str, doc_id: str) -> ParsedDoc:
        blocks: list[TextBlock] = []
        unreadable: list[int] = []

        with pymupdf.open(path) as doc: 
            page_count = doc.page_count

            for page_index, page in enumerate(doc):
                page_no = page_index + 1

                if not page.get_text("text").strip():
                    if self._has_image_content(page):
                        unreadable.append(page_no)
                    continue

                for x0, y0, x1, y1, raw, _no, block_type in page.get_text("blocks", sort=True):
                    if block_type != 0:     # 1 = image block
                        continue 

                    text = " ".join(raw.split())
                    if not text:
                        continue

                    blocks.append(
                        TextBlock(
                            text=text,
                            anchor=Anchor(
                                doc_id=doc_id,
                                page=page_no, 
                                bbox=(x0, y0, x1, y1),
                            )
                        )
                        )

        return ParsedDoc(
            doc_id=doc_id,
            page_count=page_count,
            blocks=blocks,
            unreadable_pages=unreadable,
        )

    @staticmethod
    def _has_image_content(page) -> bool:
        page_area = abs(page.rect)            
        for xref, *_ in page.get_images(full=True):
            for rect in page.get_image_rects(xref):
                if abs(rect) > 0.5 * page_area:
                    return True
        return False


if __name__ == "__main__":
    import sys

    doc = PyMuPdfParser().parse(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "doc")
    print(f"{doc.doc_id}: {doc.page_count} pages, {len(doc.blocks)} blocks")

    for b in doc.blocks:
        print(f"p{b.anchor.page}  {b.text[:90]}")    