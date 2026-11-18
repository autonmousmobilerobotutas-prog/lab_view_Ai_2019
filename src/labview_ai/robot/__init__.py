"""Whole-robot assistant inventory and evidence-aware offline lookup."""
from .assistant import GroundedAnswer, answer_question
from .catalog import (
    CatalogError,
    component_gaps,
    find_components,
    load_catalog,
    status_summary,
    validate_catalog,
)

__all__ = [
    "CatalogError",
    "GroundedAnswer",
    "answer_question",
    "component_gaps",
    "find_components",
    "load_catalog",
    "status_summary",
    "validate_catalog",
]
