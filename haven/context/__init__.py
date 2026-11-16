"""Permission-aware, read-only context assembly for grounded answers.

The context layer is deliberately a projection over existing domain stores.
It does not own mutation, graph admission, model execution, or provider
authority.  Callers receive bounded evidence slices whose scope is derived
from the authenticated identity boundary.
"""

from .assemble import ContextAssembler, ContextAssemblyError
from .contracts import (
    ContextBundle,
    ContextRequest,
    EvidenceKind,
    EvidenceSlice,
    Freshness,
)

__all__ = [
    "ContextAssembler",
    "ContextAssemblyError",
    "ContextBundle",
    "ContextRequest",
    "EvidenceKind",
    "EvidenceSlice",
    "Freshness",
]
