"""Background QThread workers — UI stays fully responsive."""

from __future__ import annotations

import threading
import time
from typing import List, Optional

from PyQt6.QtCore import QThread, pyqtSignal

from core.scanner import FileRecord, scan_folders
from core.organizer import OrgPlan, build_plan, execute_plan


# ---------------------------------------------------------------------------
# Plan Worker  (scan + categorise)
# ---------------------------------------------------------------------------

class PlanWorker(QThread):
    """Scans folders and builds an OrgPlan without touching any files."""

    progress = pyqtSignal(int, float)   # (total_scanned, files_per_sec)
    status   = pyqtSignal(str)
    finished = pyqtSignal(object)       # OrgPlan
    error    = pyqtSignal(str)

    def __init__(
        self,
        folders:    List[str],
        output_dir: str,
        mode:       str,
        per_source: bool,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.folders    = folders
        self.output_dir = output_dir
        self.mode       = mode
        self.per_source = per_source

        self._total = 0
        self._lock  = threading.Lock()
        self._t0    = 0.0

    def _on_batch(self, delta: int) -> None:
        with self._lock:
            self._total += delta
            total = self._total
        fps = total / max(time.monotonic() - self._t0, 0.001)
        self.progress.emit(total, fps)

    def run(self) -> None:
        try:
            self._t0    = time.monotonic()
            self._total = 0

            self.status.emit("Scanning files…")
            records = scan_folders(self.folders, self._on_batch)

            self.status.emit(f"Building plan for {len(records):,} files…")
            plan = build_plan(records, self.output_dir, self.mode, self.per_source)

            self.finished.emit(plan)
        except Exception as exc:
            self.error.emit(str(exc))


# ---------------------------------------------------------------------------
# Execute Worker  (move / copy)
# ---------------------------------------------------------------------------

class ExecuteWorker(QThread):
    progress = pyqtSignal(int)          # files processed so far
    finished = pyqtSignal(dict)
    error    = pyqtSignal(str)

    def __init__(
        self,
        plan:         OrgPlan,
        action:       str,
        remove_empty: bool,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.plan         = plan
        self.action       = action
        self.remove_empty = remove_empty

    def run(self) -> None:
        try:
            result = execute_plan(
                self.plan,
                self.action,
                self.remove_empty,
                self.progress.emit,
            )
            self.finished.emit(result)
        except Exception as exc:
            self.error.emit(str(exc))
