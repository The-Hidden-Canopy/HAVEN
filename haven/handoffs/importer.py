"""Read-only handoff import validation.

Importing a handoff does not insert claims, tasks, resources, permissions, or
provider credentials.  It returns a bounded context result; a later, explicit
user action must create a governed proposal or domain transition.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Iterable

from .models import HandoffMode, HandoffPackage, package_hash


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class HandoffImportResult:
    handoff_id: str
    duplicate: bool
    accepted_refs: tuple[str, ...]
    portable_items: tuple[object, ...]
    unresolved: tuple[str, ...]
    authority_granted: bool = False


class HandoffImporter:
    """Validate a package against target visibility without granting authority."""

    def __init__(
        self,
        *,
        target_scope_id: str,
        visible_scope_ids: Callable[[datetime], Iterable[str]],
        clock: Callable[[], datetime] = _now,
    ) -> None:
        self._target_scope_id = target_scope_id
        self._visible_scope_ids = visible_scope_ids
        self._clock = clock
        self._imported_hashes: set[str] = set()

    def import_package(self, package: HandoffPackage) -> HandoffImportResult:
        if package_hash(package) != package.package_hash:
            raise ValueError("handoff package hash mismatch")
        self._validate_items(package)
        visible = set(self._visible_scope_ids(self._clock()))
        if self._target_scope_id not in visible:
            raise PermissionError("principal cannot import into this scope")

        digest = package.package_hash
        if digest in self._imported_hashes:
            return HandoffImportResult(
                handoff_id=package.handoff_id,
                duplicate=True,
                accepted_refs=(),
                portable_items=(),
                unresolved=("handoff:already_imported",),
            )

        unresolved = list(package.unresolved)
        if package.intended_target_scope is not None and package.intended_target_scope != self._target_scope_id:
            unresolved.append("handoff:intended_target_scope_mismatch")
        if package.mode is HandoffMode.REFERENCE and package.source_scope_id not in visible:
            unresolved.extend(
                f"{kind}:{ref}:source_scope_not_visible"
                for kind, refs in (
                    ("resource", package.resource_refs),
                    ("claim", package.claim_refs),
                    ("task", package.task_refs),
                )
                for ref in refs
            )
            accepted_refs: tuple[str, ...] = ()
        else:
            accepted_refs = tuple(
                (*package.resource_refs, *package.claim_refs, *package.task_refs, *package.decision_refs)
            )

        self._imported_hashes.add(digest)
        return HandoffImportResult(
            handoff_id=package.handoff_id,
            duplicate=False,
            accepted_refs=accepted_refs,
            portable_items=package.portable_items if package.mode is HandoffMode.PORTABLE else (),
            unresolved=tuple(dict.fromkeys(unresolved)),
        )

    @staticmethod
    def _validate_items(package: HandoffPackage) -> None:
        expected = {
            "resource": set(package.resource_refs),
            "claim": set(package.claim_refs),
            "task": set(package.task_refs),
            "decision": set(package.decision_refs),
        }
        for item in package.portable_items:
            if item.scope_id != package.source_scope_id or item.ref not in expected.get(item.kind, set()):
                raise ValueError("portable evidence does not match its handoff references")


__all__ = ["HandoffImportResult", "HandoffImporter"]
