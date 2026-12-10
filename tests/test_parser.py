import json
from pathlib import Path

import pytest

from preaward.parser import PyMuPdfParser

REPO = Path(__file__).resolve().parents[1]
CALL_ID = "cdf-2025"
SAMPLES = REPO / "samples" / CALL_ID


def _packages() -> list[Path]: 
    # Every directory under SAMPLES holding a manifest.json, sorted by name.
    return sorted(m.parent for m in SAMPLES.glob("*/manifest.json"))


@pytest.fixture(params=_packages(), ids=lambda p: p.name)
def package(request) -> Path: 
    return request.param


def test_every_pdf_parses_and_yields_blocks(package): 
    manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
    documents = manifest["documents"]
    assert documents

    for doc in documents:
        path = package / doc["filename"]
        parsed = PyMuPdfParser().parse(str(path), doc["doc_id"])

        assert parsed.blocks, f"no text: {doc['filename']}"
        assert parsed.unreadable_pages == [], f"unreadable pages: {doc['filename']}"