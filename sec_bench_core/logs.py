"""Full build and test logs, saved as private files next to a run.

Results files keep only the short log tail the model saw. The complete output of
every attempt goes to <root>/<run_id>/<step>/, one file per package run. The root
folder ignores itself in git: logs can quote held-out programs and model answers.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

from .chain import TestResult


class LogStore:
    def __init__(self, root: Path, run_id: str, step: str):
        self.root = Path(root)
        self.dir = self.root / _safe(run_id) / _safe(step)

    @classmethod
    def for_grading(cls, root: Path, run_id: str) -> LogStore:
        """A new folder per grading pass, so regrading never replaces earlier logs."""
        return cls(root, run_id, "grade-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ"))

    def save(self, name: str, result: TestResult | None) -> str | None:
        """Write one result's complete log; returns its path relative to the root."""
        if result is None:
            return None
        self.dir.mkdir(parents=True, exist_ok=True)
        ignore = self.root / ".gitignore"
        if not ignore.exists():
            ignore.write_text("*\n")
        path = self.dir / f"{_safe(name)}.log"
        path.write_text(result.log if result.full_log is None else result.full_log)
        return path.relative_to(self.root).as_posix()


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", name).lstrip(".") or "_"
