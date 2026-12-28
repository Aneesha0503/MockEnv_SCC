"""Reusable, deterministic SCC Document Maker package."""

from app.doc_maker.engine import generate_contract_pack, generate_document, render_evidence
from app.doc_maker.library_loader import load_libraries
from app.doc_maker.models import (
    DocumentMakerError,
    DocumentMetadata,
    EvidenceResult,
    LibraryIndex,
    PackResult,
)

__all__ = [
    "DocumentMakerError",
    "DocumentMetadata",
    "EvidenceResult",
    "LibraryIndex",
    "PackResult",
    "generate_contract_pack",
    "generate_document",
    "load_libraries",
    "render_evidence",
]
