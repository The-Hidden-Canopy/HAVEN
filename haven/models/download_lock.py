"""Process-held locks for downloads sharing a model's staging directory."""

from __future__ import annotations

from contextlib import contextmanager
import errno
import os
from pathlib import Path

from .contracts import safe_model_id


class ModelDownloadInProgressError(RuntimeError):
    """Another cooperating process or manager is downloading this model."""


@contextmanager
def model_download_lock(models_root: Path, model_id: str):
    lock_dir = Path(models_root) / ".download-locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    # Persistent lock files avoid unlink/recreate races. The operating system
    # releases the byte lock on close or process termination.
    with (lock_dir / (safe_model_id(model_id) + ".lock")).open("a+b") as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"\0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                raise ModelDownloadInProgressError("model_download_in_progress") from exc
            raise
        yield
