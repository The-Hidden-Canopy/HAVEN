"""Adversarial tests for the local proprietary-model boundary."""

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from haven.models import (
    BackendRegistry,
    ModelBoundaryError,
    ModelDescriptor,
    ModelKind,
    ModelLoadError,
    ModelManager,
    ModelRecord,
    ModelSource,
    ModelState,
    assert_safe_model_payload,
)
from haven.models.backends.http import HttpLoadedModel, HttpModelBackend


def _endpoint_descriptor(endpoint: str) -> ModelDescriptor:
    return ModelDescriptor(
        id="ida-adapter",
        kind=ModelKind.INTELLIGENCE,
        capabilities=frozenset({"chat", "structured_intent"}),
        backend="http",
        architecture="adapter",
        version="1.0.0",
        source=ModelSource.ENDPOINT,
        endpoint_url=endpoint,
        files={},
    )


def test_non_loopback_model_endpoint_is_rejected_before_network(monkeypatch) -> None:
    called = False

    def unexpected_network(*_args, **_kwargs):
        nonlocal called
        called = True
        raise AssertionError("a blocked endpoint must not be contacted")

    monkeypatch.setattr("urllib.request.urlopen", unexpected_network)

    with pytest.raises(ModelBoundaryError, match="non-loopback"):
        HttpModelBackend().load(_endpoint_descriptor("https://models.example.test"), None)

    assert called is False


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://localhost:8765",
        "http://0.0.0.0:8765",
        "http://[::]:8765",
    ],
)
def test_model_boundary_does_not_trust_dns_or_wildcard_bindings(endpoint: str) -> None:
    with pytest.raises(ModelBoundaryError, match="non-loopback"):
        HttpModelBackend().load(_endpoint_descriptor(endpoint), None)


def test_registering_external_endpoint_is_metadata_only_and_does_not_probe(monkeypatch) -> None:
    def unexpected_network(*_args, **_kwargs):
        raise AssertionError("external endpoint registration must not contact the endpoint")

    monkeypatch.setattr("haven.models.manager.urllib.request.urlopen", unexpected_network)

    with tempfile.TemporaryDirectory() as tmp:
        manager = ModelManager(Path(tmp) / "models", backends=BackendRegistry())
        record = manager.register_endpoint("https://models.example.test/v1/haven-model.json")

    assert record.state is ModelState.BOUNDARY_BLOCKED


def test_loopback_model_endpoint_can_serve_a_non_artifact_payload(monkeypatch) -> None:
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        @staticmethod
        def read() -> bytes:
            return b'{"text":"local answer"}'

    captured: dict[str, object] = {}

    def local_network(request, *, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["payload"] = json.loads(request.data)
        return Response()

    monkeypatch.setattr("urllib.request.urlopen", local_network)
    handle = HttpModelBackend().load(_endpoint_descriptor("http://127.0.0.1:8765"), None)

    result = handle.chat([{"role": "user", "content": "hello"}])

    assert result.text == "local answer"
    assert captured["url"] == "http://127.0.0.1:8765/chat"
    assert captured["payload"] == {
        "model_id": "ida-adapter",
        "messages": [{"role": "user", "content": "hello"}],
    }


def test_http_handle_checks_actual_destination_too() -> None:
    with pytest.raises(ModelBoundaryError, match="non-loopback"):
        HttpLoadedModel(
            _endpoint_descriptor("http://127.0.0.1:8765"),
            "https://models.example.test",
            30.0,
        )


@pytest.mark.parametrize(
    "payload",
    [
        {"checkpoint_path": "C:/private/model.pt"},
        {"nested": {"kernel_source": "private"}},
        {"weights": b"private-bytes"},
        {"tokenizer_path": "C:/private/tokenizer"},
        {"path": "C:/private/model.safetensors"},
        {"artifact": "base64-private-model"},
        {"blob": "encoded-private-kernel"},
    ],
)
def test_model_payload_rejects_proprietary_artifact_material(payload) -> None:
    with pytest.raises(ModelBoundaryError, match="blocked"):
        assert_safe_model_payload(payload)


def test_manager_persists_boundary_blocked_without_invoking_backend() -> None:
    class Backend:
        def __init__(self):
            self.calls = 0

        def load(self, _descriptor, _model_dir):
            self.calls += 1
            raise AssertionError("boundary rejection must happen before the loader")

    backend = Backend()
    registry = BackendRegistry()
    registry.register("fake", backend)
    descriptor = ModelDescriptor(
        id="remote-agent",
        kind=ModelKind.INTELLIGENCE,
        capabilities=frozenset({"chat"}),
        backend="fake",
        architecture="remote",
        version="1.0.0",
        source=ModelSource.ENDPOINT,
        endpoint_url="https://models.example.test",
        files={},
    )

    with tempfile.TemporaryDirectory() as tmp:
        manager = ModelManager(Path(tmp) / "models", backends=registry)
        manager._registry.add(  # test fixture: insert a registered endpoint record
            ModelRecord(
                id=descriptor.id,
                kind=descriptor.kind,
                state=ModelState.READY,
                source_type=descriptor.source,
                source_detail=descriptor.endpoint_url or "",
                registered_at=datetime.now(timezone.utc),
                descriptor=descriptor,
            )
        )

        with pytest.raises(ModelLoadError, match="proprietary-data egress"):
            manager.load(descriptor.id)

        assert manager.get(descriptor.id).state is ModelState.BOUNDARY_BLOCKED
        assert backend.calls == 0


def test_manager_keeps_loopback_endpoint_happy_path() -> None:
    class Backend:
        def load(self, descriptor, _model_dir):
            return type("Loaded", (), {"descriptor": descriptor, "unload": lambda self: None})()

    registry = BackendRegistry()
    registry.register("fake", Backend())
    descriptor = ModelDescriptor(
        id="local-adapter",
        kind=ModelKind.INTELLIGENCE,
        capabilities=frozenset({"chat"}),
        backend="fake",
        architecture="adapter",
        version="1.0.0",
        source=ModelSource.ENDPOINT,
        endpoint_url="http://127.0.0.1:8765",
        files={},
    )

    with tempfile.TemporaryDirectory() as tmp:
        manager = ModelManager(Path(tmp) / "models", backends=registry)
        manager._registry.add(
            ModelRecord(
                id=descriptor.id,
                kind=descriptor.kind,
                state=ModelState.READY,
                source_type=descriptor.source,
                source_detail=descriptor.endpoint_url or "",
                registered_at=datetime.now(timezone.utc),
                descriptor=descriptor,
            )
        )

        assert manager.load(descriptor.id).state is ModelState.LOADED
