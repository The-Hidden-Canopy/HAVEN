"""The in-process publisher and web server are importable off Windows."""
import os

import pytest

from haven.ipc.events_pipe import EventPublisher
from haven.ipc.named_pipe import NamedPipeServer
from haven.web.server import make_server


def test_in_process_publisher_import_and_lifecycle():
    publisher = EventPublisher()
    try:
        event = publisher.publish("tasks.changed")
        assert event["event"] == "tasks.changed"
        assert publisher.revision == 1
        assert callable(make_server)
    finally:
        publisher.stop()


@pytest.mark.skipif(os.name == "nt", reason="non-Windows transport refusal")
def test_named_pipe_transport_still_requires_windows():
    with pytest.raises(OSError, match="requires Windows"):
        NamedPipeServer(pipe_name=r"\\.\pipe\haven-synthetic", auth_token="synthetic",
                        handler=lambda message: None)
