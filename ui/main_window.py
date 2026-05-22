"""
FileOrganizer — Main Window
Scan multiple folders → preview the organisation plan → execute (move/copy).
"""

from __future__ import annotations

import os
from typing import Dict, List, Optional

from PyQt6.QtCore import Qt, QSettings, pyqtSlot
from PyQt6.QtGui import QColor, QDragEnterEvent, QDropEvent, QFont
from PyQt6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QCheckBox, QComboBox,
    QFileDialog, QFrame, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QProgressBar, QPushButton, QRadioButton,
    QSizePolicy, QSplitter, QStatusBar, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from core.organizer import (
    ALL_CATEGORIES, CATEGORY_ICONS, MODES, OrgPlan,
)
from ui.styles import DARK_STYLE
from ui.workers import ExecuteWorker, PlanWorker


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fmt_size(b: int) -> str:
    for u in ("B", "KB", "MB", "GB", "TB"):
        if b < 1024:
            return f"{b:.1f} {u}"
        b /= 1024  # type: ignore[assignment]
    return f"{b:.1f} PB"


# ---------------------------------------------------------------------------
# Drag-and-drop folder list (identical to FolderScan)
# ---------------------------------------------------------------------------

class FolderListWidget(QListWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setMinimumHeight(90)
        self.setToolTip("Drag folders here, or click '+ Add'")

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        for url in event.mimeData().urls():
            p = url.toLocalFile()
            if os.path.isdir(p):
                self.add_folder(p)
        event.acceptProposedAction()

    def add_folder(self, path: str) -> None:
        path = os.path.normpath(path)
        for i in range(self.count()):
            if self.item(i).text() == path:
                return
        item = QListWidgetItem(path)
        item.setToolTip(path)
        self.addItem(item)

    def all_folders(self) -> List[str]:
        return [self.item(i).text() for i in range(self.count())]


# ---------------------------------------------------------------------------
# Main Window
# ---------------------------------------------------------------------------

class MainWindow(QMainWindow):

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("FileOrganizer  —  Smart File Organiser")
        self.setMinimumSize(1180, 720)
        self.setStyleSheet(DARK_STYLE)

        self._plan:           Optional[OrgPlan]        = None
        self._plan_worker:    Optional[PlanWorker]     = None
        self._execute_worker: Optional[ExecuteWorker]  = None
        self._output_dir:     str                      = ""

        self._settings = QSettings("FileOrganizer", "App")

        self._build_ui()
        self._connect()
        self._restore_settings()

    # =========================================================================
    # UI construction
    # =========================================================================

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        vbox = QVBoxLayout(root)
        vbox.setContentsMargins(14, 12, 14, 8)
        vbox.setSpacing(8)

        # Header
        hdr = QHBoxLayout()
        title = QLabel("FileOrganizer")
        title.setObjectName("title")
        f = title.font(); f.setBold(True); f.setPointSize(17)
        title.setFont(f)
        self.lbl_stats = QLabel("Add folders → Preview → Organise")
        self.lbl_stats.setObjectName("stat")
        self.lbl_stats.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        hdr.addWidget(title); hdr.addStretch(); hdr.addWidget(self.lbl_stats)
        vbox.addLayout(hdr)

        # Splitter
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._build_left())
        splitter.addWidget(self._build_right())
        splitter.setSizes([310, 870])
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        vbox.addWidget(splitter, stretch=1)

        # Progress bar
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        self.progress.hide()
        vbox.addWidget(self.progress)

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self._status("Ready  —  Add source folders and configure options")

    # ── Left panel ────────────────────────────────────────────────────────────
    def _build_left(self) -> QWidget:
        panel = QWidget()
        panel.setFixedWidth(310)
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(0, 0, 12, 0)
        lay.setSpacing(10)

        # Source folders
        grp_src = QGroupBox("Source Folders")
        gsl = QVBoxLayout(grp_src)
        self.folder_list = FolderListWidget()
        gsl.addWidget(self.folder_list)
        row = QHBoxLayout()
        self.btn_add    = QPushButton("+ Add Folder"); self.btn_add.setObjectName("secondary")
        self.btn_remove = QPushButton("Remove");       self.btn_remove.setObjectName("secondary")
        row.addWidget(self.btn_add); row.addWidget(self.btn_remove)
        gsl.addLayout(row)
        lay.addWidget(grp_src)

        # Organise by
        grp_mode = QGroupBox("Organise By")
        gml = QVBoxLayout(grp_mode)
        self.combo_mode = QComboBox()
        for label, _, _ in MODES:
            self.combo_mode.addItem(label)
        self.combo_mode.setCurrentIndex(0)
        gml.addWidget(self.combo_mode)
        self.lbl_mode_hint = QLabel(MODES[0][2])
        self.lbl_mode_hint.setObjectName("hint")
        self.lbl_mode_hint.setWordWrap(True)
        gml.addWidget(self.lbl_mode_hint)
        lay.addWidget(grp_mode)

        # Output destination
        grp_out = QGroupBox("Output Destination")
        gol = QVBoxLayout(grp_out)

        self.rb_single = QRadioButton("Single output folder")
        self.rb_source = QRadioButton("Organise inside each source folder\n(creates an 'Organised' subfolder)")
        self.rb_single.setChecked(True)
        bg = QButtonGroup(self); bg.addButton(self.rb_single); bg.addButton(self.rb_source)

        self.row_out = QHBoxLayout()
        self.txt_output = QLineEdit()
        self.txt_output.setPlaceholderText("Choose output folder…")
        self.txt_output.setReadOnly(True)
        self.btn_browse = QPushButton("Browse")
        self.btn_browse.setObjectName("secondary")
        self.row_out.addWidget(self.txt_output)
        self.row_out.addWidget(self.btn_browse)

        gol.addWidget(self.rb_single)
        gol.addLayout(self.row_out)
        gol.addWidget(self.rb_source)
        lay.addWidget(grp_out)

        # Action
        grp_act = QGroupBox("File Action")
        gal = QVBoxLayout(grp_act)
        self.rb_move = QRadioButton("Move files  (faster, saves space)")
        self.rb_copy = QRadioButton("Copy files  (safer, originals kept)")
        self.rb_move.setChecked(True)
        bg2 = QButtonGroup(self); bg2.addButton(self.rb_move); bg2.addButton(self.rb_copy)
        self.cb_empty = QCheckBox("Remove empty folders after move")
        self.cb_empty.setChecked(True)
        gal.addWidget(self.rb_move)
        gal.addWidget(self.rb_copy)
        gal.addWidget(self.cb_empty)
        lay.addWidget(grp_act)

        # Buttons
        self.btn_preview = QPushButton("🔍  PREVIEW")
        self.btn_preview.setObjectName("preview")
        self.btn_preview.setFixedHeight(42)
        f2 = self.btn_preview.font(); f2.setBold(True); f2.setPointSize(12); self.btn_preview.setFont(f2)

        self.btn_go = QPushButton("▶  ORGANISE NOW")
        self.btn_go.setObjectName("go")
        self.btn_go.setFixedHeight(46)
        f3 = self.btn_go.font(); f3.setBold(True); f3.setPointSize(13); self.btn_go.setFont(f3)
        self.btn_go.setEnabled(False)

        lay.addWidget(self.btn_preview)
        lay.addWidget(self.btn_go)
        lay.addStretch()
        return panel

    # ── Right panel ───────────────────────────────────────────────────────────
    def _build_right(self) -> QWidget:
        panel = QWidget()
        vl = QVBoxLayout(panel)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(6)

        # Summary bar (shown after preview)
        self.summary_bar = QHBoxLayout()
        self.summary_bar.setSpacing(10)
        self._summary_cards: List[QFrame] = []
        vl.addLayout(self.summary_bar)

        # Dry-run notice
        self.lbl_dry = QLabel("⚠  This is a preview — no files have been moved yet.")
        self.lbl_dry.setObjectName("dry")
        self.lbl_dry.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_dry.hide()
        vl.addWidget(self.lbl_dry)

        # Plan tree
        lbl = QLabel("Organisation Plan")
        lbl.setObjectName("section")
        vl.addWidget(lbl)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["  Folder / Category", "Files", "Size"])
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setAnimated(True)
        self.tree.header().setStretchLastSection(False)
        self.tree.setColumnWidth(0, 420)
        self.tree.setColumnWidth(1, 90)
        self.tree.setColumnWidth(2, 110)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)

        # Empty-state placeholder
        self._placeholder = QTreeWidgetItem(self.tree)
        self._placeholder.setText(0, "  ← Add source folders and click  🔍 PREVIEW")
        self._placeholder.setForeground(0, QColor("#585b70"))

        vl.addWidget(self.tree, stretch=1)
        return panel

    # =========================================================================
    # Signal wiring
    # =========================================================================

    def _connect(self) -> None:
        self.btn_add.clicked.connect(self._add_folder)
        self.btn_remove.clicked.connect(self._remove_folders)
        self.btn_browse.clicked.connect(self._browse_output)
        self.btn_preview.clicked.connect(self._start_preview)
        self.btn_go.clicked.connect(self._start_execute)

        self.combo_mode.currentIndexChanged.connect(self._on_mode_changed)
        self.rb_source.toggled.connect(self._on_dest_toggled)
        self.rb_move.toggled.connect(
            lambda checked: self.cb_empty.setEnabled(checked)
        )

    # =========================================================================
    # Settings
    # =========================================================================

    def _restore_settings(self) -> None:
        for f in (self._settings.value("folders", []) or []):
            if isinstance(f, str) and os.path.isdir(f):
                self.folder_list.add_folder(f)
        saved_out = self._settings.value("output_dir", "")
        if saved_out and os.path.isdir(saved_out):
            self._output_dir = saved_out
            self.txt_output.setText(saved_out)

    def _save_settings(self) -> None:
        self._settings.setValue("folders",    self.folder_list.all_folders())
        self._settings.setValue("output_dir", self._output_dir)

    def closeEvent(self, event) -> None:
        self._save_settings()
        super().closeEvent(event)

    # =========================================================================
    # Left-panel slots
    # =========================================================================

    def _add_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Select Source Folder")
        if path:
            self.folder_list.add_folder(path)

    def _remove_folders(self) -> None:
        for item in self.folder_list.selectedItems():
            self.folder_list.takeItem(self.folder_list.row(item))

    def _browse_output(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Select Output Folder")
        if path:
            self._output_dir = path
            self.txt_output.setText(path)

    def _on_mode_changed(self, idx: int) -> None:
        self.lbl_mode_hint.setText(MODES[idx][2])
        # Invalidate any existing plan
        self._plan = None
        self.btn_go.setEnabled(False)

    def _on_dest_toggled(self, per_source: bool) -> None:
        self.txt_output.setEnabled(not per_source)
        self.btn_browse.setEnabled(not per_source)
        self._plan = None
        self.btn_go.setEnabled(False)

    # =========================================================================
    # Preview (scan + build plan)
    # =========================================================================

    def _start_preview(self) -> None:
        folders = self.folder_list.all_folders()
        if not folders:
            QMessageBox.warning(self, "No Folders", "Add at least one source folder.")
            return

        per_source = self.rb_source.isChecked()
        if not per_source and not self._output_dir:
            QMessageBox.warning(self, "No Output Folder",
                                "Please choose an output folder, or switch to\n"
                                "'Organise inside each source folder'.")
            return

        mode = MODES[self.combo_mode.currentIndex()][1]
        out  = self._output_dir if not per_source else "<per-source>"

        # Lock UI
        self.btn_preview.setEnabled(False)
        self.btn_go.setEnabled(False)
        self.btn_preview.setText("Scanning…")
        self.lbl_dry.hide()
        self.progress.setRange(0, 0)
        self.progress.show()
        self._clear_summary()

        self._plan_worker = PlanWorker(
            folders    = folders,
            output_dir = self._output_dir if not per_source else folders[0],
            mode       = mode,
            per_source = per_source,
        )
        self._plan_worker.progress.connect(self._on_scan_progress)
        self._plan_worker.status.connect(self._status)
        self._plan_worker.finished.connect(self._on_plan_ready)
        self._plan_worker.error.connect(self._on_worker_error)
        self._plan_worker.start()

    @pyqtSlot(int, float)
    def _on_scan_progress(self, total: int, fps: float) -> None:
        self._status(f"Scanning…  {total:,} files  ({fps:,.0f} files/sec)")

    @pyqtSlot(object)
    def _on_plan_ready(self, plan: OrgPlan) -> None:
        self._plan = plan
        self.progress.hide()
        self.btn_preview.setEnabled(True)
        self.btn_preview.setText("🔍  PREVIEW")

        if plan.total_files == 0:
            self.lbl_stats.setText("No files found matching criteria")
            self._status("Scan complete — no files to organise")
            return

        self.btn_go.setEnabled(True)
        self.lbl_stats.setText(
            f"{plan.total_files:,} files  ·  {_fmt_size(plan.total_size)}"
        )
        self._status(
            f"Preview ready — {plan.total_files:,} files  |  "
            f"Click  ▶ ORGANISE NOW  to proceed"
        )
        self.lbl_dry.show()

        out = (self._output_dir
               if not self.rb_source.isChecked()
               else os.path.join("<each source folder>", "Organised"))

        self._populate_summary(plan)
        self._populate_tree(plan, out)

    # ── Summary cards ─────────────────────────────────────────────────────────
    def _clear_summary(self) -> None:
        for card in self._summary_cards:
            self.summary_bar.removeWidget(card)
            card.deleteLater()
        self._summary_cards.clear()

    def _populate_summary(self, plan: OrgPlan) -> None:
        self._clear_summary()

        # Count by category
        counts: Dict[str, int] = {}
        sizes:  Dict[str, int] = {}
        for fp in plan.items:
            counts[fp.category] = counts.get(fp.category, 0) + 1
            sizes[fp.category]  = sizes.get(fp.category,  0) + fp.size

        for cat in ALL_CATEGORIES:
            if cat not in counts:
                continue
            icon = CATEGORY_ICONS.get(cat, "📁")
            card = QFrame()
            card.setObjectName("card")
            cl = QVBoxLayout(card)
            cl.setSpacing(2)
            cl.setContentsMargins(10, 8, 10, 8)

            top_lbl = QLabel(f"{icon}  {cat}")
            top_lbl.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
            count_lbl = QLabel(f"{counts[cat]:,} files")
            count_lbl.setObjectName("stat")
            size_lbl  = QLabel(_fmt_size(sizes[cat]))
            size_lbl.setObjectName("hint")

            cl.addWidget(top_lbl)
            cl.addWidget(count_lbl)
            cl.addWidget(size_lbl)

            self.summary_bar.addWidget(card)
            self._summary_cards.append(card)

        self.summary_bar.addStretch()

    # ── Plan tree ─────────────────────────────────────────────────────────────
    def _populate_tree(self, plan: OrgPlan, out_label: str) -> None:
        self.tree.setUpdatesEnabled(False)
        self.tree.clear()

        # Root node
        root_item = QTreeWidgetItem(self.tree)
        root_item.setText(0, f"📂  {out_label}")
        root_item.setText(1, f"{plan.total_files:,}")
        root_item.setText(2, _fmt_size(plan.total_size))
        root_item.setExpanded(True)
        _bold(root_item, 0)

        # Build nested tree from plan
        out_dir = (self._output_dir
                   if not self.rb_source.isChecked()
                   else "")

        nested = plan.nested_tree(out_dir)
        self._add_tree_nodes(root_item, nested, depth=0)

        self.tree.setUpdatesEnabled(True)

    def _add_tree_nodes(
        self,
        parent: QTreeWidgetItem,
        node:   Dict,
        depth:  int,
    ) -> None:
        CAT_COLORS = {
            "Images":    QColor("#a6e3a1"),
            "Videos":    QColor("#89b4fa"),
            "Documents": QColor("#f9e2af"),
            "Audio":     QColor("#cba6f7"),
            "Archives":  QColor("#fab387"),
            "Code":      QColor("#89dceb"),
            "Others":    QColor("#a6adc8"),
        }

        for key, child in sorted(node.items()):
            if key.startswith("__"):
                continue

            icon = CATEGORY_ICONS.get(key, "📂")
            indent = "   " * depth

            item = QTreeWidgetItem(parent)
            item.setText(0, f"{indent}{icon}  {key}")
            item.setText(1, f"{child['__count__']:,}")
            item.setText(2, _fmt_size(child["__size__"]))
            item.setExpanded(depth < 2)   # auto-expand first 2 levels

            # Colour the category row
            if key in CAT_COLORS:
                item.setForeground(0, CAT_COLORS[key])
                _bold(item, 0)

            # Recurse
            self._add_tree_nodes(item, child, depth + 1)

    # =========================================================================
    # Execute
    # =========================================================================

    def _start_execute(self) -> None:
        if not self._plan or self._plan.total_files == 0:
            QMessageBox.information(self, "Nothing to Do",
                                    "Run a preview first.")
            return

        action       = "move" if self.rb_move.isChecked() else "copy"
        remove_empty = self.cb_empty.isChecked() and action == "move"
        verb         = "Move" if action == "move" else "Copy"
        out          = (self._output_dir
                        if not self.rb_source.isChecked()
                        else "each source folder → Organised/")

        reply = QMessageBox.question(
            self, f"Confirm {verb}",
            f"{verb}  {self._plan.total_files:,}  files  "
            f"({_fmt_size(self._plan.total_size)})  to:\n\n"
            f"  {out}\n\n"
            f"{'⚠  Original files will be moved (not copied). ' if action == 'move' else '✅  Original files will be kept (copy mode).'}\n"
            f"{'🗑  Empty source folders will be removed.' if remove_empty else ''}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self.btn_go.setEnabled(False)
        self.btn_preview.setEnabled(False)
        self.lbl_dry.hide()
        self.progress.setRange(0, self._plan.total_files)
        self.progress.setValue(0)
        self.progress.show()
        self._status(f"{verb}ing files…")

        self._execute_worker = ExecuteWorker(
            plan         = self._plan,
            action       = action,
            remove_empty = remove_empty,
        )
        self._execute_worker.progress.connect(self._on_execute_progress)
        self._execute_worker.finished.connect(self._on_execute_finished)
        self._execute_worker.error.connect(self._on_worker_error)
        self._execute_worker.start()

    @pyqtSlot(int)
    def _on_execute_progress(self, done: int) -> None:
        self.progress.setValue(done)
        self._status(
            f"Organising…  {done:,} / {self._plan.total_files:,} files"
        )

    @pyqtSlot(dict)
    def _on_execute_finished(self, result: dict) -> None:
        self.progress.hide()
        self.btn_preview.setEnabled(True)
        self._plan = None
        self.btn_go.setEnabled(False)

        msg = (
            f"✅  Done!\n\n"
            f"Processed : {result['success']:,} files\n"
            f"Skipped   : {result['skipped']:,} files  (already in place / identical)\n"
        )
        if result["failed"]:
            msg += f"⚠  Failed  : {len(result['failed'])} files\n"
            msg += "\nFirst failure:\n" + result["failed"][0][1]

        QMessageBox.information(self, "Organise Complete", msg)
        self._status(
            f"Done  —  {result['success']:,} files organised  |  "
            f"{result['skipped']:,} skipped"
        )
        self.lbl_stats.setText(
            f"Processed: {result['success']:,}  ·  Skipped: {result['skipped']:,}"
        )

        # Clear tree to reflect completed state
        self.tree.clear()
        done_item = QTreeWidgetItem(self.tree)
        done_item.setText(0, f"  ✅  Organisation complete — {result['success']:,} files processed")
        done_item.setForeground(0, QColor("#a6e3a1"))

    # =========================================================================
    # Error handler
    # =========================================================================

    @pyqtSlot(str)
    def _on_worker_error(self, msg: str) -> None:
        self.progress.hide()
        self.btn_preview.setEnabled(True)
        self.btn_preview.setText("🔍  PREVIEW")
        QMessageBox.critical(self, "Error", msg)
        self._status("Error — " + msg[:120])

    # =========================================================================
    # Utility
    # =========================================================================

    def _status(self, msg: str) -> None:
        self.status_bar.showMessage(f"  {msg}")


# ---------------------------------------------------------------------------
# Tiny helper
# ---------------------------------------------------------------------------

def _bold(item: QTreeWidgetItem, col: int) -> None:
    f = item.font(col)
    f.setBold(True)
    item.setFont(col, f)
