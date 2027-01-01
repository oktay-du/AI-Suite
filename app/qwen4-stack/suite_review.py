"""In-process review for a single trusted project, with no network transport.

The calling host issues grants. Never construct a grant from model or note data.
Pending suggestions stay in memory until a human explicitly approves publication.
"""

import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from threading import RLock
from time import monotonic


@dataclass(frozen=True)
class Access:
    app: str
    project: str
    role: str
    expires: float


class Review:
    def __init__(self, vault: Path, project: str, refresh: Callable[[], None]) -> None:
        if not re.fullmatch(r"[a-z0-9-]{1,48}", project):
            raise ValueError("Invalid project")
        self.root = vault.resolve(strict=True)
        self.project = project
        self.refresh = refresh
        self.pending: dict[str, str] = {}
        self.grants: dict[object, Access] = {}
        self.lock = RLock()
        self.dirty = False

    def issue(self, access: Access) -> object:
        with self.lock:
            handle = object()
            self.grants[handle] = access
            return handle

    def check(self, handle: object, role: str) -> None:
        access = self.grants.get(handle)
        if not (
            access
            and access.app
            and access.project == self.project
            and access.role == role
            and monotonic() < access.expires
        ):
            raise PermissionError("Access denied")

    def note(self, name: str) -> Path:
        if not re.fullmatch(r"[a-z0-9-]{1,48}", name):
            raise ValueError("Invalid note")
        target = self.root / "Memory" / self.project / (name + ".md")
        if target.resolve() != target or target.is_symlink():
            raise PermissionError("Linked note")
        return target

    def suggest(self, handle: object, name: str, text: str) -> None:
        with self.lock:
            self.check(handle, "suggest")
            self.note(name)
            if not text.strip() or len(text.encode()) > 65536:
                raise ValueError("Invalid suggestion")
            self.pending[name] = text

    def approve(
        self, handle: object, name: str, reviewed: str, *, confirm: bool
    ) -> None:
        with self.lock:
            self.check(handle, "review")
            if (
                confirm is not True
                or name not in self.pending
                or self.pending[name] != reviewed
            ):
                raise PermissionError("Review the current suggestion first")
            target = self.note(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
                staging = Path(stream.name)
                stream.write(reviewed.encode())
            try:
                self.dirty = True
                staging.replace(target)
                self.refresh()
                self.dirty = False
                del self.pending[name]
            finally:
                staging.unlink(missing_ok=True)

    def read(self, handle: object, name: str) -> str:
        with self.lock:
            self.check(handle, "read")
            if self.dirty:
                raise RuntimeError("Refresh still required")
            return self.note(name).read_text(encoding="utf8")
