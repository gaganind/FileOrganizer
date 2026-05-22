"""
Fast recursive file scanner — stack-based os.scandir + ThreadPoolExecutor.
Identical performance strategy to FolderScan.
"""

from __future__ import annotations

import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, List, Optional, Set


@dataclass(slots=True)
class FileRecord:
    path: str
    name: str        # lowercase
    ext: str         # lowercase  e.g. ".jpg"
    size: int        # bytes
    mtime: float     # unix timestamp
    mtime_date: str  # "YYYY-MM-DD"


def _scan_single(
    root: str,
    progress_cb: Callable[[int], None],
) -> List[FileRecord]:
    """Scan one root directory tree. Returns every file found."""
    records: List[FileRecord] = []
    stack = [root]
    batch = 0

    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                            continue
                        if not entry.is_file(follow_symlinks=False):
                            continue

                        name_lower = entry.name.lower()
                        ext = os.path.splitext(name_lower)[1]
                        stat = entry.stat()

                        records.append(FileRecord(
                            path=entry.path,
                            name=name_lower,
                            ext=ext,
                            size=stat.st_size,
                            mtime=stat.st_mtime,
                            mtime_date=datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d"),
                        ))

                        batch += 1
                        if batch == 500:
                            progress_cb(500)
                            batch = 0

                    except (PermissionError, OSError):
                        pass
        except (PermissionError, OSError):
            pass

    if batch:
        progress_cb(batch)

    return records


def scan_folders(
    folders: List[str],
    progress_cb: Callable[[int], None],
) -> List[FileRecord]:
    """Scan multiple folders in parallel. progress_cb receives delta counts."""
    if not folders:
        return []

    all_records: List[FileRecord] = []
    lock = threading.Lock()
    max_workers = min(len(folders), os.cpu_count() or 4, 8)

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {
            pool.submit(_scan_single, folder, progress_cb): folder
            for folder in folders
        }
        for fut in as_completed(futures):
            try:
                result = fut.result()
                with lock:
                    all_records.extend(result)
            except Exception:
                pass

    return all_records
