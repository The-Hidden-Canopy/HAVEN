"""Fail-closed boundary checks for model inference.

Model artifacts are local intellectual property.  HAVEN may register an
external model as metadata, but the reference runtime does not send prompts,
evidence, or capability payloads to a non-loopback endpoint.  A future
owner-approved remote projection can add a narrower contract here; it must not
be inferred from a manifest or an endpoint URL.
"""

from __future__ import annotations

import ipaddress
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import urlsplit

from .contracts import ModelDescriptor


class ModelBoundaryError(RuntimeError):
    """A model request would cross HAVEN's local proprietary-data boundary."""


_PROPRIETARY_KEY_PARTS = (
    "adapter",
    "artifact",
    "binary",
    "blob",
    "checkpoint",
    "credential",
    "cuda",
    "gguf",
    "kernel",
    "local_path",
    "model_path",
    "onnx",
    "openvino",
    "path",
    "private_key",
    "secret",
    "safetensor",
    "source_path",
    "state_dict",
    "state_tensor",
    "tensor",
    "tokenizer",
    "weight",
)


def _is_loopback_endpoint(endpoint: str) -> bool:
    """Accept literal loopback addresses only; do not trust DNS aliases."""

    try:
        parsed = urlsplit(endpoint)
        address = parsed.hostname
        return bool(address and ipaddress.ip_address(address).is_loopback)
    except ValueError:
        return False


def require_local_endpoint(endpoint: str, *, model_id: str = "model") -> None:
    """Reject an actual inference destination that is not literal loopback."""

    if not _is_loopback_endpoint(endpoint):
        raise ModelBoundaryError(
            f"model {model_id!r} is configured for non-loopback inference; "
            "HAVEN blocks proprietary-data egress by default"
        )


def require_local_model_boundary(descriptor: ModelDescriptor) -> None:
    """Reject model descriptors that would send inference off this machine."""

    endpoint = descriptor.endpoint_url
    if endpoint is None and isinstance(descriptor.path, str):
        parsed = urlsplit(descriptor.path)
        if parsed.scheme in {"http", "https"}:
            endpoint = descriptor.path
    if endpoint is not None:
        require_local_endpoint(endpoint, model_id=descriptor.id)


def assert_safe_model_payload(payload: Any) -> None:
    """Reject raw artifact material before an HTTP model request is serialized.

    This is defense in depth for local adapters and custom callers.  The
    remote-endpoint guard above is the primary control; this check prevents a
    future endpoint exception from turning a model request into a kernel,
    checkpoint, credential, or local-path transport.
    """

    def visit(value: Any, *, key: str | None = None) -> None:
        if key is not None:
            normalized = key.casefold().replace("-", "_")
            if any(part in normalized for part in _PROPRIETARY_KEY_PARTS):
                raise ModelBoundaryError(
                    f"model payload field {key!r} is blocked by the proprietary-data boundary"
                )
        if isinstance(value, (bytes, bytearray, memoryview)):
            raise ModelBoundaryError("binary model material is blocked from inference payloads")
        if isinstance(value, Mapping):
            for child_key, child_value in value.items():
                visit(child_value, key=str(child_key))
        elif isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
            for child in value:
                visit(child)

    visit(payload)


__all__ = [
    "ModelBoundaryError",
    "assert_safe_model_payload",
    "require_local_endpoint",
    "require_local_model_boundary",
]
