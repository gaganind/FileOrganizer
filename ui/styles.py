DARK_STYLE = """
QMainWindow, QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
}

/* Tree */
QTreeWidget {
    background-color: #181825;
    border: 1px solid #313244;
    border-radius: 6px;
    alternate-background-color: #1e1e2e;
    outline: none;
}
QTreeWidget::item { padding: 4px 6px; }
QTreeWidget::item:selected  { background-color: #45475a; color: #cdd6f4; }
QTreeWidget::item:hover     { background-color: #313244; }
QHeaderView::section {
    background-color: #181825;
    color: #a6adc8;
    border: none;
    border-bottom: 1px solid #313244;
    border-right:  1px solid #313244;
    padding: 5px 8px;
    font-weight: 600;
}

/* Buttons */
QPushButton {
    background-color: #7c3aed;
    color: #fff;
    border: none;
    padding: 7px 16px;
    border-radius: 6px;
    font-weight: 600;
}
QPushButton:hover   { background-color: #6d28d9; }
QPushButton:pressed { background-color: #5b21b6; }
QPushButton:disabled{ background-color: #313244; color: #585b70; }

QPushButton#secondary { background-color: #313244; color: #cdd6f4; }
QPushButton#secondary:hover  { background-color: #45475a; }

QPushButton#go {
    background-color: #059669;
    font-size: 14px;
    font-weight: 700;
}
QPushButton#go:hover  { background-color: #047857; }

QPushButton#preview {
    background-color: #0284c7;
    font-size: 13px;
    font-weight: 700;
}
QPushButton#preview:hover { background-color: #0369a1; }

/* GroupBox */
QGroupBox {
    border: 1px solid #313244;
    border-radius: 6px;
    margin-top: 10px;
    padding: 10px 8px 8px 8px;
    color: #a6adc8;
    font-weight: 600;
    font-size: 12px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px; top: -1px;
    padding: 0 4px;
    background-color: #1e1e2e;
}

/* ComboBox */
QComboBox {
    background-color: #181825;
    border: 1px solid #313244;
    border-radius: 4px;
    padding: 5px 8px;
    color: #cdd6f4;
}
QComboBox:focus { border-color: #7c3aed; }
QComboBox::drop-down { border: none; width: 20px; }
QComboBox QAbstractItemView {
    background-color: #181825;
    color: #cdd6f4;
    selection-background-color: #7c3aed;
    border: 1px solid #45475a;
}

/* Radio */
QRadioButton { spacing: 7px; }
QRadioButton::indicator {
    width: 14px; height: 14px;
    border-radius: 7px;
    border: 2px solid #585b70;
    background: #181825;
}
QRadioButton::indicator:checked {
    background-color: #7c3aed;
    border-color: #7c3aed;
}

/* CheckBox */
QCheckBox { spacing: 7px; }
QCheckBox::indicator {
    width: 15px; height: 15px;
    border-radius: 3px;
    border: 2px solid #585b70;
    background: #181825;
}
QCheckBox::indicator:checked { background-color: #7c3aed; border-color: #7c3aed; }
QCheckBox::indicator:hover   { border-color: #7c3aed; }

/* Line Edit */
QLineEdit {
    background-color: #181825;
    border: 1px solid #313244;
    border-radius: 4px;
    padding: 5px 8px;
    color: #cdd6f4;
}
QLineEdit:focus { border-color: #7c3aed; }
QLineEdit:read-only { color: #a6adc8; }

/* List */
QListWidget {
    background-color: #181825;
    border: 1px solid #313244;
    border-radius: 6px;
    padding: 4px;
    outline: none;
}
QListWidget::item { padding: 5px 6px; border-radius: 4px; }
QListWidget::item:selected { background-color: #7c3aed; }
QListWidget::item:hover    { background-color: #313244; }

/* Progress */
QProgressBar {
    background-color: #313244;
    border: none; border-radius: 4px;
    height: 8px; color: transparent;
}
QProgressBar::chunk { background-color: #059669; border-radius: 4px; }

/* Status bar */
QStatusBar {
    background-color: #181825;
    color: #a6adc8;
    font-size: 12px;
    border-top: 1px solid #313244;
}

/* Scrollbar */
QScrollBar:vertical   { background:#181825; width:8px;  border-radius:4px; }
QScrollBar:horizontal { background:#181825; height:8px; border-radius:4px; }
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
    background:#45475a; border-radius:4px; min-height:24px; min-width:24px;
}
QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover { background:#585b70; }
QScrollBar::add-line:vertical,  QScrollBar::sub-line:vertical  { height:0; }
QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal{ width:0;  }

/* Splitter */
QSplitter::handle           { background-color:#313244; }
QSplitter::handle:horizontal{ width:2px;  }
QSplitter::handle:vertical  { height:2px; }

/* Tooltip */
QToolTip { background:#313244; color:#cdd6f4; border:1px solid #45475a; padding:4px 8px; border-radius:4px; }

/* Custom labels */
QLabel#title   { font-size:18px; font-weight:700; color:#cdd6f4; }
QLabel#section { font-size:12px; font-weight:700; color:#a6adc8; padding:3px 0; }
QLabel#stat    { color:#a6adc8; font-size:12px; }
QLabel#hint    { color:#585b70; font-size:11px; font-style:italic; }
QLabel#dry     { color:#f59e0b; font-size:12px; font-weight:600; }

/* Stat cards */
QFrame#card {
    background-color: #181825;
    border: 1px solid #313244;
    border-radius: 8px;
    padding: 8px;
}
"""
