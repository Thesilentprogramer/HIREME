from __future__ import annotations

import json
from pathlib import Path

from backend.profile.models import UserProfile


class ProfileStore:
    def __init__(self, data_dir: Path) -> None:
        self._path = data_dir / "profile.json"
        self._resume_dir = data_dir / "resumes"
        self._resume_dir.mkdir(parents=True, exist_ok=True)

    @property
    def resume_dir(self) -> Path:
        return self._resume_dir

    def load(self) -> UserProfile:
        if not self._path.exists():
            return UserProfile()
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            return UserProfile.from_dict(data if isinstance(data, dict) else {})
        except (json.JSONDecodeError, OSError):
            return UserProfile()

    def save(self, profile: UserProfile) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        full = profile.to_dict()
        full["resume_text"] = profile.resume_text
        self._path.write_text(json.dumps(full, indent=2), encoding="utf-8")

    def save_resume_file(self, filename: str, content: bytes) -> Path:
        safe = "".join(c for c in filename if c.isalnum() or c in "._- ").strip() or "resume.txt"
        dest = self._resume_dir / safe
        dest.write_bytes(content)
        return dest
