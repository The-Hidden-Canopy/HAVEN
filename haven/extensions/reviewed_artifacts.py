"""Explicit host registry for bundled, user-selected artifact inspectors."""
from .lifecycle import BundledFeatureRelease

_EXPECTED = {
    "haven.bundle": "bundle.inspect",
    "haven.buildthread": "buildthread.inspect",
    "haven.strata": "strata.inspect",
    "haven.creator": "creator.inspect",
    "haven.neural-foundry": "neural_foundry.inspect",
    "haven.neuroweave-inspector": "neuroweave_inspector.inspect",
    "haven.ask-ida": "ask_ida.inspect",
    "haven.crew-observer": "crew_observer.inspect",
}
REVIEWED_ARTIFACT_OPERATIONS = frozenset(_EXPECTED.values())


def reviewed_artifact_features():
    from .financial_planning_features import bundle_buildthread_releases, bundle_buildthread_operations
    from .artifact_previews import artifact_feature_releases, artifact_feature_operations
    from .research_inspectors import research_inspector_releases, research_inspector_operations
    from .product_observers import product_observer_releases, product_observer_operations

    releases, operations = [], {}
    for release_factory, operation_factory in (
        (bundle_buildthread_releases, bundle_buildthread_operations),
        (artifact_feature_releases, artifact_feature_operations),
        (research_inspector_releases, research_inspector_operations),
        (product_observer_releases, product_observer_operations),
    ):
        releases.extend(release_factory())
        callbacks = operation_factory()
        if operations.keys() & callbacks.keys():
            raise ValueError("duplicate reviewed operation")
        operations.update(callbacks)
    if len(releases) != len(_EXPECTED) or set(operations) != REVIEWED_ARTIFACT_OPERATIONS:
        raise ValueError("incomplete reviewed artifact registry")
    seen = set()
    for release in releases:
        if (not isinstance(release, BundledFeatureRelease)
                or release.feature_id in seen or release.feature_id not in _EXPECTED
                or release.version != "0.1.0" or release.commands != ("inspect",)
                or release.operations != (_EXPECTED[release.feature_id],)
                or not callable(release.factory)):
            raise ValueError("unexpected reviewed artifact release")
        seen.add(release.feature_id)
    if not all(callable(callback) for callback in operations.values()):
        raise ValueError("invalid reviewed artifact callback")
    return tuple(releases), operations
