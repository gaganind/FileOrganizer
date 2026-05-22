"""
File organisation engine.

Responsibilities
----------------
1. Categorise every FileRecord into a named bucket (Images, Videos, …)
2. Build a plan  (list of  src → dest  mappings)  without touching the disk
3. Execute the plan  (move or copy)  with progress callbacks
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import PurePath
from typing import Callable, Dict, List, Optional, Tuple

from .scanner import FileRecord


# ---------------------------------------------------------------------------
# Category definitions
# ---------------------------------------------------------------------------

CATEGORIES: Dict[str, set] = {
    "Images": {
        ".jpg", ".jpeg", ".png", ".heic", ".heif", ".bmp", ".gif",
        ".tiff", ".tif", ".webp", ".raw", ".cr2", ".cr3", ".nef",
        ".arw", ".dng", ".orf", ".rw2", ".pef", ".sr2",
    },
    "Videos": {
        ".mp4", ".mov", ".avi", ".mkv", ".m4v", ".wmv", ".3gp",
        ".flv", ".webm", ".mts", ".m2ts", ".ts", ".vob",
    },
    "Documents": {
        ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
        ".txt", ".rtf", ".odt", ".ods", ".odp", ".csv", ".md",
        ".epub", ".pages", ".numbers", ".key",
    },
    "Audio": {
        ".mp3", ".flac", ".wav", ".aac", ".m4a", ".ogg",
        ".wma", ".opus", ".aiff", ".alac",
    },
    "Archives": {
        ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2",
        ".xz", ".cab", ".iso", ".dmg",
    },
    "Code": {
        ".py", ".js", ".ts", ".html", ".css", ".java", ".cpp",
        ".c", ".h", ".hpp", ".php", ".rb", ".go", ".rs", ".swift",
        ".json", ".xml", ".yaml", ".yml", ".toml", ".ini", ".cfg",
        ".sh", ".bat", ".ps1", ".sql",
    },
}

# Build reverse lookup: ext → category name
_EXT_TO_CAT: Dict[str, str] = {}
for _cat, _exts in CATEGORIES.items():
    for _ext in _exts:
        _EXT_TO_CAT[_ext] = _cat

CATEGORY_ICONS: Dict[str, str] = {
    "Images":    "🖼",
    "Videos":    "🎬",
    "Documents": "📄",
    "Audio":     "🎵",
    "Archives":  "📦",
    "Code":      "💻",
    "Others":    "📁",
}

# Ordered list of all category names (Others always last)
ALL_CATEGORIES: List[str] = list(CATEGORIES.keys()) + ["Others"]

# Organisation modes
MODES: List[Tuple[str, str, str]] = [
    ("By File Type",           "by_type",            "Images/  ·  Videos/  ·  Documents/  ·  Audio/  …"),
    ("By Type › Year",         "by_type_year",        "Images/2023/  ·  Videos/2022/  …"),
    ("By Type › Year › Month", "by_type_year_month",  "Images/2023/05-May/  …"),
    ("By Year › Type",         "by_year_type",        "2023/Images/  ·  2022/Videos/  …"),
    ("By Year only",           "by_year",             "2023/  ·  2022/  ·  2021/  …"),
    ("By Year › Month",        "by_year_month",       "2023/05-May/  ·  2022/12-December/  …"),
    ("By Extension",           "by_extension",        "JPG/  ·  PNG/  ·  MP4/  ·  PDF/  …"),
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_category(ext: str) -> str:
    return _EXT_TO_CAT.get(ext.lower(), "Others")


def _subfolder(rec: FileRecord, mode: str) -> str:
    """Return the relative subfolder path for a file under the output root."""
    cat = get_category(rec.ext)
    dt  = datetime.fromtimestamp(rec.mtime)
    yr  = dt.strftime("%Y")
    mo  = dt.strftime("%m - %B")   # "05 - May"

    if mode == "by_type":
        return cat
    if mode == "by_type_year":
        return os.path.join(cat, yr)
    if mode == "by_type_year_month":
        return os.path.join(cat, yr, mo)
    if mode == "by_year_type":
        return os.path.join(yr, cat)
    if mode == "by_year":
        return yr
    if mode == "by_year_month":
        return os.path.join(yr, mo)
    if mode == "by_extension":
        return rec.ext.lstrip(".").upper() or "No_Extension"
    return cat


def _safe_dest(dest: str) -> str:
    """Return a collision-free destination path."""
    if not os.path.exists(dest):
        return dest
    base, ext = os.path.splitext(dest)
    i = 1
    while True:
        candidate = f"{base} ({i}){ext}"
        if not os.path.exists(candidate):
            return candidate
        i += 1


# ---------------------------------------------------------------------------
# Plan
# ---------------------------------------------------------------------------

@dataclass
class FilePlan:
    src:      str
    dest:     str
    category: str
    size:     int


@dataclass
class OrgPlan:
    items: List[FilePlan] = field(default_factory=list)

    # ── convenience views ────────────────────────────────────────────────────
    @property
    def total_files(self) -> int:
        return len(self.items)

    @property
    def total_size(self) -> int:
        return sum(p.size for p in self.items)

    def by_top_folder(self, output_dir: str) -> Dict[str, List[FilePlan]]:
        """Group plans by their first subfolder under output_dir."""
        groups: Dict[str, List[FilePlan]] = {}
        for fp in self.items:
            rel   = os.path.relpath(fp.dest, output_dir)
            parts = PurePath(rel).parts
            top   = parts[0] if parts else "."
            groups.setdefault(top, []).append(fp)
        return groups

    def nested_tree(self, output_dir: str) -> Dict:
        """
        Build a nested dict representing the output tree.
        Each node is  { '__count__': int, '__size__': int, sub_key: {...} }
        """
        root: Dict = {"__count__": 0, "__size__": 0}
        for fp in self.items:
            rel   = os.path.relpath(os.path.dirname(fp.dest), output_dir)
            parts = [p for p in PurePath(rel).parts if p and p != "."]
            node  = root
            node["__count__"] += 1
            node["__size__"]  += fp.size
            for part in parts:
                if part not in node:
                    node[part] = {"__count__": 0, "__size__": 0}
                node = node[part]
                node["__count__"] += 1
                node["__size__"]  += fp.size
        return root


def build_plan(
    records: List[FileRecord],
    output_dir: str,
    mode: str,
    per_source: bool = False,
) -> OrgPlan:
    """
    Categorise records and compute (src → dest) for every file.
    Nothing is written to disk.

    per_source=True  → create an "Organised" subfolder inside each
                        source directory instead of a shared output_dir.
    """
    plan          = OrgPlan()
    out_abs       = os.path.abspath(output_dir)

    for rec in records:
        src_abs = os.path.abspath(rec.path)

        # Never touch files that already live inside the output folder
        if src_abs.startswith(out_abs + os.sep):
            continue

        cat    = get_category(rec.ext)
        sub    = _subfolder(rec, mode)

        if per_source:
            base_dir = os.path.join(os.path.dirname(src_abs), "Organised")
        else:
            base_dir = out_abs

        dest_dir  = os.path.join(base_dir, sub)
        dest_path = os.path.join(dest_dir, os.path.basename(rec.path))

        plan.items.append(FilePlan(
            src=src_abs,
            dest=dest_path,
            category=cat,
            size=rec.size,
        ))

    return plan


# ---------------------------------------------------------------------------
# Execute
# ---------------------------------------------------------------------------

def execute_plan(
    plan: OrgPlan,
    action: str,                              # "move" | "copy"
    remove_empty: bool = False,
    progress_cb: Optional[Callable[[int], None]] = None,
) -> Dict:
    success  = 0
    skipped  = 0
    failed:  List[Tuple[str, str]] = []
    src_dirs: set = set()

    for fp in plan.items:
        try:
            src = fp.src
            dst = fp.dest

            # Already in correct place
            if os.path.normcase(src) == os.path.normcase(dst):
                skipped += 1
                continue

            # Destination already has identical file (same size) → skip / remove src
            if os.path.exists(dst) and os.path.getsize(dst) == fp.size:
                skipped += 1
                if action == "move":
                    try:
                        os.remove(src)
                    except OSError:
                        pass
                continue

            os.makedirs(os.path.dirname(dst), exist_ok=True)
            dst = _safe_dest(dst)   # handle name collisions

            if action == "move":
                src_dirs.add(os.path.dirname(src))
                shutil.move(src, dst)
            else:
                shutil.copy2(src, dst)

            success += 1
            if progress_cb:
                progress_cb(success)

        except Exception as exc:
            failed.append((fp.src, str(exc)))

    # Prune now-empty source directories (deepest first)
    if remove_empty and action == "move":
        for d in sorted(src_dirs, key=len, reverse=True):
            try:
                if os.path.isdir(d) and not os.listdir(d):
                    os.rmdir(d)
            except OSError:
                pass

    return {
        "success":  success,
        "skipped":  skipped,
        "failed":   failed,
    }
