"""Handoffs: a portable, referenced bundle of context between scopes."""

from .builder import HandoffBuildResult, HandoffBuilder
from .importer import HandoffImportResult, HandoffImporter
from .models import (
    HANDOFF_SCHEMA_VERSION,
    HandoffEvidence,
    HandoffMode,
    HandoffPackage,
    handoff_from_dict,
    handoff_to_dict,
    package_hash,
)

__all__ = [
    "HANDOFF_SCHEMA_VERSION",
    "HandoffBuildResult",
    "HandoffBuilder",
    "HandoffEvidence",
    "HandoffImportResult",
    "HandoffImporter",
    "HandoffMode",
    "HandoffPackage",
    "handoff_from_dict",
    "handoff_to_dict",
    "package_hash",
]
