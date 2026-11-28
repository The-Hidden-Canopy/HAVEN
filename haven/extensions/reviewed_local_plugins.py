"""Explicit, host-only registration of separately distributed local previews."""
from dataclasses import dataclass
from typing import Mapping, Callable
from .lifecycle import BundledFeatureRelease

# Private code is never imported by this registry. Only bounded local preview
# commands may be registered through this new composition surface.
_ALLOWED = {
    "haven.ghost-teacher": (("ghost_teacher.command",), ("catalog", "validate")),
    "traceglass": (("traceglass.inspect", "traceglass.verify_package"), ("inspect", "verify_package")),
}

@dataclass(frozen=True)
class ReviewedLocalPlugin:
    release: BundledFeatureRelease
    operations: Mapping[str, Callable]


def add_reviewed_local_plugins(releases, operations, selected):
    """Validate every selection before returning an atomic extended registry."""
    output = list(releases)
    callbacks = dict(operations)
    seen = {r.feature_id for r in output}
    if type(selected) is not tuple:
        raise ValueError("local plugins must be explicitly supplied by trusted host")
    for plugin in selected:
        if type(plugin) is not ReviewedLocalPlugin:
            raise ValueError("invalid reviewed local registration")
        release = plugin.release
        if not isinstance(release, BundledFeatureRelease):
            raise ValueError("invalid reviewed local release")
        expected = _ALLOWED.get(release.feature_id)
        if (expected is None or release.feature_id in seen
                or release.version != "0.1.0" or not callable(release.factory)
                or release.operations != expected[0] or release.commands != expected[1]
                or set(plugin.operations) != set(expected[0])
                or set(plugin.operations) & callbacks.keys()
                or not all(callable(op) for op in plugin.operations.values())):
            raise ValueError("local registration outside reviewed contract")
        seen.add(release.feature_id)
        output.append(release)
        callbacks.update(plugin.operations)
    return tuple(output), callbacks
