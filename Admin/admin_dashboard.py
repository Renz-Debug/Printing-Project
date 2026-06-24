# =============================================================
# FILE: admin_dashboard.py  (TrackMyPrint — Admin)
# =============================================================

import csv
import json
import os
import shutil
import sys
from datetime import datetime as _dt

from PyQt5.QtCore import Qt, QDate, QTimer
from PyQt5.QtGui import QFont, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QCheckBox, QDateEdit, QDialog, QDoubleSpinBox,
    QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMainWindow, QMessageBox, QPushButton, QSpinBox,
    QTabWidget, QTableWidget, QTableWidgetItem, QTextEdit,
    QVBoxLayout, QWidget,
)
from db_config import get_db_connection


# ==============================================================
#  DESIGN TOKENS  — change here, applies everywhere
# ==============================================================
C_DARK   = "#111827"   # primary dark / header bg
C_DARK2  = "#1F2937"   # sidebar border
C_DARK3  = "#374151"   # hover dark
C_MID    = "#6B7280"   # secondary text / muted
C_LIGHT  = "#9CA3AF"   # placeholder / disabled text
C_BORDER = "#E5E7EB"   # default border
C_BG     = "#F9FAFB"   # page / input background
C_WHITE  = "#FFFFFF"
C_GREEN  = "#059669"
C_GREEN2 = "#047857"
C_AMBER  = "#D97706"
C_AMBER2 = "#B45309"
C_RED    = "#DC2626"
C_RED2   = "#B91C1C"
C_BLUE   = "#2563EB"

FONT_UI  = "Segoe UI"

# ==============================================================
#  ACTIVITY LOG HELPER  — call this anywhere to record an event
# ==============================================================
def log_activity(action: str, details: str = "", actor: str = "Admin"):
    """
    Insert one row into activity_logs.
    Creates the table automatically if it doesn't exist yet.
    Cannot be archived or deleted from the UI.
    """
    try:
        conn = get_db_connection()
        cur  = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS activity_logs (
                id         INT AUTO_INCREMENT PRIMARY KEY,
                actor      VARCHAR(100) NOT NULL DEFAULT 'Admin',
                action     VARCHAR(255) NOT NULL,
                details    TEXT,
                logged_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cur.execute(
            "INSERT INTO activity_logs (actor, action, details) VALUES (%s, %s, %s)",
            (actor, action, details)
        )
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f"[log_activity error] {e}")

# ==============================================================
#  SHARED STYLESHEETS
# ==============================================================
_TABLE_BASE = """
    QTableWidget {{
        background-color: {bg}; alternate-background-color: {alt};
        gridline-color: {C_BORDER}; border: 1px solid {C_BORDER};
        border-radius: 6px; selection-background-color: {bg};
    }}
    QTableWidget::item {{
        padding: 8px; color: {C_DARK}; background-color: {bg};
    }}
    QTableWidget::item:alternate {{ background-color: {alt}; color: {C_DARK}; }}
    QTableWidget::item:selected,
    QTableWidget::item:selected:active,
    QTableWidget::item:selected:!active,
    QTableWidget::item:focus {{
        background-color: {bg}; color: {C_DARK}; outline: none;
    }}
    QHeaderView::section {{
        background-color: {C_DARK}; color: white;
        padding: 10px; font-weight: bold; font-size: 12px;
        min-height: 38px; border: none;
    }}
""".format

ACTIVE_TABLE_STYLE  = _TABLE_BASE(bg=C_WHITE,  alt=C_BG,      C_DARK=C_DARK, C_BORDER=C_BORDER)
ARCHIVE_TABLE_STYLE = _TABLE_BASE(bg=C_WHITE,  alt=C_BG,      C_DARK=C_DARK, C_BORDER=C_BORDER)

# Shared inline-field style reused in dialogs
_FIELD_STYLE = f"""
    QLineEdit, QDoubleSpinBox, QSpinBox {{
        padding: 8px 12px; border: 1px solid {C_BORDER};
        border-radius: 6px; background-color: {C_WHITE};
        font-size: 12px; color: {C_DARK};
    }}
    QLineEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus {{
        border: 1.5px solid {C_MID};
    }}
"""

_LABEL_CAPS = f"color: {C_DARK3}; font-size: 11px; font-weight: bold; letter-spacing: 0.5px;"

_BTN_PRIMARY = f"""
    QPushButton {{
        background-color: {C_DARK}; color: white; border: none;
        padding: 8px 20px; border-radius: 6px;
        font-weight: bold; font-size: 12px;
    }}
    QPushButton:hover {{ background-color: {C_DARK3}; }}
    QPushButton:disabled {{ background-color: {C_BORDER}; color: {C_LIGHT}; }}
"""

_BTN_GHOST = f"""
    QPushButton {{
        background-color: #F3F4F6; color: {C_DARK3}; border: none;
        padding: 8px 20px; border-radius: 6px;
        font-weight: bold; font-size: 12px;
    }}
    QPushButton:hover {{ background-color: {C_BORDER}; }}
"""

_EXPORT_BTN_STYLE = f"""
    QPushButton {{
        background-color: {C_WHITE}; color: {C_DARK3};
        border: 1px solid #D1D5DB; border-radius: 6px;
        font-weight: 500; font-size: 12px; padding: 0 10px;
    }}
    QPushButton:hover {{ background-color: #F3F4F6; border-color: {C_LIGHT}; color: {C_DARK}; }}
    QPushButton:pressed {{ background-color: {C_BORDER}; }}
"""

_SUBNAV_BTN_STYLE = f"""
    QPushButton {{
        background-color: transparent; color: {C_MID}; border: none;
        padding: 10px 20px; font-weight: bold; font-size: 13px;
        border-bottom: 2px solid transparent;
    }}
    QPushButton:checked {{ color: {C_DARK}; border-bottom: 2px solid {C_DARK}; }}
    QPushButton:hover:!checked {{ color: {C_DARK3}; }}
"""

_SUBTAB_STYLE = f"""
    QTabWidget::pane {{
        border: 1px solid {C_BORDER}; border-radius: 0 0 8px 8px;
        background-color: {C_WHITE};
    }}
    QTabBar {{ height: 0px; }}
    QTabBar::tab {{ height: 0px; }}
"""

_PERIOD_BTN_STYLE = f"""
    QPushButton {{
        background-color: #F3F4F6; color: {C_MID};
        border: 1px solid {C_BORDER}; padding: 6px 16px;
        border-radius: 6px; font-weight: bold; font-size: 12px;
    }}
    QPushButton:checked {{ background-color: {C_DARK}; color: white; border-color: {C_DARK}; }}
    QPushButton:hover:!checked {{ background-color: {C_BORDER}; }}
"""

_CHECKBOX_STYLE = f"""
    QCheckBox::indicator {{
        width: 16px; height: 16px; border-radius: 3px;
        border: 1.5px solid #D1D5DB; background: {C_WHITE};
    }}
    QCheckBox::indicator:checked {{ background-color: {C_DARK}; border-color: {C_DARK}; }}
    QCheckBox::indicator:hover {{ border-color: {C_MID}; }}
"""

_ADD_BTN_STYLE = f"""
    QPushButton {{
        background-color: {C_DARK}; color: white; border: none;
        padding: 8px 18px; border-radius: 6px;
        font-weight: bold; font-size: 12px;
    }}
    QPushButton:hover {{ background-color: {C_DARK3}; }}
"""


# ==============================================================
#  MODULE-LEVEL WIDGET FACTORIES
# ==============================================================
def _make_btn(label, color_normal, color_hover, callback):
    btn = QPushButton(label)
    btn.setStyleSheet(f"""
        QPushButton {{
            background-color: {color_normal}; color: white; border: none;
            padding: 5px 12px; border-radius: 4px;
            font-weight: bold; font-size: 11px;
        }}
        QPushButton:hover {{ background-color: {color_hover}; }}
    """)
    btn.clicked.connect(callback)
    return btn


def _make_flat_btn(label, text_color, bg, bg_hover, callback):
    btn = QPushButton(label)
    btn.setStyleSheet(f"""
        QPushButton {{
            background-color: {bg}; color: {text_color};
            border: 1px solid {C_BORDER}; padding: 5px 12px;
            border-radius: 4px; font-weight: bold; font-size: 11px;
        }}
        QPushButton:hover {{ background-color: {bg_hover}; }}
    """)
    btn.clicked.connect(callback)
    return btn


def _cell_widget(*buttons):
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(6, 3, 6, 3)
    lay.setSpacing(5)
    for b in buttons:
        lay.addWidget(b)
    return w


def _checkbox_widget(checked=False, callback=None):
    """Return (container_widget, QCheckBox) — centered in a table cell."""
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setAlignment(Qt.AlignCenter)
    cb = QCheckBox()
    cb.setChecked(checked)
    cb.setStyleSheet(_CHECKBOX_STYLE)
    if callback:
        cb.stateChanged.connect(callback)
    lay.addWidget(cb)
    return w, cb


def _set_table_item(table, row, col, text):
    item = QTableWidgetItem(str(text))
    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
    item.setTextAlignment(Qt.AlignVCenter | Qt.AlignLeft)
    table.setItem(row, col, item)


def _placeholder_label(text):
    lbl = QLabel(text)
    lbl.setAlignment(Qt.AlignCenter)
    lbl.setStyleSheet(f"color: {C_LIGHT}; font-size: 12px; padding: 20px;")
    return lbl


def _make_dialog_header(title: str) -> QFrame:
    header = QFrame()
    header.setStyleSheet(f"QFrame {{ background-color: {C_DARK}; }}")
    header.setFixedHeight(56)
    hl = QHBoxLayout(header)
    hl.setContentsMargins(22, 0, 22, 0)
    lbl = QLabel(title)
    lbl.setFont(QFont(FONT_UI, 13, QFont.Bold))
    lbl.setStyleSheet(f"color: #F9FAFB; background: transparent;")
    hl.addWidget(lbl)
    hl.addStretch()
    return header


def _make_dialog_footer(*buttons) -> QWidget:
    footer = QWidget()
    footer.setStyleSheet(f"background-color: {C_WHITE}; border-top: 1px solid {C_BORDER};")
    footer.setFixedHeight(60)
    fl = QHBoxLayout(footer)
    fl.setContentsMargins(20, 10, 20, 10)
    fl.setSpacing(8)
    fl.addStretch()
    for b in buttons:
        fl.addWidget(b)
    return footer


def _make_cancel_btn(dialog):
    btn = QPushButton("Cancel")
    btn.setMinimumHeight(40)
    btn.setStyleSheet(_BTN_GHOST)
    btn.clicked.connect(dialog.reject)
    return btn


def _make_subnav(parent_widget, buttons: list) -> QFrame:
    """
    buttons: list of (label, slot) tuples.
    Returns (frame, list_of_qpushbuttons).
    """
    frame = QFrame()
    frame.setStyleSheet(f"""
        QFrame {{
            background-color: {C_WHITE};
            border: 1px solid {C_BORDER};
            border-bottom: none;
            border-radius: 8px 8px 0 0;
        }}
    """)
    lay = QHBoxLayout(frame)
    lay.setContentsMargins(10, 8, 10, 0)
    lay.setSpacing(4)
    btns = []
    for i, (label, slot) in enumerate(buttons):
        btn = QPushButton(label)
        btn.setCheckable(True)
        btn.setChecked(i == 0)
        btn.setStyleSheet(_SUBNAV_BTN_STYLE)
        btn.clicked.connect(slot)
        btns.append(btn)
        lay.addWidget(btn)
    lay.addStretch()
    return frame, btns


def _make_export_btn(callback) -> QPushButton:
    btn = QPushButton("⬇  Export CSV")
    btn.setMinimumHeight(38)
    btn.setFixedWidth(130)
    btn.setStyleSheet(_EXPORT_BTN_STYLE)
    btn.clicked.connect(callback)
    return btn


def _parse_row_date(date_val) -> QDate:
    """Try to parse a date value (date obj or string) into a QDate."""
    if hasattr(date_val, "year"):
        return QDate(date_val.year, date_val.month, date_val.day)
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            d = _dt.strptime(str(date_val)[:19], fmt)
            return QDate(d.year, d.month, d.day)
        except ValueError:
            continue
    return None


# ==============================================================
#  IMAGE PICKER MIXIN — shared by Add/Edit service dialogs
# ==============================================================
class _ImagePickerMixin:
    """Mix-in that adds browse/clear image logic to a dialog."""

    def _init_image_picker(self, body_layout, existing_path=""):
        self._image_path = existing_path

        lbl_style = _LABEL_CAPS
        body_layout.addWidget(QLabel("SERVICE IMAGE", styleSheet=lbl_style))

        img_row = QHBoxLayout()
        img_row.setSpacing(12)

        self.img_preview = QLabel()
        self.img_preview.setFixedSize(72, 72)
        self.img_preview.setAlignment(Qt.AlignCenter)
        self._refresh_preview()

        ir = QVBoxLayout()
        ir.setSpacing(6)
        self.img_filename = QLabel(
            os.path.basename(existing_path) if existing_path else "No file selected"
        )
        self.img_filename.setStyleSheet(
            f"color: {C_DARK if existing_path else C_LIGHT}; font-size: 11px;"
        )
        self.img_filename.setWordWrap(True)

        browse_btn = QPushButton("Browse Image…")
        browse_btn.setMinimumHeight(34)
        browse_btn.setStyleSheet(_BTN_PRIMARY)
        browse_btn.clicked.connect(self._browse_image)

        clear_btn = QPushButton("Clear")
        clear_btn.setMinimumHeight(28)
        clear_btn.setStyleSheet(_BTN_GHOST)
        clear_btn.clicked.connect(self._clear_image)

        ir.addWidget(self.img_filename)
        ir.addWidget(browse_btn)
        ir.addWidget(clear_btn)
        ir.addStretch()

        img_row.addWidget(self.img_preview)
        img_row.addLayout(ir)
        body_layout.addLayout(img_row)

    def _refresh_preview(self):
        if self._image_path and os.path.exists(self._image_path):
            self.img_preview.setPixmap(
                QPixmap(self._image_path).scaled(68, 68, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
            self.img_preview.setStyleSheet(
                f"QLabel {{ border: 1.5px solid {C_MID}; border-radius: 6px; background-color: {C_WHITE}; }}"
            )
        else:
            self.img_preview.clear()
            self.img_preview.setText("No image")
            self.img_preview.setStyleSheet(
                f"QLabel {{ border: 1.5px dashed #D1D5DB; border-radius: 6px; "
                f"background-color: {C_BG}; color: {C_LIGHT}; font-size: 10px; }}"
            )

    def _browse_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Service Image", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp)"
        )
        if path:
            self._image_path = path
            self.img_filename.setText(os.path.basename(path))
            self.img_filename.setStyleSheet(f"color: {C_DARK}; font-size: 11px;")
            self._refresh_preview()

    def _clear_image(self):
        self._image_path = ""
        self.img_filename.setText("No file selected")
        self.img_filename.setStyleSheet(f"color: {C_LIGHT}; font-size: 11px;")
        self._refresh_preview()


# ==============================================================
#  BULK TOOLBAR
# ==============================================================
class BulkToolbar(QFrame):
    def __init__(self, action_label, action_color, action_hover,
                 on_select_all, on_action,
                 action2_label=None, action2_color=None, action2_hover=None,
                 on_action2=None, parent=None):
        super().__init__(parent)
        self._on_select_all_cb = on_select_all
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {C_BG}; border: 1px solid {C_BORDER};
                border-radius: 6px;
            }}
        """)
        self.setFixedHeight(46)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 0, 14, 0)
        lay.setSpacing(12)

        self.select_all_cb = QCheckBox("Select All")
        self.select_all_cb.setStyleSheet(f"""
            QCheckBox {{ color: {C_DARK3}; font-size: 12px; font-weight: bold; spacing: 7px; }}
            QCheckBox::indicator {{
                width: 16px; height: 16px; border-radius: 3px;
                border: 1.5px solid #D1D5DB; background: {C_WHITE};
            }}
            QCheckBox::indicator:checked {{ background-color: {C_DARK}; border-color: {C_DARK}; }}
            QCheckBox::indicator:indeterminate {{ background-color: {C_LIGHT}; border-color: {C_LIGHT}; }}
        """)
        self.select_all_cb.stateChanged.connect(self._on_select_all)

        self.count_lbl = QLabel("")
        self.count_lbl.setStyleSheet(f"color: {C_MID}; font-size: 12px;")

        lay.addWidget(self.select_all_cb)
        lay.addWidget(self.count_lbl)
        lay.addStretch()

        def _bulk_btn(label, color, hover):
            btn = QPushButton(label)
            btn.setMinimumHeight(30)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {color}; color: white; border: none;
                    padding: 4px 16px; border-radius: 5px;
                    font-weight: bold; font-size: 12px;
                }}
                QPushButton:hover {{ background-color: {hover}; }}
                QPushButton:disabled {{ background-color: {C_BORDER}; color: {C_LIGHT}; }}
            """)
            btn.setEnabled(False)
            return btn

        self.action2_btn = None
        if action2_label and on_action2:
            self.action2_btn = _bulk_btn(action2_label, action2_color, action2_hover)
            self.action2_btn.clicked.connect(on_action2)
            lay.addWidget(self.action2_btn)

        self.action_btn = _bulk_btn(action_label, action_color, action_hover)
        self.action_btn.clicked.connect(on_action)
        lay.addWidget(self.action_btn)

    def _on_select_all(self, state):
        self._on_select_all_cb(state == Qt.Checked)

    def update_count(self, n, total):
        enabled = n > 0
        self.count_lbl.setText(f"{n} of {total} selected" if enabled else "")
        self.action_btn.setEnabled(enabled)
        if self.action2_btn:
            self.action2_btn.setEnabled(enabled)
        self.select_all_cb.blockSignals(True)
        if n == 0:
            self.select_all_cb.setCheckState(Qt.Unchecked)
        elif n == total:
            self.select_all_cb.setCheckState(Qt.Checked)
        else:
            self.select_all_cb.setCheckState(Qt.PartiallyChecked)
        self.select_all_cb.blockSignals(False)


# ==============================================================
#  SEARCH BAR
# ==============================================================
class SearchBar(QFrame):
    def __init__(self, placeholder, parent=None):
        super().__init__(parent)
        self._callbacks = []
        self.setStyleSheet(
            f"QFrame {{ background-color: {C_WHITE}; border: 1px solid {C_BORDER}; border-radius: 8px; }}"
        )
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(12)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(placeholder)
        self.search_input.setMinimumHeight(38)
        self.search_input.setFont(QFont(FONT_UI, 12))
        self.search_input.setStyleSheet(_FIELD_STYLE)
        self.search_input.textChanged.connect(self._notify)
        lay.addWidget(self.search_input)

    def on_change(self, callback):
        self._callbacks.append(callback)

    def _notify(self, *_):
        text = self.search_input.text().strip().lower()
        for cb in self._callbacks:
            cb(text)

    def get_values(self):
        return self.search_input.text().strip().lower()


# ==============================================================
#  FILTER BAR  (search + date range)
# ==============================================================
class FilterBar(QFrame):
    def __init__(self, placeholder, parent=None):
        super().__init__(parent)
        self._callbacks = []
        self.setStyleSheet(
            f"QFrame {{ background-color: {C_WHITE}; border: 1px solid {C_BORDER}; border-radius: 8px; }}"
        )
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(placeholder)
        self.search_input.setMinimumHeight(38)
        self.search_input.setFont(QFont(FONT_UI, 12))
        self.search_input.setStyleSheet(_FIELD_STYLE)
        self.search_input.textChanged.connect(self._notify)

        sep = QFrame()
        sep.setFrameShape(QFrame.VLine)
        sep.setFixedHeight(30)
        sep.setStyleSheet(f"color: {C_BORDER};")

        lbl_s = f"color: {C_MID}; font-size: 12px; font-weight: bold;"
        from_lbl = QLabel("From:", styleSheet=lbl_s)
        to_lbl   = QLabel("To:",   styleSheet=lbl_s)

        self.date_from = QDateEdit(calendarPopup=True)
        self.date_from.setDate(QDate.currentDate().addDays(-30))
        self.date_from.setMinimumHeight(38)
        self.date_from.setMinimumWidth(130)
        self.date_from.setStyleSheet(_FIELD_STYLE)
        self.date_from.dateChanged.connect(self._notify)

        self.date_to = QDateEdit(calendarPopup=True)
        self.date_to.setDate(QDate.currentDate())
        self.date_to.setMinimumHeight(38)
        self.date_to.setMinimumWidth(130)
        self.date_to.setStyleSheet(_FIELD_STYLE)
        self.date_to.dateChanged.connect(self._notify)

        reset_btn = QPushButton("Reset")
        reset_btn.setMinimumHeight(38)
        reset_btn.setMinimumWidth(72)
        reset_btn.setStyleSheet(_BTN_GHOST)
        reset_btn.clicked.connect(self._reset)

        lay.addWidget(self.search_input, 2)
        lay.addWidget(sep)
        lay.addWidget(from_lbl)
        lay.addWidget(self.date_from)
        lay.addWidget(to_lbl)
        lay.addWidget(self.date_to)
        lay.addWidget(reset_btn)

    def on_change(self, callback):
        self._callbacks.append(callback)

    def _notify(self, *_):
        t = self.search_input.text().strip().lower()
        for cb in self._callbacks:
            cb(t, self.date_from.date(), self.date_to.date())

    def get_values(self):
        return (
            self.search_input.text().strip().lower(),
            self.date_from.date(),
            self.date_to.date(),
        )

    def _reset(self):
        self.search_input.clear()
        self.date_from.setDate(QDate.currentDate().addDays(-30))
        self.date_to.setDate(QDate.currentDate())
        self._notify()


# ==============================================================
#  SORTABLE TABLE
# ==============================================================
class SortableTable(QTableWidget):
    def __init__(self, columns, sortable_cols, render_fn,
                 style=ACTIVE_TABLE_STYLE, parent=None):
        super().__init__(parent)
        self._all_rows = []
        self._sort_col = -1
        self._sort_asc = True
        self._sortable  = set(sortable_cols)
        self._render_fn = render_fn
        self._filter_fn   = None
        self._filter_text = ""
        self._filter_date_from = QDate.currentDate().addDays(-36500)
        self._filter_date_to   = QDate.currentDate().addDays(36500)

        self.setColumnCount(len(columns))
        self.setHorizontalHeaderLabels(columns)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.setAlternatingRowColors(True)
        self.setStyleSheet(style)
        self.setRowCount(0)
        self.verticalHeader().setVisible(False)
        self.setSortingEnabled(False)
        self.setSelectionMode(QTableWidget.NoSelection)
        self.setFocusPolicy(Qt.NoFocus)
        self.setEditTriggers(QTableWidget.NoEditTriggers)
        self.horizontalHeader().sectionClicked.connect(self._on_header_clicked)

    def set_data(self, rows):
        self._all_rows = list(rows)
        self._render_sorted_filtered()

    def attach_filter(self, filter_bar, filter_fn):
        self._filter_fn = filter_fn
        self._is_search_bar = isinstance(filter_bar, SearchBar)
        if self._is_search_bar:
            filter_bar.on_change(self._on_search_changed)
            self._filter_text = filter_bar.get_values()
        else:
            filter_bar.on_change(self._on_filter_changed)
            text, df, dt = filter_bar.get_values()
            self._filter_text = text
            self._filter_date_from = df
            self._filter_date_to   = dt

    def _on_search_changed(self, text):
        self._filter_text = text
        self._render_sorted_filtered()

    def _on_filter_changed(self, text, date_from, date_to):
        self._filter_text      = text
        self._filter_date_from = date_from
        self._filter_date_to   = date_to
        self._render_sorted_filtered()

    def _on_header_clicked(self, col):
        if col not in self._sortable:
            return
        self._sort_asc = not self._sort_asc if self._sort_col == col else True
        self._sort_col = col
        self._render_sorted_filtered()

    def _key_for(self, row, col):
        fns = getattr(self, "_col_key_fns", {})
        if col in fns:
            try:
                return fns[col](row)
            except Exception:
                pass
        val = list(row.values())[col] if isinstance(row, dict) else row[col]
        return str(val).lower()

    def _render_sorted_filtered(self):
        rows = self._all_rows
        if self._filter_fn:
            if getattr(self, "_is_search_bar", False):
                rows = [r for r in rows if self._filter_fn(r, self._filter_text)]
            else:
                rows = [r for r in rows if self._filter_fn(
                    r, self._filter_text, self._filter_date_from, self._filter_date_to
                )]
        if self._sort_col >= 0:
            rows = sorted(rows,
                          key=lambda r: self._key_for(r, self._sort_col),
                          reverse=not self._sort_asc)
        self._render_fn(self, rows)
        hdr = self.horizontalHeader()
        if self._sort_col >= 0:
            hdr.setSortIndicatorShown(True)
            hdr.setSortIndicator(
                self._sort_col,
                Qt.AscendingOrder if self._sort_asc else Qt.DescendingOrder
            )
        else:
            hdr.setSortIndicatorShown(False)


# ==============================================================
#  RECEIPT VIEW DIALOG
# ==============================================================
class ReceiptViewDialog(QDialog):
    def __init__(self, receipt_number: str, transaction_id: int,
                 issue_at: str, parent=None):
        super().__init__(parent)
        self._receipt_number = receipt_number
        self._transaction_id = transaction_id
        self._issue_at       = str(issue_at)
        self.setWindowTitle(f"Receipt — {receipt_number}")
        self.setFixedSize(480, 620)
        self.setWindowFlags(Qt.Dialog | Qt.WindowCloseButtonHint)
        self._build_ui()
        self._load_receipt_data()

    def _build_ui(self):
        self.setStyleSheet(f"QDialog {{ background-color: {C_BG}; }}")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_make_dialog_header(f"Receipt  {self._receipt_number}"))

        self.receipt_box = QTextEdit()
        self.receipt_box.setReadOnly(True)
        self.receipt_box.setStyleSheet(f"""
            QTextEdit {{
                background: {C_WHITE}; border: none;
                font-size: 11pt; font-family: "Courier New";
                color: {C_DARK}; padding: 18px 20px;
            }}
        """)
        root.addWidget(self.receipt_box, 1)

        close_btn = QPushButton("Close")
        close_btn.setMinimumHeight(40)
        close_btn.setStyleSheet(_BTN_GHOST)
        close_btn.clicked.connect(self.accept)
        root.addWidget(_make_dialog_footer(close_btn))

    def _load_receipt_data(self):
        try:
            conn = get_db_connection()
            cur  = conn.cursor()
            cur.execute(
                "SELECT total_amount, payment_method, payment_amount, change_amount "
                "FROM transactions WHERE id = %s", (self._transaction_id,)
            )
            txn = cur.fetchone()
            if txn is None:
                self.receipt_box.setPlainText("Transaction not found.")
                conn.close()
                return
            cur.execute(
                "SELECT s.name, ti.quantity, ti.unit_price "
                "FROM transactions_items ti "
                "JOIN services s ON ti.service_id = s.id "
                "WHERE ti.transaction_id = %s",
                (self._transaction_id,)
            )
            items = cur.fetchall()
            conn.close()
            self.receipt_box.setPlainText(
                self._format_receipt(items, txn[0], txn[1], txn[2], txn[3])
            )
        except Exception as e:
            self.receipt_box.setPlainText(f"Error loading receipt:\n{e}")

    def _format_receipt(self, items, total_amount, payment_method,
                         payment_amount, change_amount):
        W       = 42
        total   = float(total_amount)
        payment = float(payment_amount)
        change  = float(change_amount)
        pm      = str(payment_method or "Cash")
        try:
            date_str = _dt.strptime(self._issue_at[:19], "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d  %H:%M:%S")
        except Exception:
            date_str = self._issue_at

        lines = [
            "=" * W, "       PRINT SHOP RECEIPT", "=" * W,
            f"  Receipt : {self._receipt_number}",
            f"  Date    : {date_str}",
            f"  Method  : {pm}",
            "=" * W,
            f"  {'ITEM':<20} {'QTY':>4}  {'AMOUNT':>8}",
            "-" * W,
        ]
        subtotal = 0.0
        for name, qty, unit_price in items:
            lt = float(unit_price) * int(qty)
            subtotal += lt
            lines.append(f"  {name:<20} x{qty:>2}  P{lt:>7.2f}")
        lines += [
            "-" * W,
            f"  {'TOTAL':<26} P{subtotal:>7.2f}",
        ]
        if pm.lower() == "gcash":
            lines.append(f"  {'GCASH PAYMENT':<26} P{payment:>7.2f}")
        else:
            lines += [
                f"  {'PAYMENT':<26} P{payment:>7.2f}",
                f"  {'CHANGE':<26} P{change:>7.2f}",
            ]
        lines += ["=" * W, "    Thank you for your business!", "=" * W]
        return "\n".join(lines)


# ==============================================================
#  TICKET DETAIL DIALOG
# ==============================================================
class TicketDetailDialog(QDialog):
    STATUS_OPTIONS = ["Open", "In Progress", "Closed"]
    STATUS_COLORS  = {
        "Open":        (C_RED,   "#FEF2F2"),
        "In Progress": (C_AMBER, "#FFFBEB"),
        "Closed":      (C_MID,   "#F3F4F6"),
        "Resolved":    (C_GREEN, "#ECFDF5"),
    }

    def __init__(self, row, parent=None):
        super().__init__(parent)
        self._ticket_id   = row[0]
        self._customer    = str(row[1])
        self._subject     = str(row[2])
        self._status      = str(row[3])
        self._created_at  = str(row[4])
        self._description = str(row[5]) if row[5] else "No description provided."
        self._is_reprint  = str(row[2]).startswith("[REPRINT]")
        self.setWindowTitle(f"Ticket #{self._ticket_id}")
        self.setFixedSize(540, 420 if self._is_reprint else 480)
        self.setWindowFlags(Qt.Dialog | Qt.WindowCloseButtonHint)
        self._build_ui()

    def _badge_colors(self, status):
        return self.STATUS_COLORS.get(status, (C_MID, "#F3F4F6"))

    def _status_badge_style(self, status):
        fg, bg = self._badge_colors(status)
        return (f"QLabel {{ background-color: {bg}; color: {fg}; "
                f"border: 1px solid {fg}; border-radius: 10px; "
                f"padding: 3px 12px; font-weight: bold; font-size: 11px; }}")

    def _build_ui(self):
        self.setStyleSheet(f"QDialog {{ background-color: {C_BG}; }}")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header with live status badge
        header = QFrame()
        header.setStyleSheet(f"QFrame {{ background-color: {C_DARK}; }}")
        header.setFixedHeight(56)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(22, 0, 22, 0)
        htitle = QLabel(f"Ticket #{self._ticket_id}")
        htitle.setFont(QFont(FONT_UI, 13, QFont.Bold))
        htitle.setStyleSheet("color: #F9FAFB;")
        self._header_status = QLabel(self._status)
        self._header_status.setStyleSheet(self._status_badge_style(self._status))
        hl.addWidget(htitle)
        hl.addStretch()
        hl.addWidget(self._header_status)
        root.addWidget(header)

        body = QWidget()
        body.setStyleSheet(f"background-color: {C_BG};")
        bl = QVBoxLayout(body)
        bl.setContentsMargins(26, 20, 26, 20)
        bl.setSpacing(14)

        # Info card
        info_frame = QFrame()
        info_frame.setStyleSheet(
            f"QFrame {{ background: {C_WHITE}; border: 1px solid {C_BORDER}; border-radius: 6px; }}"
        )
        ifl = QVBoxLayout(info_frame)
        ifl.setContentsMargins(14, 12, 14, 12)
        ifl.setSpacing(6)
        for label, value in [
            ("Customer:", self._customer),
            ("Subject:",  self._subject),
            ("Filed:",    self._created_at),
        ]:
            rw = QWidget()
            rl = QHBoxLayout(rw)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(10)
            lb = QLabel(label)
            lb.setFixedWidth(90)
            lb.setStyleSheet(f"color: {C_MID}; font-size: 12px; font-weight: bold;")
            vl = QLabel(value)
            vl.setStyleSheet(f"color: {C_DARK}; font-size: 12px;")
            vl.setWordWrap(True)
            rl.addWidget(lb)
            rl.addWidget(vl, 1)
            ifl.addWidget(rw)
        bl.addWidget(info_frame)

        # Description
        bl.addWidget(QLabel("Description",
            styleSheet=f"color: {C_DARK}; font-size: 10px; font-weight: bold;"))
        desc_box = QTextEdit()
        desc_box.setReadOnly(True)
        desc_box.setPlainText(self._description)
        desc_box.setMinimumHeight(90)
        desc_box.setMaximumHeight(110)
        desc_box.setStyleSheet(f"""
            QTextEdit {{
                background: {C_WHITE}; border: 1px solid {C_BORDER};
                border-radius: 6px; padding: 8px; font-size: 12px; color: {C_DARK};
            }}
        """)
        bl.addWidget(desc_box)

        # Status section — reprint tickets only get Resolve, normal tickets get full controls
        if self._is_reprint:
            # Reprint badge
            reprint_badge = QLabel("Re-print Request — cashier has already handled this physically.")
            reprint_badge.setWordWrap(True)
            reprint_badge.setStyleSheet(
                f"background: #EFF6FF; color: #1D4ED8; border: 1px solid #BFDBFE; "
                f"border-radius: 6px; padding: 8px 12px; font-size: 12px;"
            )
            bl.addWidget(reprint_badge)
            bl.addStretch()
        else:
            # Status buttons
            bl.addWidget(QLabel("Change Status",
                styleSheet=f"color: {C_DARK}; font-size: 10px; font-weight: bold;"))
            status_row = QHBoxLayout()
            status_row.setSpacing(8)
            self._status_btns = {}
            for s in self.STATUS_OPTIONS:
                fg, bg = self._badge_colors(s)
                btn = QPushButton(s)
                btn.setCheckable(True)
                btn.setChecked(s == self._status)
                btn.setMinimumHeight(36)
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {C_BG}; color: {C_MID};
                        border: 1px solid {C_BORDER}; border-radius: 6px;
                        font-size: 12px; font-weight: bold; padding: 5px 14px;
                    }}
                    QPushButton:checked {{
                        background-color: {bg}; color: {fg}; border: 1.5px solid {fg};
                    }}
                    QPushButton:hover:!checked {{ background-color: #F3F4F6; }}
                """)
                btn.clicked.connect(lambda _, st=s: self._select_status(st))
                self._status_btns[s] = btn
                status_row.addWidget(btn)
            bl.addLayout(status_row)
            bl.addStretch()

        # Resolve button — always shown
        self._resolve_btn = QPushButton("Resolve Ticket")
        self._resolve_btn.setMinimumHeight(42)
        self._resolve_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {C_GREEN}; color: white; border: none;
                padding: 8px 22px; border-radius: 6px;
                font-weight: bold; font-size: 13px;
            }}
            QPushButton:hover {{ background-color: {C_GREEN2}; }}
            QPushButton:disabled {{ background-color: #D1FAE5; color: #6EE7B7; }}
        """)
        self._resolve_btn.setEnabled(self._status not in ("Closed", "Resolved"))
        self._resolve_btn.clicked.connect(self._resolve_ticket)
        bl.addWidget(self._resolve_btn)

        cancel_btn = _make_cancel_btn(self)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()
        btn_row.addWidget(cancel_btn)
        if not self._is_reprint:
            save_btn = QPushButton("Save Changes")
            save_btn.setMinimumHeight(40)
            save_btn.setStyleSheet(_BTN_PRIMARY)
            save_btn.clicked.connect(self._save_status)
            btn_row.addWidget(save_btn)
        bl.addLayout(btn_row)
        root.addWidget(body, 1)

    def _select_status(self, selected):
        self._status = selected
        self._header_status.setText(selected)
        self._header_status.setStyleSheet(self._status_badge_style(selected))
        if hasattr(self, '_status_btns'):
            for s, btn in self._status_btns.items():
                btn.setChecked(s == selected)
        self._resolve_btn.setEnabled(selected not in ("Closed", "Resolved"))

    def _resolve_ticket(self):
        self._select_status("Resolved")
        self._save_status()

    def _save_status(self):
        try:
            conn = get_db_connection()
            cur  = conn.cursor()
            cur.execute("UPDATE tickets SET status=%s WHERE id=%s",
                        (self._status, self._ticket_id))
            conn.commit()
            cur.close()
            conn.close()
            log_activity("Update Ticket Status",
                f"Ticket #{self._ticket_id} ('{self._subject}') "
                f"status set to '{self._status}'")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))


# ==============================================================
#  MANAGE VARIANTS DIALOG
# ==============================================================
class ManageVariantsDialog(QDialog):
    def __init__(self, svc, parent=None):
        super().__init__(parent)
        self._svc = svc
        self.setWindowTitle(f"Manage Variants — {svc['name']}")
        self.setFixedSize(560, 580)
        self.setStyleSheet(f"QDialog {{ background-color: {C_BG}; }}")
        self._build_ui()
        self._load_variants()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_make_dialog_header(f"Variants — {self._svc['name']}"))

        # Add-new row
        add_frame = QFrame()
        add_frame.setStyleSheet(
            f"QFrame {{ background-color: {C_WHITE}; border-bottom: 1px solid {C_BORDER}; }}"
        )
        add_frame.setFixedHeight(70)
        al = QHBoxLayout(add_frame)
        al.setContentsMargins(16, 14, 16, 14)
        al.setSpacing(8)

        self.new_name = QLineEdit()
        self.new_name.setPlaceholderText("Variant name…")
        self.new_name.setMinimumHeight(40)
        self.new_name.setStyleSheet(_FIELD_STYLE)
        self.new_name.returnPressed.connect(self._add_variant)

        self.new_price = QDoubleSpinBox()
        self.new_price.setRange(0, 99999.99)
        self.new_price.setDecimals(2)
        self.new_price.setPrefix("₱")
        self.new_price.setMinimumHeight(40)
        self.new_price.setFixedWidth(120)
        self.new_price.setStyleSheet(_FIELD_STYLE)

        stock_lbl = QLabel("Stock:", styleSheet=f"color: {C_MID}; font-size: 11px; font-weight: bold;")
        self.new_stock = QSpinBox()
        self.new_stock.setRange(0, 999999)
        self.new_stock.setMinimumHeight(40)
        self.new_stock.setFixedWidth(90)
        self.new_stock.setStyleSheet(_FIELD_STYLE)

        add_btn = QPushButton("+ Add")
        add_btn.setMinimumHeight(40)
        add_btn.setFixedWidth(76)
        add_btn.setStyleSheet(_BTN_PRIMARY)
        add_btn.clicked.connect(self._add_variant)

        al.addWidget(self.new_name, 1)
        al.addWidget(self.new_price)
        al.addWidget(stock_lbl)
        al.addWidget(self.new_stock)
        al.addWidget(add_btn)
        root.addWidget(add_frame)

        # Variants table
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["ID", "Variant Name", "Price", "Stock", "Actions"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 50)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.table.setColumnWidth(3, 80)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Fixed)
        self.table.setColumnWidth(4, 160)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(ACTIVE_TABLE_STYLE)
        self.table.verticalHeader().setVisible(False)
        self.table.setSortingEnabled(False)
        self.table.setSelectionMode(QTableWidget.NoSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.table, 1)

        close_btn = QPushButton("Close")
        close_btn.setMinimumHeight(40)
        close_btn.setStyleSheet(_BTN_GHOST)
        close_btn.clicked.connect(self.accept)
        root.addWidget(_make_dialog_footer(close_btn))

    def _load_variants(self):
        try:
            conn = get_db_connection()
            cur  = conn.cursor()
            cur.execute(
                "SELECT id, name, price, COALESCE(stock,0) "
                "FROM service_variants WHERE service_id=%s AND is_archived=0 ORDER BY id",
                (self._svc["id"],)
            )
            rows = cur.fetchall()
            conn.close()
        except Exception as e:
            QMessageBox.warning(self, "DB Error", str(e))
            return

        self.table.setRowCount(len(rows))
        for ri, (vid, vname, vprice, vstock) in enumerate(rows):
            self.table.setRowHeight(ri, 48)
            for ci, val in enumerate([str(vid), vname, f"₱{float(vprice):.2f}", f"{vstock} units"]):
                _set_table_item(self.table, ri, ci, val)
            edit_btn = _make_flat_btn("Edit", C_BLUE, "#EFF6FF", "#DBEAFE",
                lambda _, v=(vid, vname, float(vprice), int(vstock)): self._edit_variant(*v))
            del_btn = _make_btn("Delete", C_RED, C_RED2,
                lambda _, v=vid: self._delete_variant(v))
            self.table.setCellWidget(ri, 4, _cell_widget(edit_btn, del_btn))

    def _add_variant(self):
        name  = self.new_name.text().strip()
        price = self.new_price.value()
        stock = self.new_stock.value()
        if not name:
            QMessageBox.warning(self, "Validation", "Please enter a variant name.")
            return
        try:
            conn = get_db_connection()
            cur  = conn.cursor()
            cur.execute(
                "INSERT INTO service_variants (service_id, name, price, stock) VALUES (%s,%s,%s,%s)",
                (self._svc["id"], name, price, stock)
            )
            conn.commit()
            conn.close()
            log_activity("Add Variant",
                f"Added variant '{name}' (₱{price:.2f}, stock: {stock}) "
                f"to service '{self._svc['name']}' (ID {self._svc['id']})")
            self.new_name.clear()
            self.new_price.setValue(0)
            self.new_stock.setValue(0)
            self._load_variants()
        except Exception as e:
            QMessageBox.warning(self, "DB Error", str(e))

    def _edit_variant(self, vid, vname, vprice, vstock):
        dlg = QDialog(self)
        dlg.setWindowTitle("Edit Variant")
        dlg.setFixedSize(360, 280)
        dlg.setStyleSheet(f"QDialog {{ background-color: {C_BG}; }}")
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)

        for lbl_text, widget in [
            ("VARIANT NAME",    None),
            ("PRICE (₱)",       None),
            ("STOCK QUANTITY",  None),
        ]:
            lay.addWidget(QLabel(lbl_text, styleSheet=_LABEL_CAPS))

        lay.removeWidget(lay.itemAt(0).widget())  # rebuild properly

        lay2 = QVBoxLayout()
        lay2.setSpacing(8)
        name_inp = QLineEdit(vname)
        name_inp.setMinimumHeight(40)
        name_inp.setStyleSheet(_FIELD_STYLE)
        price_inp = QDoubleSpinBox()
        price_inp.setRange(0, 99999.99)
        price_inp.setDecimals(2)
        price_inp.setValue(vprice)
        price_inp.setMinimumHeight(40)
        price_inp.setStyleSheet(_FIELD_STYLE)
        stock_inp = QSpinBox()
        stock_inp.setRange(0, 999999)
        stock_inp.setValue(vstock)
        stock_inp.setMinimumHeight(40)
        stock_inp.setStyleSheet(_FIELD_STYLE)

        dlg2 = QDialog(self)
        dlg2.setWindowTitle("Edit Variant")
        dlg2.setFixedSize(360, 300)
        dlg2.setStyleSheet(f"QDialog {{ background-color: {C_BG}; }}")
        root2 = QVBoxLayout(dlg2)
        root2.setContentsMargins(24, 20, 24, 20)
        root2.setSpacing(10)

        for lbl, w in [("VARIANT NAME", name_inp), ("PRICE (₱)", price_inp), ("STOCK QUANTITY", stock_inp)]:
            root2.addWidget(QLabel(lbl, styleSheet=_LABEL_CAPS))
            root2.addWidget(w)

        save_btn = QPushButton("Save")
        save_btn.setMinimumHeight(38)
        save_btn.setStyleSheet(_BTN_PRIMARY)
        save_btn.clicked.connect(dlg2.accept)
        root2.addWidget(_make_dialog_footer(_make_cancel_btn(dlg2), save_btn))

        if dlg2.exec_() != QDialog.Accepted:
            return
        new_name  = name_inp.text().strip()
        new_price = price_inp.value()
        new_stock = stock_inp.value()
        if not new_name:
            QMessageBox.warning(self, "Validation", "Variant name cannot be empty.")
            return
        try:
            conn = get_db_connection()
            cur  = conn.cursor()
            cur.execute(
                "UPDATE service_variants SET name=%s, price=%s, stock=%s WHERE id=%s",
                (new_name, new_price, new_stock, vid)
            )
            conn.commit()
            conn.close()
            changes = []
            if new_name != vname:
                changes.append(f"name: '{vname}' → '{new_name}'")
            if new_price != vprice:
                changes.append(f"price: ₱{vprice:.2f} → ₱{new_price:.2f}")
            if new_stock != vstock:
                changes.append(f"stock: {vstock} → {new_stock}")
            detail = (", ".join(changes) if changes else "no changes")
            log_activity("Edit Variant",
                f"Edited variant ID {vid} in service '{self._svc['name']}' — {detail}")
            self._load_variants()
        except Exception as e:
            QMessageBox.warning(self, "DB Error", str(e))

    def _delete_variant(self, vid):
        if QMessageBox.question(self, "Move to Trash", "Move this variant to Trash?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            conn = get_db_connection()
            cur  = conn.cursor()
            cur.execute("SELECT id, service_id, name, price FROM service_variants WHERE id=%s", (vid,))
            row = cur.fetchone()
            if row:
                data = json.dumps({"id": row[0], "service_id": row[1],
                                   "name": row[2], "price": str(row[3]),
                                   "service_name": self._svc["name"]})
                cur.execute(
                    "INSERT INTO trash (record_type, record_id, record_data) VALUES (%s,%s,%s)",
                    ("variant", vid, data)
                )
                cur.execute("DELETE FROM service_variants WHERE id=%s", (vid,))
            conn.commit()
            conn.close()
            if row:
                log_activity("Delete Variant",
                    f"Deleted variant '{row[2]}' (ID {vid}) "
                    f"from service '{self._svc['name']}' (ID {self._svc['id']})")
            self._load_variants()
        except Exception as e:
            QMessageBox.warning(self, "DB Error", str(e))


# ==============================================================
#  ADD STOCK DIALOG
#  Shows all variants of a service in one place so the user
#  can top-up stock for every variant without opening each one.
# ==============================================================
class AddStockDialog(QDialog):
    """
    Lists every active variant for a service with their current
    stock.  The user enters how much to ADD (delta) per variant
    and clicks Save — all changes are committed in one go.
    """

    def __init__(self, services: list, parent=None):
        """services: list of dicts {id, name} — all active services."""
        super().__init__(parent)
        self._services     = services
        self._variant_rows = []
        self.setWindowTitle("Add Stock")
        self.setFixedSize(560, 620)
        self.setWindowFlags(Qt.Dialog | Qt.WindowCloseButtonHint)
        self.setStyleSheet(f"QDialog {{ background-color: {C_BG}; }}")
        self._build_ui()

    def _build_ui(self):
        from PyQt5.QtWidgets import QComboBox, QScrollArea
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(_make_dialog_header("Add Stock"))

        # ── Service picker ──
        picker_frame = QFrame()
        picker_frame.setStyleSheet(
            f"QFrame {{ background: {C_WHITE}; border-bottom: 1px solid {C_BORDER}; }}"
        )
        picker_frame.setFixedHeight(68)
        pl = QHBoxLayout(picker_frame)
        pl.setContentsMargins(20, 14, 20, 14)
        pl.setSpacing(12)

        svc_lbl = QLabel("Service:")
        svc_lbl.setStyleSheet(
            f"color: {C_MID}; font-size: 12px; font-weight: bold; background: transparent;"
        )
        svc_lbl.setFixedWidth(58)

        self._combo = QComboBox()
        self._combo.addItem("— Select a service —", userData=None)
        for svc in self._services:
            self._combo.addItem(svc["name"], userData=svc["id"])
        self._combo.setMinimumHeight(40)
        self._combo.setStyleSheet(f"""
            QComboBox {{
                border: 1.5px solid {C_BORDER}; border-radius: 6px;
                padding: 8px 12px; font-size: 13px; color: {C_DARK};
                background-color: {C_BG};
            }}
            QComboBox:focus {{ border-color: {C_MID}; background: {C_WHITE}; }}
            QComboBox::drop-down {{ width: 28px; border: none; }}
            QComboBox QAbstractItemView {{
                background: {C_WHITE}; border: 1px solid {C_BORDER};
                selection-background-color: {C_BG};
                selection-color: {C_DARK}; font-size: 13px;
            }}
        """)
        self._combo.currentIndexChanged.connect(self._on_service_changed)
        pl.addWidget(svc_lbl)
        pl.addWidget(self._combo, 1)
        root.addWidget(picker_frame)

        # ── Column headers (hidden until service chosen) ──
        self._col_hdr = QWidget()
        self._col_hdr.setStyleSheet(
            f"background-color: {C_BG}; border-bottom: 1px solid {C_BORDER};"
        )
        self._col_hdr.setFixedHeight(34)
        hl = QHBoxLayout(self._col_hdr)
        hl.setContentsMargins(20, 0, 20, 0)
        hl.setSpacing(0)
        for text, stretch in [("Variant", 3), ("Current Stock", 2), ("Add Qty", 2)]:
            lbl = QLabel(text)
            lbl.setStyleSheet(
                f"color: {C_MID}; font-size: 11px; font-weight: bold; "
                f"letter-spacing: 0.4px; background: transparent;"
            )
            hl.addWidget(lbl, stretch)
        self._col_hdr.hide()
        root.addWidget(self._col_hdr)

        # ── Scrollable variant rows ──
        self._scroll_content = QWidget()
        self._scroll_content.setStyleSheet(f"background-color: {C_WHITE};")
        self._rows_layout = QVBoxLayout(self._scroll_content)
        self._rows_layout.setContentsMargins(0, 0, 0, 0)
        self._rows_layout.setSpacing(0)

        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setStyleSheet(
            f"QScrollArea {{ border: none; background: {C_WHITE}; }}"
        )
        sa.setWidget(self._scroll_content)
        root.addWidget(sa, 1)

        # ── Footer ──
        self._err_lbl = QLabel("")
        self._err_lbl.setStyleSheet(
            f"color: {C_RED}; background: #FEF2F2; border: 1px solid #FECACA; "
            f"border-radius: 6px; padding: 8px 12px; font-size: 12px;"
        )
        self._err_lbl.setWordWrap(True)
        self._err_lbl.hide()

        self._save_btn = QPushButton("Save Stock")
        self._save_btn.setMinimumHeight(40)
        self._save_btn.setStyleSheet(_BTN_PRIMARY)
        self._save_btn.setEnabled(False)
        self._save_btn.clicked.connect(self._save)

        footer = QWidget()
        footer.setStyleSheet(
            f"background-color: {C_WHITE}; border-top: 1px solid {C_BORDER};"
        )
        footer.setFixedHeight(68)
        fl = QVBoxLayout(footer)
        fl.setContentsMargins(20, 8, 20, 8)
        fl.setSpacing(6)
        fl.addWidget(self._err_lbl)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()
        btn_row.addWidget(_make_cancel_btn(self))
        btn_row.addWidget(self._save_btn)
        fl.addLayout(btn_row)
        root.addWidget(footer)

        # Show placeholder initially
        self._show_placeholder("Select a service above to see its variants.")


    def _on_service_changed(self, index):
        self._err_lbl.hide()
        service_id = self._combo.currentData()
        if service_id is None:
            self._col_hdr.hide()
            self._save_btn.setEnabled(False)
            self._clear_rows()
            self._show_placeholder("Select a service above to see its variants.")
            return
        self._load_variants(service_id)

    def _clear_rows(self):
        while self._rows_layout.count():
            item = self._rows_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._variant_rows.clear()

    def _show_placeholder(self, text):
        self._clear_rows()
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet(f"color: {C_LIGHT}; font-size: 13px; padding: 40px;")
        self._rows_layout.addWidget(lbl)
        self._rows_layout.addStretch()

    def _load_variants(self, service_id: int):
        self._clear_rows()
        try:
            conn = get_db_connection()
            cur  = conn.cursor()
            cur.execute(
                "SELECT id, name, COALESCE(stock, 0) "
                "FROM service_variants "
                "WHERE service_id=%s AND is_archived=0 ORDER BY id",
                (service_id,)
            )
            variants = cur.fetchall()
            conn.close()
        except Exception as e:
            self._show_placeholder(f"Could not load variants: {e}")
            return

        if not variants:
            self._col_hdr.hide()
            self._save_btn.setEnabled(False)
            self._show_placeholder(
                "This service has no variants yet. Add variants first via Manage Variants."
            )
            return

        self._col_hdr.show()
        self._save_btn.setEnabled(True)

        alt = False
        for vid, vname, current_stock in variants:
            row_bg = C_BG if alt else C_WHITE
            alt = not alt

            row_w = QWidget()
            row_w.setStyleSheet(
                f"background-color: {row_bg}; border-bottom: 1px solid {C_BORDER};"
            )
            row_w.setFixedHeight(46)
            rl = QHBoxLayout(row_w)
            rl.setContentsMargins(20, 0, 20, 0)
            rl.setSpacing(8)

            name_lbl = QLabel(vname)
            name_lbl.setStyleSheet(
                f"color: {C_DARK}; font-size: 13px; font-weight: bold; background: transparent;"
            )

            if current_stock == 0:
                sc, sb, st = C_RED,   "#FEF2F2", "0  (out)"
            elif current_stock < 10:
                sc, sb, st = C_AMBER, "#FFFBEB", f"{current_stock}  (low)"
            else:
                sc, sb, st = C_GREEN, "#ECFDF5", str(current_stock)

            stock_badge = QLabel(st)
            stock_badge.setAlignment(Qt.AlignCenter)
            stock_badge.setStyleSheet(
                f"color: {sc}; background-color: {sb}; border: 1px solid {sc}; "
                f"border-radius: 10px; padding: 2px 10px; font-size: 12px; font-weight: bold;"
            )
            stock_badge.setFixedWidth(96)

            spin = QSpinBox()
            spin.setRange(0, 999999)
            spin.setValue(0)
            spin.setFixedWidth(96)
            spin.setFixedHeight(36)
            spin.setStyleSheet(f"""
                QSpinBox {{
                    border: 1.5px solid {C_BORDER}; border-radius: 6px;
                    padding: 4px 8px; font-size: 13px; color: {C_DARK};
                    background-color: {C_WHITE};
                }}
                QSpinBox:focus {{ border: 1.5px solid {C_MID}; }}
            """)

            rl.addWidget(name_lbl, 3)
            rl.addWidget(stock_badge, 0, Qt.AlignVCenter)
            rl.addWidget(spin, 0, Qt.AlignVCenter)
            self._rows_layout.addWidget(row_w)
            self._variant_rows.append((vid, vname, current_stock, spin))

        self._rows_layout.addStretch()

    def _save(self):
        self._err_lbl.hide()
        updates = [
            (spin.value(), vid)
            for vid, _, _, spin in self._variant_rows
            if spin.value() > 0
        ]
        if not updates:
            self._err_lbl.setText("Enter at least one quantity to add.")
            self._err_lbl.show()
            return
        try:
            conn = get_db_connection()
            cur  = conn.cursor()
            for add_qty, vid in updates:
                cur.execute(
                    "UPDATE service_variants SET stock = COALESCE(stock,0) + %s WHERE id=%s",
                    (add_qty, vid)
                )
            conn.commit()
            cur.close()
            conn.close()
            # Log each stock addition
            service_name = self._combo.currentText()
            for add_qty, vid in updates:
                vname = next((vn for v_id, vn, _, _ in self._variant_rows if v_id == vid), f"ID {vid}")
                log_activity("Add Stock",
                    f"Added {add_qty} unit(s) to variant '{vname}' "
                    f"under service '{service_name}'")
            # Reload so badges update — user can do another round without closing
            service_id = self._combo.currentData()
            if service_id:
                self._load_variants(service_id)
            QMessageBox.information(self, "Stock Updated", "✅  Stock updated successfully!")
        except Exception as e:
            self._err_lbl.setText(f"DB error: {e}")
            self._err_lbl.show()

    def _show_err(self, msg):
        self._err_lbl.setText(msg)
        self._err_lbl.show()


# ==============================================================
#  SERVICE DIALOG  (Add + Edit — unified)
# ==============================================================
class ServiceDialog(QDialog, _ImagePickerMixin):
    """
    Single dialog for both adding and editing a service.
    Pass svc=None for "Add", pass svc dict for "Edit".
    """
    def __init__(self, svc=None, parent=None):
        super().__init__(parent)
        self._svc    = svc
        is_edit      = svc is not None
        self.setWindowTitle("Edit Service" if is_edit else "Add New Service")
        self.setFixedSize(480, 440)
        self.setStyleSheet(f"QDialog {{ background-color: {C_BG}; }}")
        self._build_ui(is_edit)

    def _build_ui(self, is_edit):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(_make_dialog_header("Edit Service" if is_edit else "Add New Service"))

        body = QWidget()
        body.setStyleSheet(f"background-color: {C_BG};")
        bl = QVBoxLayout(body)
        bl.setContentsMargins(26, 22, 26, 18)
        bl.setSpacing(14)

        bl.addWidget(QLabel("SERVICE NAME", styleSheet=_LABEL_CAPS))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Book Binding")
        self.name_input.setMinimumHeight(40)
        self.name_input.setStyleSheet(_FIELD_STYLE)
        if is_edit:
            self.name_input.setText(self._svc["name"])
        bl.addWidget(self.name_input)

        bl.addWidget(QLabel("UNIT PRICE (₱)", styleSheet=_LABEL_CAPS))
        self.price_input = QDoubleSpinBox()
        self.price_input.setRange(0, 99999.99)
        self.price_input.setDecimals(2)
        self.price_input.setMinimumHeight(40)
        self.price_input.setStyleSheet(_FIELD_STYLE)
        if is_edit:
            self.price_input.setValue(self._svc["price"])
        bl.addWidget(self.price_input)

        existing = self._svc.get("image_path", "") if is_edit else ""
        self._init_image_picker(bl, existing_path=existing)
        bl.addStretch()

        save_label = "Save Changes" if is_edit else "Add Service"
        save_btn = QPushButton(save_label)
        save_btn.setMinimumHeight(40)
        save_btn.setStyleSheet(_BTN_PRIMARY)
        save_btn.clicked.connect(self._on_save)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()
        btn_row.addWidget(_make_cancel_btn(self))
        btn_row.addWidget(save_btn)
        bl.addLayout(btn_row)
        root.addWidget(body, 1)

    def _on_save(self):
        if not self.name_input.text().strip():
            QMessageBox.warning(self, "Validation", "Please enter a service name.")
            return
        self.accept()

    def get_service_data(self):
        return {
            "name":       self.name_input.text().strip(),
            "price":      self.price_input.value(),
            "image_path": self._image_path,
        }


# ==============================================================
#  ADMIN DASHBOARD  (main window)
# ==============================================================
# ==============================================================
#  SALES REPORT DIALOG + PDF GENERATOR
# ==============================================================
class SalesReportDialog(QDialog):
    """
    Choose Daily, Weekly or Yearly, pick date range, preview summary,
    then export a clean PDF report.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Sales Report")
        self.setFixedSize(520, 480)
        self.setWindowFlags(Qt.Dialog | Qt.WindowCloseButtonHint)
        self.setStyleSheet(f"QDialog {{ background-color: {C_BG}; }}")
        self._build_ui()
        self._refresh_preview()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(_make_dialog_header("Sales Report"))

        body = QWidget()
        body.setStyleSheet(f"background: {C_BG};")
        bl = QVBoxLayout(body)
        bl.setContentsMargins(26, 22, 26, 18)
        bl.setSpacing(16)

        # ── Report type toggle ──
        type_row = QHBoxLayout()
        type_row.setSpacing(8)
        self._type_btns = {}
        for t in ["Daily", "Weekly", "Yearly"]:
            btn = QPushButton(t)
            btn.setCheckable(True)
            btn.setChecked(t == "Daily")
            btn.setFixedHeight(36)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: #F3F4F6; color: {C_MID};
                    border: 1px solid {C_BORDER}; border-radius: 6px;
                    font-weight: bold; font-size: 13px;
                    font-family: 'Segoe UI'; padding: 0 24px;
                }}
                QPushButton:checked {{
                    background: {C_DARK}; color: white; border-color: {C_DARK};
                }}
                QPushButton:hover:!checked {{ background: {C_BORDER}; }}
            """)
            btn.clicked.connect(lambda _, tp=t: self._switch_type(tp))
            self._type_btns[t] = btn
            type_row.addWidget(btn)
        type_row.addStretch()
        bl.addLayout(type_row)

        # ── Date pickers ──
        date_frame = QFrame()
        date_frame.setStyleSheet(
            f"QFrame {{ background: {C_WHITE}; border: 1px solid {C_BORDER}; border-radius: 8px; }}"
        )
        dfl = QHBoxLayout(date_frame)
        dfl.setContentsMargins(16, 12, 16, 12)
        dfl.setSpacing(12)

        lbl_s = f"color: {C_MID}; font-size: 12px; font-weight: bold;"
        date_s = f"""
            QDateEdit {{
                border: 1.5px solid {C_BORDER}; border-radius: 6px;
                padding: 6px 10px; font-size: 12px; color: {C_DARK};
                background: {C_BG};
            }}
            QDateEdit:focus {{ border-color: {C_MID}; background: {C_WHITE}; }}
            QDateEdit::drop-down {{ width: 22px; border: none; }}
        """

        dfl.addWidget(QLabel("From:", styleSheet=lbl_s))
        self._date_from = QDateEdit(calendarPopup=True)
        self._date_from.setDate(QDate.currentDate())
        self._date_from.setMinimumHeight(38)
        self._date_from.setStyleSheet(date_s)
        self._date_from.dateChanged.connect(self._refresh_preview)
        dfl.addWidget(self._date_from)

        dfl.addWidget(QLabel("To:", styleSheet=lbl_s))
        self._date_to = QDateEdit(calendarPopup=True)
        self._date_to.setDate(QDate.currentDate())
        self._date_to.setMinimumHeight(38)
        self._date_to.setStyleSheet(date_s)
        self._date_to.dateChanged.connect(self._refresh_preview)
        dfl.addWidget(self._date_to)
        dfl.addStretch()
        bl.addWidget(date_frame)

        # ── Preview summary card ──
        preview_frame = QFrame()
        preview_frame.setStyleSheet(
            f"QFrame {{ background: {C_WHITE}; border: 1px solid {C_BORDER}; border-radius: 8px; }}"
        )
        pfl = QVBoxLayout(preview_frame)
        pfl.setContentsMargins(18, 14, 18, 14)
        pfl.setSpacing(8)
        prev_title = QLabel("Preview")
        prev_title.setFont(QFont(FONT_UI, 10, QFont.Bold))
        prev_title.setStyleSheet(f"color: {C_MID};")
        pfl.addWidget(prev_title)

        self._preview_grid = QWidget()
        self._preview_grid.setStyleSheet("background: transparent;")
        self._pg_layout = QVBoxLayout(self._preview_grid)
        self._pg_layout.setContentsMargins(0, 0, 0, 0)
        self._pg_layout.setSpacing(4)
        pfl.addWidget(self._preview_grid)
        bl.addWidget(preview_frame)
        bl.addStretch()

        # ── Buttons ──
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        cancel_btn = _make_cancel_btn(self)
        export_btn = QPushButton("Export PDF")
        export_btn.setMinimumHeight(40)
        export_btn.setStyleSheet(_BTN_PRIMARY)
        export_btn.clicked.connect(self._export_pdf)
        btn_row.addStretch()
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(export_btn)
        bl.addLayout(btn_row)
        root.addWidget(body, 1)

    def _switch_type(self, t):
        for tp, btn in self._type_btns.items():
            btn.setChecked(tp == t)
        # Auto-set date range
        today = QDate.currentDate()
        if t == "Daily":
            self._date_from.setDate(today)
            self._date_to.setDate(today)
        elif t == "Weekly":
            self._date_from.setDate(today.addDays(-6))
            self._date_to.setDate(today)
        else:  # Yearly
            self._date_from.setDate(QDate(today.year(), 1, 1))
            self._date_to.setDate(QDate(today.year(), 12, 31))
        self._refresh_preview()

    def _get_report_data(self):
        df = self._date_from.date().toString("yyyy-MM-dd")
        dt = self._date_to.date().toString("yyyy-MM-dd")
        try:
            conn = get_db_connection()
            cur  = conn.cursor()

            # Summary totals
            cur.execute("""
                SELECT COUNT(*), COALESCE(SUM(total_amount),0),
                       COALESCE(SUM(CASE WHEN payment_method='Cash' THEN total_amount ELSE 0 END),0),
                       COALESCE(SUM(CASE WHEN payment_method='GCash' THEN total_amount ELSE 0 END),0)
                FROM transactions
                WHERE is_archived=0
                  AND DATE(transaction_date) BETWEEN %s AND %s
            """, (df, dt))
            summary = cur.fetchone()

            # Top services
            cur.execute("""
                SELECT s.name, SUM(ti.quantity) AS qty,
                       SUM(ti.quantity * ti.unit_price) AS revenue
                FROM transactions_items ti
                JOIN services s ON ti.service_id = s.id
                JOIN transactions t ON ti.transaction_id = t.id
                WHERE t.is_archived=0
                  AND DATE(t.transaction_date) BETWEEN %s AND %s
                GROUP BY s.id, s.name
                ORDER BY revenue DESC
            """, (df, dt))
            services = cur.fetchall()

            # All transactions
            cur.execute("""
                SELECT t.id, t.customer_name,
                       COALESCE(t.contact_number,'—'),
                       COALESCE((SELECT GROUP_CONCAT(s.name SEPARATOR ', ')
                                 FROM transactions_items ti
                                 JOIN services s ON ti.service_id=s.id
                                 WHERE ti.transaction_id=t.id),'N/A'),
                       t.total_amount, t.payment_method,
                       t.transaction_date, t.status
                FROM transactions t
                WHERE t.is_archived=0
                  AND DATE(t.transaction_date) BETWEEN %s AND %s
                ORDER BY t.transaction_date DESC
            """, (df, dt))
            transactions = cur.fetchall()
            conn.close()
            return summary, services, transactions, df, dt
        except Exception as e:
            return None, None, None, df, dt

    def _refresh_preview(self):
        # Clear grid
        while self._pg_layout.count():
            item = self._pg_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        summary, services, transactions, df, dt = self._get_report_data()
        if summary is None:
            self._pg_layout.addWidget(QLabel("Could not load data."))
            return

        count, total, cash, gcash = summary

        def _stat_row(label, value, bold=False):
            w = QWidget()
            w.setStyleSheet("background: transparent;")
            rl = QHBoxLayout(w)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(0)
            lbl = QLabel(label)
            lbl.setStyleSheet(
                f"color: {C_MID}; font-size: 12px; background: transparent;"
            )
            val = QLabel(value)
            val.setStyleSheet(
                f"color: {C_DARK}; font-size: 12px; "
                f"{'font-weight: bold;' if bold else ''} background: transparent;"
            )
            rl.addWidget(lbl, 1)
            rl.addWidget(val)
            return w

        self._pg_layout.addWidget(_stat_row("Transactions", str(count)))
        self._pg_layout.addWidget(_stat_row(
            "Total Revenue", f"P{float(total):,.2f}", bold=True))
        self._pg_layout.addWidget(_stat_row("Cash", f"P{float(cash):,.2f}"))
        self._pg_layout.addWidget(_stat_row("GCash", f"P{float(gcash):,.2f}"))
        self._pg_layout.addWidget(_stat_row(
            "Period", f"{df}  to  {dt}"))

    def _export_pdf(self):
        from PyQt5.QtWidgets import QFileDialog
        summary, services, transactions, df, dt = self._get_report_data()
        if summary is None:
            QMessageBox.critical(self, "Error", "Could not load report data.")
            return

        report_type = next(t for t, b in self._type_btns.items() if b.isChecked())
        default_name = f"sales_report_{report_type.lower()}_{df}.pdf"
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Sales Report", default_name, "PDF Files (*.pdf)"
        )
        if not path:
            return

        try:
            _generate_sales_pdf(path, summary, services, transactions, df, dt, report_type)
            QMessageBox.information(
                self, "Export Successful",
                f"Report saved to:\n{path}"
            )
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))


def _generate_sales_pdf(path, summary, services, transactions, df, dt, report_type):
    """Generate a clean sales report PDF using reportlab."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
    )
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT

    W, H = A4
    doc = SimpleDocTemplate(
        path, pagesize=A4,
        leftMargin=18*mm, rightMargin=18*mm,
        topMargin=16*mm, bottomMargin=16*mm
    )

    # ── Colour palette (no Unicode peso sign — use plain P) ──
    DARK   = colors.HexColor("#111827")
    MID    = colors.HexColor("#6B7280")
    LIGHT  = colors.HexColor("#9CA3AF")
    BG     = colors.HexColor("#F9FAFB")
    GREEN  = colors.HexColor("#059669")
    BORDER = colors.HexColor("#E5E7EB")
    HDR_BG = colors.HexColor("#111827")

    styles = getSampleStyleSheet()
    def _style(name, **kw):
        s = ParagraphStyle(name, parent=styles["Normal"], **kw)
        return s

    title_style  = _style("title",  fontSize=20, textColor=DARK,  spaceAfter=2,  fontName="Helvetica-Bold")
    sub_style    = _style("sub",    fontSize=10, textColor=MID,   spaceAfter=8)
    head2_style  = _style("head2",  fontSize=12, textColor=DARK,  spaceBefore=14, spaceAfter=4, fontName="Helvetica-Bold")
    normal_style = _style("norm",   fontSize=9,  textColor=DARK)
    right_style  = _style("right",  fontSize=9,  textColor=DARK,  alignment=TA_RIGHT)
    bold_style   = _style("bold",   fontSize=9,  textColor=DARK,  fontName="Helvetica-Bold")

    count, total, cash, gcash = summary
    period_str = df if report_type == "Daily" else f"{df} to {dt}"

    story = []

    # ── Title block ──
    story.append(Paragraph("PRINT SHOP", title_style))
    story.append(Paragraph(f"{report_type} Sales Report", sub_style))
    story.append(Paragraph(f"Period: {period_str}", sub_style))
    story.append(HRFlowable(width="100%", thickness=1, color=BORDER, spaceAfter=10))

    # ── Summary cards row ──
    summary_data = [
        ["Transactions", "Total Revenue", "Cash", "GCash"],
        [
            str(count),
            f"P{float(total):,.2f}",
            f"P{float(cash):,.2f}",
            f"P{float(gcash):,.2f}",
        ]
    ]
    summary_table = Table(summary_data, colWidths=[(W - 36*mm) / 4] * 4)
    summary_table.setStyle(TableStyle([
        ("BACKGROUND",  (0,0), (-1,0), BG),
        ("FONTNAME",    (0,0), (-1,0), "Helvetica"),
        ("FONTSIZE",    (0,0), (-1,0), 8),
        ("TEXTCOLOR",   (0,0), (-1,0), MID),
        ("FONTNAME",    (0,1), (-1,1), "Helvetica-Bold"),
        ("FONTSIZE",    (0,1), (-1,1), 14),
        ("TEXTCOLOR",   (0,1), (-1,1), DARK),
        ("ALIGN",       (0,0), (-1,-1), "CENTER"),
        ("VALIGN",      (0,0), (-1,-1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0,0), (-1,-1), [BG]),
        ("BOX",         (0,0), (-1,-1), 0.5, BORDER),
        ("INNERGRID",   (0,0), (-1,-1), 0.5, BORDER),
        ("TOPPADDING",  (0,0), (-1,-1), 8),
        ("BOTTOMPADDING",(0,0),(-1,-1), 8),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 14))

    # ── Top Services ──
    if services:
        story.append(Paragraph("Services Breakdown", head2_style))
        svc_data = [["Service", "Qty Sold", "Revenue"]]
        for sname, qty, rev in services:
            svc_data.append([sname, str(int(qty)), f"P{float(rev):,.2f}"])
        col_w = (W - 36*mm) / 3
        svc_table = Table(svc_data, colWidths=[col_w*1.6, col_w*0.7, col_w*0.7])
        svc_table.setStyle(TableStyle([
            ("BACKGROUND",   (0,0), (-1,0), HDR_BG),
            ("TEXTCOLOR",    (0,0), (-1,0), colors.white),
            ("FONTNAME",     (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE",     (0,0), (-1,-1), 9),
            ("ALIGN",        (1,0), (-1,-1), "CENTER"),
            ("ROWBACKGROUNDS",(0,1),(-1,-1), [colors.white, BG]),
            ("BOX",          (0,0), (-1,-1), 0.5, BORDER),
            ("INNERGRID",    (0,0), (-1,-1), 0.5, BORDER),
            ("TOPPADDING",   (0,0), (-1,-1), 6),
            ("BOTTOMPADDING",(0,0), (-1,-1), 6),
            ("LEFTPADDING",  (0,0), (-1,-1), 8),
        ]))
        story.append(svc_table)
        story.append(Spacer(1, 14))

    # ── Transaction Log ──
    if transactions:
        story.append(Paragraph("Transaction Log", head2_style))
        txn_data = [["ID", "Customer", "Services", "Amount", "Method", "Date"]]
        for row in transactions:
            tid, cname, contact, snames, amount, method, date, status = row
            txn_data.append([
                str(tid),
                str(cname or "Walk-in"),
                str(snames)[:28] + ("..." if len(str(snames)) > 28 else ""),
                f"P{float(amount):,.2f}",
                str(method or "Cash"),
                str(date)[:16],
            ])

        avail_w = W - 36*mm
        col_widths = [
            avail_w * 0.07,   # ID
            avail_w * 0.17,   # Customer
            avail_w * 0.28,   # Services
            avail_w * 0.14,   # Amount
            avail_w * 0.12,   # Method
            avail_w * 0.22,   # Date
        ]
        txn_table = Table(txn_data, colWidths=col_widths, repeatRows=1)
        txn_table.setStyle(TableStyle([
            ("BACKGROUND",   (0,0), (-1,0), HDR_BG),
            ("TEXTCOLOR",    (0,0), (-1,0), colors.white),
            ("FONTNAME",     (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTNAME",     (0,1), (-1,-1), "Helvetica"),
            ("FONTSIZE",     (0,0), (-1,-1), 8),
            ("ROWBACKGROUNDS",(0,1),(-1,-1), [colors.white, BG]),
            ("ALIGN",        (3,0), (4,-1), "CENTER"),
            ("BOX",          (0,0), (-1,-1), 0.5, BORDER),
            ("INNERGRID",    (0,0), (-1,-1), 0.5, BORDER),
            ("TOPPADDING",   (0,0), (-1,-1), 5),
            ("BOTTOMPADDING",(0,0), (-1,-1), 5),
            ("LEFTPADDING",  (0,0), (-1,-1), 6),
        ]))
        story.append(txn_table)

    # ── Footer ──
    story.append(Spacer(1, 16))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER))
    from datetime import datetime as _dt2
    story.append(Paragraph(
        f"Generated on {_dt2.now().strftime('%Y-%m-%d %H:%M')}  —  TrackMyPrint Admin",
        _style("footer", fontSize=8, textColor=LIGHT, alignment=TA_CENTER, spaceBefore=6)
    ))

    doc.build(story)


# ==============================================================
#  STOCK OVERVIEW DIALOG
# ==============================================================
class StockOverviewDialog(QDialog):
    """
    Popup showing all services as collapsible rows.
    Click a service to expand its variants with stock levels.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Stock Overview")
        self.setMinimumSize(640, 520)
        self.resize(700, 580)
        self.setWindowFlags(Qt.Dialog | Qt.WindowCloseButtonHint | Qt.WindowMaximizeButtonHint)
        self.setStyleSheet(f"QDialog {{ background-color: {C_BG}; }}")
        self._expanded = {}
        self._variant_widgets = {}
        self._arrow_labels = {}
        self._build_ui()
        self._load()

    def _build_ui(self):
        from PyQt5.QtWidgets import QScrollArea
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header
        header = QFrame()
        header.setStyleSheet(f"QFrame {{ background-color: {C_DARK}; }}")
        header.setFixedHeight(56)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(22, 0, 22, 0)
        hl.setSpacing(12)
        title = QLabel("Stock Overview")
        title.setFont(QFont(FONT_UI, 13, QFont.Bold))
        title.setStyleSheet("color: #F9FAFB; background: transparent;")
        self._summary_lbl = QLabel("")
        self._summary_lbl.setStyleSheet(
            f"color: {C_LIGHT}; font-size: 11px; background: transparent;"
        )
        hl.addWidget(title)
        hl.addStretch()
        hl.addWidget(self._summary_lbl)
        root.addWidget(header)

        # Search bar
        search_frame = QFrame()
        search_frame.setStyleSheet(
            f"QFrame {{ background: {C_WHITE}; border-bottom: 1px solid {C_BORDER}; }}"
        )
        search_frame.setFixedHeight(54)
        sl = QHBoxLayout(search_frame)
        sl.setContentsMargins(16, 8, 16, 8)
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search service or variant...")
        self._search.setMinimumHeight(36)
        self._search.setStyleSheet(f"""
            QLineEdit {{
                border: 1.5px solid {C_BORDER}; border-radius: 6px;
                padding: 6px 12px; font-size: 12px;
                color: {C_DARK}; background: {C_BG};
            }}
            QLineEdit:focus {{ border-color: {C_MID}; background: {C_WHITE}; }}
        """)
        self._search.textChanged.connect(self._filter)
        sl.addWidget(self._search)
        root.addWidget(search_frame)

        # Column headers
        col_hdr = QWidget()
        col_hdr.setStyleSheet(
            f"background: #F1F5F9; border-bottom: 1px solid {C_BORDER};"
        )
        col_hdr.setFixedHeight(32)
        chl = QHBoxLayout(col_hdr)
        chl.setContentsMargins(16, 0, 16, 0)
        chl.setSpacing(0)
        for txt, stretch in [("Service / Variant", 4), ("Stock", 1), ("Status", 1)]:
            lbl = QLabel(txt)
            lbl.setStyleSheet(
                f"color: {C_MID}; font-size: 10px; font-weight: bold; "
                f"letter-spacing: 0.5px; background: transparent;"
            )
            chl.addWidget(lbl, stretch)
        root.addWidget(col_hdr)

        # Scrollable rows
        self._scroll_content = QWidget()
        self._scroll_content.setStyleSheet(f"background: {C_WHITE};")
        self._rows_layout = QVBoxLayout(self._scroll_content)
        self._rows_layout.setContentsMargins(0, 0, 0, 0)
        self._rows_layout.setSpacing(0)

        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setStyleSheet(f"""
            QScrollArea {{ border: none; background: {C_WHITE}; }}
            QScrollBar:vertical {{
                width: 6px; background: {C_BG};
            }}
            QScrollBar::handle:vertical {{
                background: #D1D5DB; border-radius: 3px; min-height: 24px;
            }}
            QScrollBar::handle:vertical:hover {{ background: {C_LIGHT}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
        """)
        sa.setWidget(self._scroll_content)
        self._scroll_area = sa
        root.addWidget(sa, 1)

        # Footer
        footer = QWidget()
        footer.setStyleSheet(
            f"background: {C_WHITE}; border-top: 1px solid {C_BORDER};"
        )
        footer.setFixedHeight(56)
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(20, 10, 20, 10)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.setFixedHeight(36)
        refresh_btn.setStyleSheet(f"""
            QPushButton {{
                background: {C_BG}; color: {C_DARK3};
                border: 1px solid {C_BORDER}; border-radius: 6px;
                font-weight: bold; font-size: 12px; padding: 0 18px;
            }}
            QPushButton:hover {{ background: {C_BORDER}; }}
        """)
        refresh_btn.clicked.connect(self._load)
        close_btn = QPushButton("Close")
        close_btn.setFixedHeight(36)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background: {C_DARK}; color: white; border: none;
                border-radius: 6px; font-weight: bold;
                font-size: 12px; padding: 0 24px;
            }}
            QPushButton:hover {{ background: {C_DARK3}; }}
        """)
        close_btn.clicked.connect(self.accept)
        fl.addWidget(refresh_btn)
        fl.addStretch()
        fl.addWidget(close_btn)
        root.addWidget(footer)

    def _load(self):
        # Clear
        while self._rows_layout.count():
            item = self._rows_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._variant_widgets.clear()
        self._arrow_labels.clear()

        try:
            conn = get_db_connection()
            cur  = conn.cursor()
            cur.execute(
                "SELECT id, name FROM services WHERE is_archived=0 ORDER BY name"
            )
            services = cur.fetchall()

            total_out = total_low = 0

            for i, (sid, sname) in enumerate(services):
                cur.execute(
                    "SELECT name, COALESCE(stock,0) FROM service_variants "
                    "WHERE service_id=%s AND is_archived=0 ORDER BY name",
                    (sid,)
                )
                variants = cur.fetchall()
                total_stock = sum(v[1] for v in variants)
                has_out  = any(v[1] == 0   for v in variants)
                has_low  = any(0 < v[1] <= 10 for v in variants)
                total_out += sum(1 for v in variants if v[1] == 0)
                total_low += sum(1 for v in variants if 0 < v[1] <= 10)

                # ── Service row ──
                row_bg = C_BG if i % 2 else C_WHITE
                svc_row = QFrame()
                svc_row.setObjectName(f"svc_{sid}")
                svc_row.setStyleSheet(f"""
                    QFrame#svc_{sid} {{
                        background: {row_bg};
                        border-bottom: 1px solid {C_BORDER};
                    }}
                    QFrame#svc_{sid}:hover {{ background: #EFF6FF; }}
                """)
                svc_row.setCursor(Qt.PointingHandCursor)
                svc_row.setFixedHeight(48)

                rl = QHBoxLayout(svc_row)
                rl.setContentsMargins(16, 0, 16, 0)
                rl.setSpacing(10)

                expanded = self._expanded.get(sid, False)
                arrow = QLabel("▼" if expanded else "▶")
                arrow.setFixedWidth(14)
                arrow.setStyleSheet(
                    f"color: {C_MID}; font-size: 9px; background: transparent;"
                )
                self._arrow_labels[sid] = arrow

                name_lbl = QLabel(sname)
                name_lbl.setFont(QFont(FONT_UI, 12, QFont.Bold))
                name_lbl.setStyleSheet(
                    f"color: {C_DARK}; background: transparent;"
                )

                count_lbl = QLabel(
                    f"{len(variants)} variant{'s' if len(variants) != 1 else ''}"
                )
                count_lbl.setStyleSheet(
                    f"color: {C_LIGHT}; font-size: 11px; background: transparent;"
                )

                total_lbl = QLabel(f"{total_stock:,}")
                total_lbl.setStyleSheet(
                    f"color: {C_DARK3}; font-size: 12px; font-weight: bold; background: transparent;"
                )
                total_lbl.setFixedWidth(60)

                if has_out:
                    bc, bb, bt = C_RED,   "#FEF2F2", "Out of Stock"
                elif has_low:
                    bc, bb, bt = C_AMBER, "#FFFBEB", "Low Stock"
                else:
                    bc, bb, bt = C_GREEN, "#ECFDF5", "OK"

                badge = QLabel(bt)
                badge.setAlignment(Qt.AlignCenter)
                badge.setFixedWidth(92)
                badge.setStyleSheet(
                    f"color: {bc}; background: {bb}; border: 1px solid {bc}; "
                    f"border-radius: 10px; padding: 2px 8px; "
                    f"font-size: 11px; font-weight: bold;"
                )

                rl.addWidget(arrow)
                rl.addWidget(name_lbl, 1)
                rl.addWidget(count_lbl)
                rl.addWidget(total_lbl)
                rl.addWidget(badge)
                self._rows_layout.addWidget(svc_row)

                # ── Variants panel ──
                vp = QWidget()
                vp.setStyleSheet(
                    f"background: #FAFBFF; border-bottom: 1px solid {C_BORDER};"
                )
                vpl = QVBoxLayout(vp)
                vpl.setContentsMargins(0, 0, 0, 0)
                vpl.setSpacing(0)

                for j, (vname, vstock) in enumerate(variants):
                    v_bg = C_WHITE if j % 2 else C_BG
                    v_row = QWidget()
                    v_row.setStyleSheet(
                        f"background: {v_bg}; border-bottom: 1px solid #F3F4F6;"
                    )
                    v_row.setFixedHeight(38)
                    vrl = QHBoxLayout(v_row)
                    vrl.setContentsMargins(46, 0, 16, 0)
                    vrl.setSpacing(0)

                    vname_lbl = QLabel(vname)
                    vname_lbl.setStyleSheet(
                        f"color: {C_DARK}; font-size: 12px; background: transparent;"
                    )

                    if vstock == 0:
                        sc, st = C_RED,   "0"
                    elif vstock <= 10:
                        sc, st = C_AMBER, str(vstock)
                    else:
                        sc, st = C_GREEN, f"{vstock:,}"

                    vstk_lbl = QLabel(st)
                    vstk_lbl.setStyleSheet(
                        f"color: {sc}; font-size: 12px; font-weight: bold; background: transparent;"
                    )

                    vstat = ("Out of Stock" if vstock == 0
                             else "Low" if vstock <= 10
                             else "In Stock")
                    vstat_lbl = QLabel(vstat)
                    vstat_lbl.setStyleSheet(
                        f"color: {sc}; font-size: 11px; background: transparent;"
                    )

                    vrl.addWidget(vname_lbl, 4)
                    vrl.addWidget(vstk_lbl, 1)
                    vrl.addWidget(vstat_lbl, 1)
                    vpl.addWidget(v_row)

                vp.setVisible(expanded)
                self._rows_layout.addWidget(vp)
                self._variant_widgets[sid] = vp

                svc_row.mousePressEvent = (
                    lambda e, s=sid: self._toggle(s)
                )

            self._rows_layout.addStretch()
            conn.close()

            # Update summary label
            parts = []
            if total_out: parts.append(f"{total_out} out of stock")
            if total_low: parts.append(f"{total_low} low")
            self._summary_lbl.setText(
                "  ·  ".join(parts) if parts else f"{len(services)} services"
            )

        except Exception as e:
            err = QLabel(f"Could not load stock data: {e}")
            err.setStyleSheet(f"color: {C_RED}; padding: 16px;")
            self._rows_layout.addWidget(err)

    def _toggle(self, service_id: int):
        current = self._expanded.get(service_id, False)
        self._expanded[service_id] = not current
        panel = self._variant_widgets.get(service_id)
        if panel:
            panel.setVisible(not current)
        arrow = self._arrow_labels.get(service_id)
        if arrow:
            arrow.setText("▼" if not current else "▶")
        # Scroll expanded panel into view
        if not current and panel:
            QTimer.singleShot(50, lambda p=panel: self._scroll_area.ensureWidgetVisible(p, 0, 16))

    def _filter(self, text):
        text = text.strip().lower()
        for sid, panel in self._variant_widgets.items():
            # Check if service name matches
            svc_row = self._rows_layout.itemAt(
                self._rows_layout.indexOf(panel) - 1
            )
            # Simple approach: show/hide whole service block based on text
            show_svc = True
            if text:
                # find the name label in variants
                match_found = False
                for j in range(panel.layout().count()):
                    w = panel.layout().itemAt(j).widget()
                    if w:
                        lbl = w.layout().itemAt(0).widget() if w.layout() else None
                        if lbl and text in lbl.text().lower():
                            match_found = True
                            break
                # Also check service name itself
                arrow = self._arrow_labels.get(sid)
                # walk up to find the svc_row frame
                for k in range(self._rows_layout.count()):
                    item = self._rows_layout.itemAt(k)
                    if item and item.widget():
                        w = item.widget()
                        if w.objectName() == f"svc_{sid}":
                            name_lbl = w.layout().itemAt(1).widget()
                            if name_lbl and text in name_lbl.text().lower():
                                match_found = True
                            w.setVisible(match_found)
                            break
                panel.setVisible(match_found and self._expanded.get(sid, False))
            else:
                # No filter — restore all service rows
                for k in range(self._rows_layout.count()):
                    item = self._rows_layout.itemAt(k)
                    if item and item.widget():
                        w = item.widget()
                        if w.objectName() == f"svc_{sid}":
                            w.setVisible(True)
                            break
                panel.setVisible(self._expanded.get(sid, False))


class AdminDashboard(QMainWindow):

    def __init__(self, landing_page=None):
        super().__init__()
        self.landing_page = landing_page
        self.setWindowTitle("TrackMyPrint — Admin")
        self.setGeometry(100, 100, 1400, 900)

        self._checkboxes: dict = {}

        self.init_ui()
        self._apply_global_stylesheet()

        # Initial data load
        self._reload_all()

        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self._auto_refresh)
        self._refresh_timer.start(5000)

    # ----------------------------------------------------------
    #  RELOAD / REFRESH
    # ----------------------------------------------------------
    def _reload_all(self):
        self.load_live_stats()
        self.load_transactions()
        self.load_archived_transactions()
        self.load_receipts()
        self.load_receipts_archived()
        self.load_services()
        self.load_archived_services()
        self.load_tickets()
        self.load_resolved_tickets()
        self.load_closed_tickets()
        self.load_archived_tickets()
        self.load_trash_transactions()
        self.load_trash_receipts()
        self.load_trash_services()
        self.load_trash_tickets()
        self.load_trash_variants()
        self.load_activity_logs()

    def _auto_refresh(self):
        saved = self._save_checked_state()
        self._reload_all()
        self._restore_checked_state(saved)

    # ----------------------------------------------------------
    #  CHECKBOX HELPERS
    # ----------------------------------------------------------
    def _get_checked_ids(self, key):
        return [rid for rid, cb in self._checkboxes.get(key, {}).items() if cb.isChecked()]

    def _select_all_for(self, key, checked):
        for cb in self._checkboxes.get(key, {}).values():
            cb.setChecked(checked)

    def _update_bulk_toolbar(self, key, toolbar, total):
        toolbar.update_count(len(self._get_checked_ids(key)), total)

    def _save_checked_state(self) -> dict:
        return {key: set(self._get_checked_ids(key)) for key in self._checkboxes}

    def _restore_checked_state(self, saved: dict):
        for key, ids in saved.items():
            if not ids:
                continue
            for rid, cb in self._checkboxes.get(key, {}).items():
                if rid in ids:
                    cb.blockSignals(True)
                    cb.setChecked(True)
                    cb.blockSignals(False)
        toolbar_map = {
            "txn_active":        (self._bulk_txn_active,        self.transactions_table),
            "txn_archived":      (self._bulk_txn_archived,      self.archived_transactions_table),
            "receipts_active":   (self._bulk_receipts_active,   self.receipts_table),
            "receipts_archived": (self._bulk_receipts_archived, self.archived_receipts_table),
            "services_active":   (self._bulk_services_active,   self.services_table),
            "services_archived": (self._bulk_services_archived, self.archive_table),
            "tickets_active":    (self._bulk_tickets_active,    self.tickets_table),
            "tickets_resolved":  (self._bulk_tickets_resolved,  self.resolved_tickets_table),
            "tickets_closed":    (self._bulk_tickets_closed,    self.closed_tickets_table),
            "tickets_archived":  (self._bulk_tickets_archived,  self.archived_tickets_table),
            "trash_txn":         (self._bulk_trash_txn,         self.trash_txn_table),
            "trash_receipts":    (self._bulk_trash_receipts,    self.trash_receipts_table),
            "trash_services":    (self._bulk_trash_services,    self.trash_services_table),
            "trash_tickets":     (self._bulk_trash_tickets,     self.trash_tickets_table),
            "trash_variants":    (self._bulk_trash_variants,    self.trash_variants_table),
        }
        for key, (toolbar, table) in toolbar_map.items():
            self._update_bulk_toolbar(key, toolbar, table.rowCount())

    # ----------------------------------------------------------
    #  CSV EXPORT
    # ----------------------------------------------------------
    def _export_csv(self, headers, rows, default_filename):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", default_filename, "CSV Files (*.csv)"
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                writer.writerows(rows)
            QMessageBox.information(self, "Export Successful",
                f"✅  Exported {len(rows)} row(s) to:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))

    def _export_transactions_csv(self, table, filename):
        headers = ["ID", "Customer", "Contact", "Service", "Amount", "Date", "Status", "Payment"]
        rows = []
        for ri in range(table.rowCount()):
            rows.append([
                (table.item(ri, ci).text() if table.item(ri, ci) else "")
                for ci in range(1, 9)
            ])
        self._export_csv(headers, rows, filename)

    def _export_receipts_csv(self, table, filename):
        headers = ["Receipt #", "Transaction ID", "Date", "Status"]
        rows = []
        for ri in range(table.rowCount()):
            rows.append([
                (table.item(ri, ci).text() if table.item(ri, ci) else "")
                for ci in range(1, 5)
            ])
        self._export_csv(headers, rows, filename)

    # ----------------------------------------------------------
    #  DB HELPER
    # ----------------------------------------------------------
    def _db_exec(self, query, params=(), many=False, fetch=False):
        """Minimal helper: connect → execute → commit → close. Returns rows or None."""
        conn = get_db_connection()
        cur  = conn.cursor()
        try:
            if many:
                cur.executemany(query, params)
            else:
                cur.execute(query, params)
            conn.commit()
            if fetch:
                return cur.fetchall()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "DB Error", str(e))
        finally:
            cur.close()
            conn.close()
        return None

    # ----------------------------------------------------------
    #  LOGOUT
    # ----------------------------------------------------------
    def handle_logout(self):
        if QMessageBox.question(self, "Logout", "Are you sure you want to logout?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            log_activity("Logout", "Admin logged out of the dashboard")
            self._refresh_timer.stop()
            try:
                from admin_login import LoginWindow
                self.login_window = LoginWindow(landing_page=self.landing_page)
                self.login_window.show()
            except ImportError:
                QMessageBox.critical(self, "Error", "Could not find admin_login.py.")
                return
            self.close()

    # ----------------------------------------------------------
    #  GLOBAL STYLESHEET
    # ----------------------------------------------------------
    def _apply_global_stylesheet(self):
        self.setStyleSheet(f"""
            QMainWindow {{ background-color: {C_BG}; }}
            QLabel {{ color: {C_DARK}; }}
            QWidget {{ font-family: '{FONT_UI}'; }}
        """)

    # ----------------------------------------------------------
    #  MAIN LAYOUT
    # ----------------------------------------------------------
    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main = QVBoxLayout(central)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)
        main.addWidget(self._create_top_bar())
        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)
        content.addWidget(self._create_sidebar())
        content.addWidget(self._create_tabs(), 1)
        main.addLayout(content, 1)

    # ----------------------------------------------------------
    #  TOP BAR  — flat, no gradient
    # ----------------------------------------------------------
    def _create_top_bar(self):
        bar = QFrame()
        bar.setStyleSheet(f"""
            QFrame {{
                background-color: {C_WHITE};
                border-bottom: 1px solid {C_BORDER};
            }}
        """)
        bar.setFixedHeight(64)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(24, 0, 24, 0)
        lay.setSpacing(16)

        logo_lbl = QLabel()
        logo_path = os.path.join(os.path.dirname(__file__), "logo.png")
        pix = QPixmap(logo_path)
        if not pix.isNull():
            logo_lbl.setPixmap(pix.scaledToHeight(38, Qt.SmoothTransformation))
        logo_lbl.setAlignment(Qt.AlignVCenter)

        title_lbl = QLabel("Admin Dashboard")
        title_lbl.setFont(QFont(FONT_UI, 16, QFont.Bold))
        title_lbl.setStyleSheet(f"color: {C_DARK};")

        lay.addWidget(logo_lbl)
        lay.addWidget(title_lbl)
        lay.addStretch()

        self.refresh_indicator = QLabel("● Live")
        self.refresh_indicator.setStyleSheet(
            f"color: {C_GREEN}; font-size: 12px; font-weight: bold; "
            f"padding: 4px 10px; background: #ECFDF5; "
            f"border-radius: 10px; border: 1px solid #A7F3D0;"
        )

        logout_btn = QPushButton("Logout")
        logout_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {C_RED}; color: white; border: none;
                padding: 8px 18px; border-radius: 6px; font-weight: bold; font-size: 13px;
            }}
            QPushButton:hover {{ background-color: {C_RED2}; }}
        """)
        logout_btn.clicked.connect(self.handle_logout)

        stock_btn = QPushButton("Stock")
        stock_btn.setFixedHeight(36)
        stock_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {C_WHITE}; color: {C_DARK};
                border: 1.5px solid {C_BORDER}; border-radius: 6px;
                font-weight: bold; font-size: 13px;
                font-family: 'Segoe UI';
                padding: 0 16px;
            }}
            QPushButton:hover {{
                background-color: {C_BG}; border-color: {C_MID};
            }}
        """)
        stock_btn.clicked.connect(self._open_stock_overview_popup)

        report_btn = QPushButton("Report")
        report_btn.setFixedHeight(36)
        report_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {C_WHITE}; color: {C_DARK};
                border: 1.5px solid {C_BORDER}; border-radius: 6px;
                font-weight: bold; font-size: 13px;
                font-family: 'Segoe UI';
                padding: 0 16px;
            }}
            QPushButton:hover {{
                background-color: {C_BG}; border-color: {C_MID};
            }}
        """)
        report_btn.clicked.connect(self._open_report_dialog)

        lay.addWidget(report_btn)
        lay.addWidget(stock_btn)
        lay.addWidget(self.refresh_indicator)
        lay.addWidget(logout_btn)
        return bar

    def _open_report_dialog(self):
        self._refresh_timer.stop()
        dlg = SalesReportDialog(self)
        dlg.exec_()
        self._refresh_timer.start(5000)

    def _open_stock_overview_popup(self):
        """Open the Stock Overview as a resizable popup dialog."""
        self._refresh_timer.stop()
        dlg = StockOverviewDialog(self)
        dlg.exec_()
        self._refresh_timer.start(5000)

    # ----------------------------------------------------------
    #  SIDEBAR
    # ----------------------------------------------------------
    def _create_sidebar(self):
        sidebar = QFrame()
        sidebar.setStyleSheet(f"""
            QFrame {{ background-color: {C_DARK}; border-right: 1px solid {C_DARK2}; }}
        """)
        sidebar.setFixedWidth(220)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 24, 0, 24)
        layout.setSpacing(2)

        self._sidebar_btns = {}
        nav_items = [
            ("Dashboard",     0),
            ("Transactions",  1),
            ("Receipts",      2),
            ("Services",      3),
            ("Tickets",       4),
            ("Trash",         5),
            ("Activity Log",  6),
        ]
        for label, idx in nav_items:
            btn = QPushButton(label)
            btn.setStyleSheet(self._sidebar_btn_style(active=False))
            btn.clicked.connect(lambda _, i=idx: self._switch_tab(i))
            self._sidebar_btns[idx] = btn
            layout.addWidget(btn)

        layout.addStretch()
        self._set_active_sidebar_btn(0)
        return sidebar

    def _sidebar_btn_style(self, active: bool) -> str:
        if active:
            return f"""
                QPushButton {{
                    background-color: rgba(255,255,255,0.08);
                    color: {C_WHITE}; border: none;
                    border-left: 3px solid {C_WHITE};
                    padding: 14px 24px 14px 21px;
                    text-align: left; font-weight: bold; font-size: 14px;
                }}
            """
        return f"""
            QPushButton {{
                background-color: transparent;
                color: {C_LIGHT}; border: none;
                border-left: 3px solid transparent;
                padding: 14px 24px 14px 21px;
                text-align: left; font-weight: bold; font-size: 14px;
            }}
            QPushButton:hover {{
                background-color: rgba(255,255,255,0.05);
                color: #E5E7EB;
                border-left: 3px solid rgba(255,255,255,0.25);
            }}
        """

    def _set_active_sidebar_btn(self, active_idx: int):
        for idx, btn in self._sidebar_btns.items():
            btn.setStyleSheet(self._sidebar_btn_style(active=idx == active_idx))

    def _switch_tab(self, idx: int):
        self.tabs.setCurrentIndex(idx)
        self._set_active_sidebar_btn(idx)

    # ----------------------------------------------------------
    #  TABS  (invisible tab bar — navigated via sidebar)
    # ----------------------------------------------------------
    def _create_tabs(self):
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane { border: none; }
            QTabBar { height: 0px; }
            QTabBar::tab { height: 0px; }
        """)
        self.tabs.addTab(self._create_dashboard_tab(), "")
        self.tabs.addTab(self._create_transactions_tab(), "")
        self.tabs.addTab(self._create_receipts_tab(), "")
        self.tabs.addTab(self._create_services_tab(), "")
        self.tabs.addTab(self._create_tickets_tab(), "")
        self.tabs.addTab(self._create_trash_tab(), "")
        self.tabs.addTab(self._create_activity_log_tab(), "")
        return self.tabs

    # ==========================================================
    #  TAB 0 — DASHBOARD
    # ==========================================================
    def _create_dashboard_tab(self):
        from PyQt5.QtWidgets import QScrollArea
        # Outer widget returned to the tab — just holds the scroll area
        outer = QWidget()
        outer_lay = QVBoxLayout(outer)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollBar:vertical {
                width: 7px; background: #F3F4F6; border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: #D1D5DB; border-radius: 4px; min-height: 30px;
            }
            QScrollBar::handle:vertical:hover { background: #9CA3AF; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
        """)
        outer_lay.addWidget(scroll)

        # Inner scrollable content
        widget = QWidget()
        widget.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(24)
        scroll.setWidget(widget)

        # Period toggle
        toggle_row = QHBoxLayout()
        toggle_row.setSpacing(8)
        self._period_btns = {}
        for period in ["Today", "This Week", "This Month", "This Year"]:
            btn = QPushButton(period)
            btn.setCheckable(True)
            btn.setChecked(period == "Today")
            btn.setStyleSheet(_PERIOD_BTN_STYLE)
            btn.clicked.connect(lambda _, p=period: self._switch_period(p))
            self._period_btns[period] = btn
            toggle_row.addWidget(btn)
        toggle_row.addStretch()
        layout.addLayout(toggle_row)

        # Stat cards — 4 across
        cards_row = QHBoxLayout()
        cards_row.setSpacing(16)
        self.today_trans_card,  self.today_trans_label  = self._make_stat_card("Today's Transactions", "0",    C_BLUE)
        self.today_revenue_card,self.today_revenue_label= self._make_stat_card("Today's Revenue",      "₱0.00","#7C3AED")
        self.trans_card,        self.trans_label         = self._make_stat_card("Total Transactions",   "0",    C_DARK)
        self.revenue_card,      self.revenue_label       = self._make_stat_card("Total Revenue",        "₱0.00",C_GREEN)
        for card in (self.today_trans_card, self.today_revenue_card, self.trans_card, self.revenue_card):
            cards_row.addWidget(card)
        layout.addLayout(cards_row)

        # Low stock warning banner
        self._low_stock_banner = QFrame()
        self._low_stock_banner.setStyleSheet(f"""
            QFrame {{
                background-color: #FFFBEB;
                border: 1px solid #FDE68A;
                border-left: 4px solid {C_AMBER};
                border-radius: 8px;
            }}
        """)
        self._low_stock_banner.hide()
        banner_lay = QVBoxLayout(self._low_stock_banner)
        banner_lay.setContentsMargins(16, 10, 16, 10)
        banner_lay.setSpacing(6)

        banner_title_row = QHBoxLayout()
        banner_title_row.setSpacing(8)
        warn_icon = QLabel("⚠️  Low Stock Warning")
        warn_icon.setFont(QFont(FONT_UI, 11, QFont.Bold))
        warn_icon.setStyleSheet(f"color: {C_AMBER}; background: transparent;")
        self._low_stock_dismiss = QPushButton("Dismiss")
        self._low_stock_dismiss.setFixedHeight(26)
        self._low_stock_dismiss.setFixedWidth(72)
        self._low_stock_dismiss.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C_AMBER};
                border: 1px solid {C_AMBER}; border-radius: 5px;
                font-size: 11px; font-weight: bold;
            }}
            QPushButton:hover {{ background: #FEF3C7; }}
        """)
        self._low_stock_dismiss.clicked.connect(self._low_stock_banner.hide)
        banner_title_row.addWidget(warn_icon)
        banner_title_row.addStretch()
        banner_title_row.addWidget(self._low_stock_dismiss)
        banner_lay.addLayout(banner_title_row)

        self._low_stock_items_lbl = QLabel("")
        self._low_stock_items_lbl.setStyleSheet(
            f"color: #92400E; font-size: 12px; background: transparent;"
        )
        self._low_stock_items_lbl.setWordWrap(True)
        banner_lay.addWidget(self._low_stock_items_lbl)
        layout.addWidget(self._low_stock_banner)

        # Charts row
        # Top chart: Most Offered Services (full width)
        top_card = self._make_card_frame("Most Offered Services")
        self.chart_container = QWidget()
        self.chart_container.setStyleSheet("background: transparent; border: none;")
        self.chart_container.setMinimumHeight(160)
        self.chart_layout = QVBoxLayout(self.chart_container)
        self.chart_layout.setContentsMargins(0, 0, 0, 0)
        top_card.layout().addWidget(self.chart_container, 1)
        layout.addWidget(top_card)

        # Bottom chart: Revenue Over Time (full width)
        bottom_card = self._make_card_frame("Revenue Over Time", extra_header=self._make_rev_period_row())
        self.rev_chart_container = QWidget()
        self.rev_chart_container.setStyleSheet("background: transparent; border: none;")
        self.rev_chart_container.setMinimumHeight(180)
        self.rev_chart_layout = QVBoxLayout(self.rev_chart_container)
        self.rev_chart_layout.setContentsMargins(0, 0, 0, 0)
        bottom_card.layout().addWidget(self.rev_chart_container, 1)
        layout.addWidget(bottom_card)

        # Recent transactions
        recent_lbl = QLabel("Recent Transactions")
        recent_lbl.setFont(QFont(FONT_UI, 12, QFont.Bold))
        layout.addWidget(recent_lbl)
        layout.addWidget(self._build_dashboard_txn_table())

        layout.addStretch()
        return outer

    def _build_stock_overview(self):
        """Build the collapsible stock overview widget for the dashboard."""
        container = QFrame()
        container.setStyleSheet(
            f"QFrame {{ background: {C_WHITE}; border: 1px solid {C_BORDER}; border-radius: 8px; }}"
        )
        self._stock_overview_layout = QVBoxLayout(container)
        self._stock_overview_layout.setContentsMargins(0, 0, 0, 0)
        self._stock_overview_layout.setSpacing(0)
        self._stock_expanded = {}   # {service_id: bool}
        self._stock_variant_widgets = {}  # {service_id: QWidget}
        self._refresh_stock_overview()
        return container

    def _refresh_stock_overview(self):
        """Fetch all services + variants and rebuild the stock overview rows."""
        # Clear existing rows
        while self._stock_overview_layout.count():
            item = self._stock_overview_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._stock_variant_widgets.clear()

        try:
            conn = get_db_connection()
            cur  = conn.cursor()
            cur.execute(
                "SELECT id, name FROM services WHERE is_archived=0 ORDER BY name"
            )
            services = cur.fetchall()

            for i, (sid, sname) in enumerate(services):
                cur.execute(
                    "SELECT name, COALESCE(stock,0) "
                    "FROM service_variants "
                    "WHERE service_id=%s AND is_archived=0 ORDER BY name",
                    (sid,)
                )
                variants = cur.fetchall()

                # Total stock for the service
                total_stock = sum(v[1] for v in variants)
                has_low = any(v[1] <= 10 for v in variants)
                has_out = any(v[1] == 0 for v in variants)

                # ── Service header row (clickable) ──
                row_bg = C_BG if i % 2 else C_WHITE
                svc_row = QFrame()
                svc_row.setStyleSheet(f"""
                    QFrame {{
                        background-color: {row_bg};
                        border: none;
                        border-bottom: 1px solid {C_BORDER};
                    }}
                    QFrame:hover {{ background-color: #F0F9FF; }}
                """)
                svc_row.setCursor(Qt.PointingHandCursor)
                svc_row.setFixedHeight(46)

                rl = QHBoxLayout(svc_row)
                rl.setContentsMargins(16, 0, 16, 0)
                rl.setSpacing(12)

                # Expand arrow
                expanded = self._stock_expanded.get(sid, False)
                self._arrow_labels = getattr(self, "_arrow_labels", {})
                arrow_lbl = QLabel("▶" if not expanded else "▼")
                arrow_lbl.setFixedWidth(16)
                arrow_lbl.setStyleSheet(
                    f"color: {C_MID}; font-size: 10px; background: transparent;"
                )
                self._arrow_labels[sid] = arrow_lbl

                name_lbl = QLabel(sname)
                name_lbl.setStyleSheet(
                    f"color: {C_DARK}; font-size: 13px; font-weight: bold; background: transparent;"
                )

                # Status badge
                if has_out:
                    badge_text, bc, bb = "Out of Stock", C_RED, "#FEF2F2"
                elif has_low:
                    badge_text, bc, bb = "Low Stock", C_AMBER, "#FFFBEB"
                else:
                    badge_text, bc, bb = "OK", C_GREEN, "#ECFDF5"

                badge = QLabel(badge_text)
                badge.setAlignment(Qt.AlignCenter)
                badge.setStyleSheet(
                    f"color: {bc}; background: {bb}; border: 1px solid {bc}; "
                    f"border-radius: 10px; padding: 2px 10px; "
                    f"font-size: 11px; font-weight: bold;"
                )
                badge.setFixedWidth(100)

                variants_count = QLabel(f"{len(variants)} variant{'s' if len(variants) != 1 else ''}")
                variants_count.setStyleSheet(
                    f"color: {C_MID}; font-size: 11px; background: transparent;"
                )
                variants_count.setFixedWidth(80)

                total_lbl = QLabel(f"Total: {total_stock:,}")
                total_lbl.setStyleSheet(
                    f"color: {C_DARK3}; font-size: 12px; font-weight: bold; background: transparent;"
                )
                total_lbl.setFixedWidth(90)

                rl.addWidget(arrow_lbl)
                rl.addWidget(name_lbl, 1)
                rl.addWidget(variants_count)
                rl.addWidget(total_lbl)
                rl.addWidget(badge)

                self._stock_overview_layout.addWidget(svc_row)

                # ── Variants panel (hidden by default) ──
                variants_panel = QWidget()
                variants_panel.setStyleSheet(
                    f"background: #FAFBFF; border-bottom: 1px solid {C_BORDER};"
                )
                vpl = QVBoxLayout(variants_panel)
                vpl.setContentsMargins(0, 0, 0, 0)
                vpl.setSpacing(0)

                # Column header
                hdr_w = QWidget()
                hdr_w.setStyleSheet(
                    f"background: #F1F5F9; border-bottom: 1px solid {C_BORDER};"
                )
                hdr_w.setFixedHeight(30)
                hdr_lay = QHBoxLayout(hdr_w)
                hdr_lay.setContentsMargins(52, 0, 16, 0)
                hdr_lay.setSpacing(0)
                for col_text, col_stretch in [("Variant", 3), ("Stock", 1), ("Status", 1)]:
                    cl = QLabel(col_text)
                    cl.setStyleSheet(
                        f"color: {C_MID}; font-size: 10px; font-weight: bold; "
                        f"letter-spacing: 0.5px; background: transparent;"
                    )
                    hdr_lay.addWidget(cl, col_stretch)
                vpl.addWidget(hdr_w)

                for j, (vname, vstock) in enumerate(variants):
                    v_bg = C_WHITE if j % 2 else C_BG
                    v_row = QWidget()
                    v_row.setStyleSheet(
                        f"background: {v_bg}; border-bottom: 1px solid #F3F4F6;"
                    )
                    v_row.setFixedHeight(38)
                    vrl = QHBoxLayout(v_row)
                    vrl.setContentsMargins(52, 0, 16, 0)
                    vrl.setSpacing(0)

                    vname_lbl = QLabel(vname)
                    vname_lbl.setStyleSheet(
                        f"color: {C_DARK}; font-size: 12px; background: transparent;"
                    )

                    # Stock number — coloured
                    if vstock == 0:
                        sc, sb = C_RED, "#FEF2F2"
                        st = "0"
                    elif vstock <= 10:
                        sc, sb = C_AMBER, "#FFFBEB"
                        st = str(vstock)
                    else:
                        sc, sb = C_GREEN, "#ECFDF5"
                        st = f"{vstock:,}"

                    vstk_lbl = QLabel(st)
                    vstk_lbl.setStyleSheet(
                        f"color: {sc}; font-size: 12px; font-weight: bold; background: transparent;"
                    )

                    # Status text
                    if vstock == 0:
                        status_txt, status_col = "Out of Stock", C_RED
                    elif vstock <= 10:
                        status_txt, status_col = "Low", C_AMBER
                    else:
                        status_txt, status_col = "In Stock", C_GREEN

                    vstat_lbl = QLabel(status_txt)
                    vstat_lbl.setStyleSheet(
                        f"color: {status_col}; font-size: 12px; background: transparent;"
                    )

                    vrl.addWidget(vname_lbl, 3)
                    vrl.addWidget(vstk_lbl, 1)
                    vrl.addWidget(vstat_lbl, 1)
                    vpl.addWidget(v_row)

                variants_panel.setVisible(expanded)
                self._stock_overview_layout.addWidget(variants_panel)
                self._stock_variant_widgets[sid] = variants_panel

                # Connect click to toggle
                svc_row.mousePressEvent = (
                    lambda e, s=sid: self._toggle_stock_row(s)
                )

            conn.close()

        except Exception as e:
            err = QLabel(f"Could not load stock data: {e}")
            err.setStyleSheet(f"color: {C_RED}; padding: 12px;")
            self._stock_overview_layout.addWidget(err)

    def _toggle_stock_row(self, service_id: int):
        """Expand or collapse a service's variant rows."""
        current = self._stock_expanded.get(service_id, False)
        self._stock_expanded[service_id] = not current
        panel = self._stock_variant_widgets.get(service_id)
        if panel:
            panel.setVisible(not current)
        arrow = self._arrow_labels.get(service_id)
        if arrow:
            arrow.setText("▼" if not current else "▶")


    def _make_card_frame(self, title, extra_header=None):
        """White bordered card with a bold title label. Returns the QFrame."""
        card = QFrame()
        card.setStyleSheet(
            f"QFrame {{ background: {C_WHITE}; border: 1px solid {C_BORDER}; border-radius: 8px; }}"
        )
        vl = QVBoxLayout(card)
        vl.setContentsMargins(16, 14, 16, 10)
        vl.setSpacing(6)
        if extra_header:
            hrow = QHBoxLayout()
            lbl = QLabel(title)
            lbl.setFont(QFont(FONT_UI, 11, QFont.Bold))
            lbl.setStyleSheet(f"color: {C_DARK}; background: transparent; border: none;")
            hrow.addWidget(lbl)
            hrow.addStretch()
            hrow.addLayout(extra_header)
            vl.addLayout(hrow)
        else:
            lbl = QLabel(title)
            lbl.setFont(QFont(FONT_UI, 11, QFont.Bold))
            lbl.setStyleSheet(f"color: {C_DARK}; background: transparent; border: none;")
            vl.addWidget(lbl)
        return card

    def _make_rev_period_row(self):
        self._rev_period_btns = {}
        row = QHBoxLayout()
        row.setSpacing(4)
        btn_style = f"""
            QPushButton {{
                background-color: #F3F4F6; color: #6B7280;
                border: 1px solid #E5E7EB;
                padding: 4px 10px; border-radius: 6px;
                font-weight: bold; font-size: 12px;
                font-family: 'Segoe UI';
            }}
            QPushButton:checked {{ background-color: #111827; color: #FFFFFF; border-color: #111827; }}
            QPushButton:hover:!checked {{ background-color: #E5E7EB; }}
        """
        for rp in ["7D", "30D", "1Y"]:
            rb = QPushButton(rp)
            rb.setCheckable(True)
            rb.setChecked(rp == "7D")
            rb.setFixedHeight(28)
            rb.setFixedWidth(48)
            rb.setFont(QFont("Segoe UI", 11, QFont.Bold))
            rb.setStyleSheet(btn_style)
            rb.clicked.connect(lambda _, p=rp: self._switch_rev_period(p))
            self._rev_period_btns[rp] = rb
            row.addWidget(rb)
        return row

    def _build_dashboard_txn_table(self):
        t = QTableWidget()
        t.setColumnCount(8)
        t.setHorizontalHeaderLabels(
            ["ID", "Customer", "Contact", "Service", "Amount", "Date", "Status", "Payment"]
        )
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        t.setAlternatingRowColors(True)
        t.setStyleSheet(ACTIVE_TABLE_STYLE)
        t.setRowCount(0)
        t.verticalHeader().setVisible(False)
        t.setSortingEnabled(False)
        t.setSelectionMode(QTableWidget.NoSelection)
        t.setFocusPolicy(Qt.NoFocus)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.setMinimumHeight(220)
        self._dashboard_txn_table = t
        return t

    def _make_stat_card(self, title, value, color):
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background-color: {C_WHITE};
                border: 1px solid {C_BORDER};
                border-top: 3px solid {color};
                border-radius: 8px;
            }}
        """)
        vl = QVBoxLayout(card)
        vl.setContentsMargins(18, 14, 18, 14)
        vl.setSpacing(4)
        title_l = QLabel(title)
        title_l.setFont(QFont(FONT_UI, 10, QFont.Bold))
        title_l.setStyleSheet(f"color: {C_MID}; border: none;")
        val_l = QLabel(str(value))
        val_l.setFont(QFont(FONT_UI, 20, QFont.Bold))
        val_l.setStyleSheet(f"color: {color}; border: none;")
        vl.addWidget(title_l)
        vl.addWidget(val_l)
        return card, val_l

    def load_live_stats(self):
        try:
            conn = get_db_connection()
            cur  = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM transactions WHERE is_archived=0")
            total_trans = cur.fetchone()[0]
            cur.execute("SELECT COALESCE(SUM(total_amount),0) FROM transactions WHERE is_archived=0")
            total_rev = float(cur.fetchone()[0])
            self.trans_label.setText(str(total_trans))
            self.revenue_label.setText(f"₱{total_rev:,.2f}")

            self._current_period = getattr(self, "_current_period", "Today")
            self._load_period_stats(cur, self._current_period)

            cur.execute("""
                SELECT s.name, SUM(ti.quantity) AS q
                FROM transactions_items ti
                JOIN services s ON ti.service_id = s.id
                JOIN transactions t ON ti.transaction_id = t.id
                WHERE t.is_archived = 0
                GROUP BY s.id, s.name ORDER BY q DESC LIMIT 5
            """)
            top_services = cur.fetchall()

            cur.execute("""
                SELECT t.id, t.customer_name,
                    COALESCE(t.contact_number,'—'),
                    COALESCE((SELECT GROUP_CONCAT(s.name ORDER BY s.name SEPARATOR ', ')
                              FROM transactions_items ti
                              JOIN services s ON ti.service_id=s.id
                              WHERE ti.transaction_id=t.id),'N/A'),
                    t.total_amount, t.transaction_date, t.status, t.payment_method
                FROM transactions t WHERE t.is_archived=0
                ORDER BY t.transaction_date DESC LIMIT 5
            """)
            recent = cur.fetchall()

            self._render_top_services_chart(top_services)
            self._current_rev_period = getattr(self, "_current_rev_period", "7D")
            self._render_revenue_chart(cur, self._current_rev_period)

            # Low stock check
            cur.execute("""
                SELECT s.name, sv.name, sv.stock
                FROM service_variants sv
                JOIN services s ON sv.service_id = s.id
                WHERE sv.is_archived = 0 AND s.is_archived = 0
                  AND sv.stock <= 10
                ORDER BY sv.stock ASC
            """)
            low_stock = cur.fetchall()
            self._update_low_stock_banner(low_stock)
            conn.close()

        except Exception as e:
            print(f"Stats error: {e}")

        # Populate recent transactions table (outside try so partial data still shows)
        try:
            tbl = self._dashboard_txn_table
            tbl.setRowCount(len(recent))
            for ri, row in enumerate(recent):
                tbl.setRowHeight(ri, 44)
                for ci, val in enumerate(row):
                    text = f"₱{val:,.2f}" if ci == 4 else str(val) if val is not None else "—"
                    _set_table_item(tbl, ri, ci, text)
        except Exception as e:
            print(f"Dashboard table error: {e}")

    def _update_low_stock_banner(self, low_stock: list):
        """Show or hide the low-stock warning banner on the dashboard."""
        if not low_stock:
            self._low_stock_banner.hide()
            return

        lines = []
        for svc_name, var_name, stock in low_stock:
            if stock == 0:
                tag = "OUT OF STOCK"
                color = C_RED
            else:
                tag = f"{stock} left"
                color = C_AMBER
            lines.append(f"• {svc_name} — {var_name}:  {tag}")

        # Split into two columns if many items
        mid = (len(lines) + 1) // 2
        col1 = lines[:mid]
        col2 = lines[mid:]
        if col2:
            # Pad col1 so both columns are same length
            combined = ""
            for i in range(max(len(col1), len(col2))):
                left  = col1[i] if i < len(col1) else ""
                right = col2[i] if i < len(col2) else ""
                combined += f"{left:<45}  {right}\n"
            self._low_stock_items_lbl.setText(combined.strip())
        else:
            self._low_stock_items_lbl.setText("\n".join(lines))

        out_count  = sum(1 for _, _, s in low_stock if s == 0)
        low_count  = sum(1 for _, _, s in low_stock if 0 < s <= 10)
        parts = []
        if out_count:  parts.append(f"{out_count} variant(s) OUT OF STOCK")
        if low_count:  parts.append(f"{low_count} variant(s) running low (≤ 10)")
        # Update the title label to show counts
        title_row = self._low_stock_banner.layout().itemAt(0)
        if title_row and title_row.layout():
            title_item = title_row.layout().itemAt(0)
            if title_item and title_item.widget():
                title_item.widget().setText(f"⚠️  Low Stock Warning — {', '.join(parts)}")

        self._low_stock_banner.show()

    def _switch_period(self, period):
        self._current_period = period
        for p, btn in self._period_btns.items():
            btn.setChecked(p == period)
        try:
            conn = get_db_connection()
            cur  = conn.cursor()
            self._load_period_stats(cur, period)
            cur.close(); conn.close()
        except Exception as e:
            print(f"Period error: {e}")

    def _load_period_stats(self, cur, period):
        labels = {
            "Today":      "Today's",
            "This Week":  "This Week's",
            "This Month": "This Month's",
            "This Year":  "This Year's",
        }
        conditions = {
            "Today":      "DATE(transaction_date) = CURDATE()",
            "This Week":  "YEARWEEK(transaction_date) = YEARWEEK(NOW())",
            "This Month": "MONTH(transaction_date)=MONTH(NOW()) AND YEAR(transaction_date)=YEAR(NOW())",
            "This Year":  "YEAR(transaction_date) = YEAR(NOW())",
        }
        cond  = conditions.get(period, conditions["Today"])
        label = labels.get(period, "Today's")
        cur.execute(f"SELECT COUNT(*) FROM transactions WHERE is_archived=0 AND {cond}")
        n = cur.fetchone()[0]
        cur.execute(f"SELECT COALESCE(SUM(total_amount),0) FROM transactions WHERE is_archived=0 AND {cond}")
        rev = float(cur.fetchone()[0])
        self.today_trans_label.setText(str(n))
        self.today_revenue_label.setText(f"₱{rev:,.2f}")
        self.today_trans_card.layout().itemAt(0).widget().setText(f"{label} Transactions")
        self.today_revenue_card.layout().itemAt(0).widget().setText(f"{label} Revenue")

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _render_top_services_chart(self, top_services):
        from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
        from matplotlib.figure import Figure
        self._clear_layout(self.chart_layout)
        if not top_services:
            self.chart_layout.addWidget(_placeholder_label("No data yet."))
            return
        names  = [r[0] for r in top_services]
        counts = [int(r[1]) for r in top_services]
        bar_colors = [C_DARK, C_DARK3, "#4B5563", C_MID, C_LIGHT]

        fig = Figure(figsize=(4, 1.8), facecolor=C_WHITE)
        fig.subplots_adjust(left=0.28, right=0.88, top=0.96, bottom=0.08)
        ax = fig.add_subplot(111)
        ax.set_facecolor(C_WHITE)
        bars = ax.barh(names[::-1], counts[::-1],
                       color=bar_colors[:len(names)][::-1], height=0.5, zorder=2)
        for bar, count in zip(bars, counts[::-1]):
            ax.text(bar.get_width() + max(counts) * 0.02,
                    bar.get_y() + bar.get_height() / 2,
                    str(count), va="center", ha="left",
                    fontsize=9, color=C_DARK3, fontweight="bold")
        ax.set_xlim(0, max(counts) * 1.22)
        ax.tick_params(axis="y", labelsize=9, colors=C_DARK3, length=0)
        ax.tick_params(axis="x", labelsize=8, colors=C_LIGHT, length=0)
        from matplotlib.ticker import FuncFormatter
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: str(int(x))))
        ax.grid(axis="x", color="#F3F4F6", linewidth=0.8, zorder=1)
        for spine in ax.spines.values():
            spine.set_visible(False)
        canvas = FigureCanvas(fig)
        canvas.setStyleSheet(f"background: {C_WHITE};")
        self.chart_layout.addWidget(canvas)

    def _render_revenue_chart(self, cur, period):
        from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
        from matplotlib.figure import Figure
        from matplotlib.ticker import FuncFormatter
        self._clear_layout(self.rev_chart_layout)
        try:
            if period == "7D":
                cur.execute("""SELECT DATE(transaction_date),SUM(total_amount)
                    FROM transactions WHERE is_archived=0
                    AND transaction_date>=CURDATE()-INTERVAL 6 DAY
                    GROUP BY DATE(transaction_date) ORDER BY 1""")
                # Short label: day only e.g. "13", "14" — no rotation needed
                fmt = "%d"
            elif period == "30D":
                cur.execute("""SELECT DATE(transaction_date),SUM(total_amount)
                    FROM transactions WHERE is_archived=0
                    AND transaction_date>=CURDATE()-INTERVAL 29 DAY
                    GROUP BY DATE(transaction_date) ORDER BY 1""")
                # Short label: "Mar 13" style but abbreviated month+day
                fmt = "%b %d"
            else:  # 1Y
                cur.execute("""SELECT DATE_FORMAT(transaction_date,'%Y-%m'),SUM(total_amount)
                    FROM transactions WHERE is_archived=0
                    AND transaction_date>=DATE_SUB(NOW(),INTERVAL 11 MONTH)
                    GROUP BY DATE_FORMAT(transaction_date,'%Y-%m') ORDER BY 1""")
                fmt = "%b"
            rows = cur.fetchall()
        except Exception as e:
            self.rev_chart_layout.addWidget(_placeholder_label(f"Chart error: {e}"))
            return
        if not rows:
            self.rev_chart_layout.addWidget(_placeholder_label("No revenue data for this period."))
            return
        labels = [str(r[0]) for r in rows]
        values = [float(r[1]) for r in rows]

        fig = Figure(figsize=(8, 2.2), facecolor=C_WHITE)
        # No rotation — flat labels — so bottom margin can be tight
        fig.subplots_adjust(left=0.08, right=0.99, top=0.93, bottom=0.16)
        ax = fig.add_subplot(111)
        ax.set_facecolor(C_WHITE)
        x = list(range(len(labels)))
        ax.plot(x, values, color=C_DARK, linewidth=1.8, solid_capstyle="round", zorder=3)
        ax.fill_between(x, values, alpha=0.06, color=C_DARK, zorder=2)
        ax.scatter(x, values, color=C_DARK, s=28, zorder=4)

        # Show at most 8 ticks so they never crowd each other
        n = len(labels)
        step = max(1, n // 8)
        tick_idx = list(range(0, n, step))
        # Always include the last point
        if (n - 1) not in tick_idx:
            tick_idx.append(n - 1)
        ax.set_xticks(tick_idx)
        tick_labels = []
        for i in tick_idx:
            try:
                d = _dt.strptime(labels[i], "%Y-%m" if period == "1Y" else "%Y-%m-%d")
                tick_labels.append(d.strftime(fmt))
            except Exception:
                tick_labels.append(labels[i])
        ax.set_xticklabels(tick_labels, fontsize=8, color=C_MID,
                           rotation=0, ha="center")
        ax.tick_params(axis="y", labelsize=8, colors=C_LIGHT, length=0)
        ax.tick_params(axis="x", length=0, pad=6)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"₱{v:,.0f}"))
        ax.grid(axis="y", color="#F3F4F6", linewidth=0.8, zorder=1)
        for spine in ax.spines.values():
            spine.set_visible(False)
        canvas = FigureCanvas(fig)
        canvas.setStyleSheet(f"background: {C_WHITE};")
        self.rev_chart_layout.addWidget(canvas)

    def _switch_rev_period(self, period):
        self._current_rev_period = period
        for p, btn in self._rev_period_btns.items():
            btn.setChecked(p == period)
        try:
            conn = get_db_connection(); cur = conn.cursor()
            self._render_revenue_chart(cur, period)
            cur.close(); conn.close()
        except Exception as e:
            print(f"Rev period error: {e}")

    # ==========================================================
    #  SHARED PANEL BUILDER  — reduces duplication across tabs
    # ==========================================================
    def _make_tabbed_section(self, subtab_attr, button_defs):
        """
        Creates the outer widget with subnav + QTabWidget.
        button_defs: list of (label, panel_factory_fn)
        Returns (outer_widget, subtabs_widget, list_of_nav_btns).
        """
        widget = QWidget()
        outer  = QVBoxLayout(widget)
        outer.setContentsMargins(20, 20, 20, 20)
        outer.setSpacing(0)

        nav_btns = []
        subnav = QFrame()
        subnav.setStyleSheet(f"""
            QFrame {{
                background-color: {C_WHITE};
                border: 1px solid {C_BORDER};
                border-bottom: none;
                border-radius: 8px 8px 0 0;
            }}
        """)
        snl = QHBoxLayout(subnav)
        snl.setContentsMargins(10, 8, 10, 0)
        snl.setSpacing(4)

        subtabs = QTabWidget()
        subtabs.setStyleSheet(_SUBTAB_STYLE)

        for i, (label, factory_fn) in enumerate(button_defs):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setChecked(i == 0)
            btn.setStyleSheet(_SUBNAV_BTN_STYLE)
            idx = i  # capture
            btn.clicked.connect(
                lambda _, i=idx, btns=nav_btns: self._switch_subtab(subtabs, btns, i)
            )
            nav_btns.append(btn)
            snl.addWidget(btn)
            subtabs.addTab(factory_fn(), "")

        snl.addStretch()
        outer.addWidget(subnav)
        outer.addWidget(subtabs, 1)
        setattr(self, subtab_attr, subtabs)
        return widget

    @staticmethod
    def _switch_subtab(subtabs, btns, index):
        subtabs.setCurrentIndex(index)
        for i, btn in enumerate(btns):
            btn.setChecked(i == index)

    def _make_panel(self, filter_widget, bulk_toolbar, table,
                    extra_top_widget=None):
        """Standard panel: [filter_row] + [bulk] + [table]."""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)
        if extra_top_widget:
            layout.addWidget(extra_top_widget)
        layout.addWidget(filter_widget)
        layout.addWidget(bulk_toolbar)
        layout.addWidget(table)
        return panel

    def _make_filter_export_row(self, filter_bar, export_cb):
        wrapper = QWidget()
        lay = QHBoxLayout(wrapper)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(filter_bar, 1)
        lay.addWidget(_make_export_btn(export_cb))
        return wrapper

    # ----------------------------------------------------------
    #  DATE FILTER HELPERS (shared by txn, receipt, ticket)
    # ----------------------------------------------------------
    @staticmethod
    def _date_in_range(date_val, date_from, date_to):
        row_date = _parse_row_date(date_val)
        if row_date is None:
            return True
        return date_from <= row_date <= date_to

    @staticmethod
    def _txn_filter(row, text, date_from, date_to):
        if text and text not in str(row[0]).lower() and text not in str(row[1]).lower():
            return False
        return AdminDashboard._date_in_range(row[4], date_from, date_to)

    @staticmethod
    def _receipt_filter(row, text, date_from, date_to):
        if text and text not in str(row[0]).lower() and text not in str(row[1]).lower():
            return False
        return AdminDashboard._date_in_range(row[2], date_from, date_to)

    @staticmethod
    def _ticket_filter(row, text, date_from, date_to):
        if text and (text not in str(row[0]).lower()
                     and text not in str(row[1]).lower()
                     and text not in str(row[2]).lower()):
            return False
        return AdminDashboard._date_in_range(row[4], date_from, date_to)

    @staticmethod
    def _service_filter(row, text):
        if text:
            return text in str(row["id"]).lower() or text in row["name"].lower()
        return True

    # ----------------------------------------------------------
    #  STATUS BADGE HELPER
    # ----------------------------------------------------------
    @staticmethod
    def _status_color(status):
        return {
            "Open":        (C_RED,   "#FEF2F2"),
            "In Progress": (C_AMBER, "#FFFBEB"),
            "Closed":      (C_MID,   "#F3F4F6"),
            "Resolved":    (C_GREEN, "#ECFDF5"),
        }.get(status, (C_MID, "#F3F4F6"))

    def _make_status_cell(self, status):
        fg, bg = self._status_color(status)
        lbl = QLabel(status)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet(
            f"QLabel {{ background-color: {bg}; color: {fg}; "
            f"border: 1px solid {fg}; border-radius: 10px; "
            f"padding: 3px 8px; font-weight: bold; font-size: 11px; }}"
        )
        w = QWidget()
        wl = QHBoxLayout(w)
        wl.setContentsMargins(6, 4, 6, 4)
        wl.addWidget(lbl)
        return w

    # ----------------------------------------------------------
    #  CHECKBOX ROW HELPER
    # ----------------------------------------------------------
    def _add_checkbox_row(self, table, ri, key, toolbar, row_id):
        cw, cb = _checkbox_widget(
            callback=lambda _, k=key, t=toolbar, tbl=table:
                self._update_bulk_toolbar(k, t, tbl.rowCount())
        )
        self._checkboxes.setdefault(key, {})[row_id] = cb
        table.setCellWidget(ri, 0, cw)

    # ==========================================================
    #  TAB 1 — TRANSACTIONS
    # ==========================================================
    def _create_transactions_tab(self):
        return self._make_tabbed_section(
            "transactions_subtabs",
            [
                ("Active Transactions",   self._create_active_transactions_panel),
                ("Archived Transactions", self._create_archived_transactions_panel),
            ]
        )

    def _create_active_transactions_panel(self):
        self._filter_bar_txn_active = FilterBar("Search by transaction ID or customer…")
        self._bulk_txn_active = BulkToolbar(
            "Archive Selected", C_AMBER, C_AMBER2,
            lambda c: self._select_all_for("txn_active", c),
            self._bulk_archive_transactions,
        )
        cols = ["", "ID", "Customer", "Contact", "Service", "Amount", "Date", "Status", "Payment", "Actions"]
        self.transactions_table = SortableTable(
            cols, sortable_cols=range(1, 9),
            render_fn=self._render_active_transactions,
        )
        self.transactions_table._col_key_fns = {1: lambda r: int(r[0]), 5: lambda r: float(r[3])}
        self.transactions_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.transactions_table.setColumnWidth(0, 44)
        self.transactions_table.attach_filter(self._filter_bar_txn_active, self._txn_filter)

        top = self._make_filter_export_row(
            self._filter_bar_txn_active,
            lambda: self._export_transactions_csv(self.transactions_table, "active_transactions.csv")
        )
        return self._make_panel(top, self._bulk_txn_active, self.transactions_table)

    def _render_active_transactions(self, table, rows):
        self._checkboxes["txn_active"] = {}
        table.setRowCount(len(rows))
        for ri, row in enumerate(rows):
            table.setRowHeight(ri, 46)
            tid = row[0]
            self._add_checkbox_row(table, ri, "txn_active", self._bulk_txn_active, tid)
            for ci, val in enumerate(row):
                text = f"₱{val:,.2f}" if ci == 4 else str(val) if val is not None else "—"
                _set_table_item(table, ri, ci + 1, text)
            table.setCellWidget(ri, 9, _cell_widget(
                _make_btn("Archive", C_AMBER, C_AMBER2,
                          lambda _, t=tid: self._archive_transaction(t))
            ))

    def load_transactions(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("""
                SELECT t.id, t.customer_name,
                    COALESCE(t.contact_number,'—'),
                    COALESCE((SELECT GROUP_CONCAT(s.name ORDER BY s.name SEPARATOR ', ')
                              FROM transactions_items ti JOIN services s ON ti.service_id=s.id
                              WHERE ti.transaction_id=t.id),'N/A'),
                    t.total_amount, t.transaction_date, t.status, t.payment_method
                FROM transactions t WHERE t.is_archived=0 ORDER BY t.transaction_date DESC
            """)
            self.transactions_table.set_data(cur.fetchall())
            conn.close()
        except Exception as e:
            print(f"load_transactions: {e}")

    def _archive_transaction(self, txn_id):
        if QMessageBox.question(self, "Archive", f"Archive transaction #{txn_id}?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.execute("SELECT transaction_date FROM transactions WHERE id=%s", (txn_id,))
                row = cur.fetchone()
                orig_date = row[0] if row else None
                cur.execute("UPDATE transactions SET is_archived=1, transaction_date=%s WHERE id=%s",
                            (orig_date, txn_id))
                conn.commit(); cur.close(); conn.close()
                log_activity("Archive Transaction", f"Archived transaction #{txn_id}")
                self.load_transactions(); self.load_archived_transactions(); self.load_live_stats()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_archive_transactions(self):
        ids = self._get_checked_ids("txn_active")
        if not ids: return
        if QMessageBox.question(self, "Archive Selected",
                f"Archive {len(ids)} transaction(s)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(ids))
                cur.execute(f"SELECT id, transaction_date FROM transactions WHERE id IN ({fmt})", ids)
                date_map = {r[0]: r[1] for r in cur.fetchall()}
                for tid in ids:
                    cur.execute("UPDATE transactions SET is_archived=1, transaction_date=%s WHERE id=%s",
                                (date_map.get(tid), tid))
                conn.commit(); cur.close(); conn.close()
                log_activity("Archive Transaction", f"Bulk archived {len(ids)} transaction(s): IDs {ids}")
                self.load_transactions(); self.load_archived_transactions(); self.load_live_stats()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _create_archived_transactions_panel(self):
        self._filter_bar_txn_archived = FilterBar("Search archived transactions…")
        self._bulk_txn_archived = BulkToolbar(
            "Delete Selected", C_RED, C_RED2,
            lambda c: self._select_all_for("txn_archived", c),
            self._bulk_delete_transactions,
            action2_label="Restore Selected", action2_color=C_GREEN, action2_hover=C_GREEN2,
            on_action2=self._bulk_restore_transactions,
        )
        cols = ["", "ID", "Customer", "Contact", "Service", "Amount", "Date", "Status", "Payment", "Actions"]
        self.archived_transactions_table = SortableTable(
            cols, sortable_cols=range(1, 9),
            render_fn=self._render_archived_transactions,
            style=ARCHIVE_TABLE_STYLE,
        )
        self.archived_transactions_table._col_key_fns = {1: lambda r: int(r[0]), 5: lambda r: float(r[4])}
        self.archived_transactions_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.archived_transactions_table.setColumnWidth(0, 44)
        self.archived_transactions_table.attach_filter(self._filter_bar_txn_archived, self._txn_filter)

        top = self._make_filter_export_row(
            self._filter_bar_txn_archived,
            lambda: self._export_transactions_csv(self.archived_transactions_table, "archived_transactions.csv")
        )
        return self._make_panel(top, self._bulk_txn_archived, self.archived_transactions_table)

    def _render_archived_transactions(self, table, rows):
        self._checkboxes["txn_archived"] = {}
        table.setRowCount(len(rows))
        for ri, row in enumerate(rows):
            table.setRowHeight(ri, 46)
            tid = row[0]
            self._add_checkbox_row(table, ri, "txn_archived", self._bulk_txn_archived, tid)
            for ci, val in enumerate(row):
                text = f"₱{val:,.2f}" if ci == 4 else str(val) if val is not None else "—"
                _set_table_item(table, ri, ci + 1, text)
            table.setCellWidget(ri, 9, _cell_widget(
                _make_flat_btn("Restore", C_GREEN, "#F0FDF4", "#DCFCE7",
                               lambda _, t=tid: self._restore_transaction(t)),
                _make_btn("Delete", C_RED, C_RED2,
                          lambda _, t=tid: self._delete_transaction(t)),
            ))

    def load_archived_transactions(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("""
                SELECT t.id, t.customer_name,
                    COALESCE(t.contact_number,'—'),
                    COALESCE((SELECT GROUP_CONCAT(s.name ORDER BY s.name SEPARATOR ', ')
                              FROM transactions_items ti JOIN services s ON ti.service_id=s.id
                              WHERE ti.transaction_id=t.id),'N/A'),
                    t.total_amount, t.transaction_date, t.status, t.payment_method
                FROM transactions t WHERE t.is_archived=1 ORDER BY t.transaction_date DESC
            """)
            self.archived_transactions_table.set_data(cur.fetchall())
            conn.close()
        except Exception as e:
            print(f"load_archived_transactions: {e}")

    def _restore_transaction(self, txn_id):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT transaction_date FROM transactions WHERE id=%s", (txn_id,))
            row = cur.fetchone()
            orig_date = row[0] if row else None
            cur.execute("UPDATE transactions SET is_archived=0, transaction_date=%s WHERE id=%s",
                        (orig_date, txn_id))
            conn.commit(); cur.close(); conn.close()
            log_activity("Restore Transaction", f"Restored transaction #{txn_id}")
            self.load_transactions(); self.load_archived_transactions(); self.load_live_stats()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))

    def _delete_transaction(self, txn_id):
        if QMessageBox.question(self, "Move to Trash",
                f"Move transaction #{txn_id} to Trash?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT id,customer_name,total_amount,transaction_date,status,payment_method FROM transactions WHERE id=%s", (txn_id,))
            row = cur.fetchone()
            if row:
                data = json.dumps({"id": row[0], "customer_name": row[1], "total_amount": str(row[2]),
                                   "transaction_date": str(row[3]), "status": row[4], "payment_method": row[5]})
                cur.execute("INSERT INTO trash (record_type,record_id,record_data) VALUES (%s,%s,%s)",
                            ("transaction", txn_id, data))
            cur.execute("DELETE FROM transactions_items WHERE transaction_id=%s", (txn_id,))
            cur.execute("DELETE FROM transactions WHERE id=%s", (txn_id,))
            conn.commit(); cur.close(); conn.close()
            log_activity("Delete Transaction", f"Moved transaction #{txn_id} to Trash")
            self.load_archived_transactions(); self.load_live_stats(); self.load_trash_transactions()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_restore_transactions(self):
        ids = self._get_checked_ids("txn_archived")
        if not ids: return
        if QMessageBox.question(self, "Restore Selected", f"Restore {len(ids)} transaction(s)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(ids))
                cur.execute(f"SELECT id, transaction_date FROM transactions WHERE id IN ({fmt})", ids)
                date_map = {r[0]: r[1] for r in cur.fetchall()}
                for tid in ids:
                    cur.execute("UPDATE transactions SET is_archived=0, transaction_date=%s WHERE id=%s",
                                (date_map.get(tid), tid))
                conn.commit(); cur.close(); conn.close()
                self.load_transactions(); self.load_archived_transactions(); self.load_live_stats()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_delete_transactions(self):
        ids = self._get_checked_ids("txn_archived")
        if not ids: return
        if QMessageBox.question(self, "Move to Trash", f"Move {len(ids)} transaction(s) to Trash?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(ids))
                cur.execute(f"SELECT id,customer_name,total_amount,transaction_date,status,payment_method FROM transactions WHERE id IN ({fmt})", ids)
                rows = cur.fetchall()
                cur.executemany("INSERT INTO trash (record_type,record_id,record_data) VALUES (%s,%s,%s)",
                    [("transaction", r[0], json.dumps({"id":r[0],"customer_name":r[1],"total_amount":str(r[2]),
                       "transaction_date":str(r[3]),"status":r[4],"payment_method":r[5]})) for r in rows])
                cur.executemany("DELETE FROM transactions_items WHERE transaction_id=%s", [(i,) for i in ids])
                cur.executemany("DELETE FROM transactions WHERE id=%s", [(i,) for i in ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Delete Transaction", f"Bulk moved {len(ids)} transaction(s) to Trash: IDs {ids}")
                self.load_transactions(); self.load_archived_transactions(); self.load_live_stats(); self.load_trash_transactions()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    # ==========================================================
    #  TAB 2 — RECEIPTS
    # ==========================================================
    def _create_receipts_tab(self):
        return self._make_tabbed_section(
            "receipts_subtabs",
            [
                ("Active Receipts",   self._create_active_receipts_panel),
                ("Archived Receipts", self._create_archived_receipts_panel),
            ]
        )

    def _receipt_hint(self):
        lbl = QLabel("💡  Click any row to preview the receipt")
        lbl.setStyleSheet(
            f"color: {C_MID}; font-size: 11px; background: {C_BG}; "
            f"border: 1px solid {C_BORDER}; border-radius: 5px; padding: 5px 10px;"
        )
        return lbl

    def _create_active_receipts_panel(self):
        self._filter_bar_receipts_active = FilterBar("Search by receipt number…")
        self._bulk_receipts_active = BulkToolbar(
            "Archive Selected", C_AMBER, C_AMBER2,
            lambda c: self._select_all_for("receipts_active", c),
            self._bulk_archive_receipts,
        )
        cols = ["", "Receipt #", "Transaction ID", "Date", "Status", "Actions"]
        self.receipts_table = SortableTable(
            cols, sortable_cols=range(1, 5),
            render_fn=self._render_active_receipts,
        )
        self.receipts_table._col_key_fns = {2: lambda r: int(r[1])}
        self.receipts_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.receipts_table.setColumnWidth(0, 44)
        self.receipts_table.attach_filter(self._filter_bar_receipts_active, self._receipt_filter)
        self._active_receipt_rows = []
        self.receipts_table.cellClicked.connect(self._on_active_receipt_cell_clicked)

        top = self._make_filter_export_row(
            self._filter_bar_receipts_active,
            lambda: self._export_receipts_csv(self.receipts_table, "active_receipts.csv")
        )
        return self._make_panel(top, self._bulk_receipts_active, self.receipts_table,
                                extra_top_widget=self._receipt_hint())

    def _on_active_receipt_cell_clicked(self, row_idx, col_idx):
        if col_idx in (0, 5): return
        if row_idx < len(self._active_receipt_rows):
            self._view_receipt_from_row(self._active_receipt_rows[row_idx])

    def _render_active_receipts(self, table, rows):
        self._active_receipt_rows = list(rows)
        self._checkboxes["receipts_active"] = {}
        table.setRowCount(len(rows))
        for ri, row in enumerate(rows):
            table.setRowHeight(ri, 46)
            rid = row[4]
            self._add_checkbox_row(table, ri, "receipts_active", self._bulk_receipts_active, rid)
            for ci, val in enumerate(row[:4]):
                item = QTableWidgetItem(str(val))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                item.setToolTip("Click to view receipt")
                table.setItem(ri, ci + 1, item)
            table.setCellWidget(ri, 5, _cell_widget(
                _make_btn("Archive", C_AMBER, C_AMBER2,
                          lambda _, r=rid: self._archive_receipt(r))
            ))

    def load_receipts(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("""SELECT r.receipt_number, r.transaction_id, r.issue_at, t.status, r.id
                FROM receipts r JOIN transactions t ON r.transaction_id=t.id
                WHERE r.is_archived=0 ORDER BY r.issue_at DESC""")
            self.receipts_table.set_data(cur.fetchall())
            conn.close()
        except Exception as e:
            print(f"load_receipts: {e}")

    def _view_receipt_from_row(self, row):
        self._refresh_timer.stop()
        dlg = ReceiptViewDialog(str(row[0]), int(row[1]), str(row[2]), self)
        dlg.exec_()
        self._refresh_timer.start(5000)

    def _archive_receipt(self, receipt_id):
        if QMessageBox.question(self, "Archive Receipt",
                f"Archive receipt #{receipt_id}?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.execute("SELECT issue_at FROM receipts WHERE id=%s", (receipt_id,))
                row = cur.fetchone()
                orig_date = row[0] if row else None
                cur.execute("UPDATE receipts SET is_archived=1, issue_at=%s WHERE id=%s",
                            (orig_date, receipt_id))
                conn.commit(); cur.close(); conn.close()
                log_activity("Archive Receipt", f"Archived receipt #{receipt_id}")
                self.load_receipts(); self.load_receipts_archived()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_archive_receipts(self):
        ids = self._get_checked_ids("receipts_active")
        if not ids: return
        if QMessageBox.question(self, "Archive Selected", f"Archive {len(ids)} receipt(s)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(ids))
                cur.execute(f"SELECT id, issue_at FROM receipts WHERE id IN ({fmt})", ids)
                date_map = {r[0]: r[1] for r in cur.fetchall()}
                for rid in ids:
                    cur.execute("UPDATE receipts SET is_archived=1, issue_at=%s WHERE id=%s",
                                (date_map.get(rid), rid))
                conn.commit(); cur.close(); conn.close()
                log_activity("Archive Receipt", f"Bulk archived {len(ids)} receipt(s): IDs {ids}")
                self.load_receipts(); self.load_receipts_archived()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _create_archived_receipts_panel(self):
        self._filter_bar_receipts_archived = FilterBar("Search archived receipts…")
        self._bulk_receipts_archived = BulkToolbar(
            "Delete Selected", C_RED, C_RED2,
            lambda c: self._select_all_for("receipts_archived", c),
            self._bulk_delete_receipts,
            action2_label="Restore Selected", action2_color=C_GREEN, action2_hover=C_GREEN2,
            on_action2=self._bulk_restore_receipts,
        )
        cols = ["", "Receipt #", "Transaction ID", "Date", "Status", "Actions"]
        self.archived_receipts_table = SortableTable(
            cols, sortable_cols=range(1, 5),
            render_fn=self._render_archived_receipts,
            style=ARCHIVE_TABLE_STYLE,
        )
        self.archived_receipts_table._col_key_fns = {2: lambda r: int(r[1])}
        self.archived_receipts_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.archived_receipts_table.setColumnWidth(0, 44)
        self.archived_receipts_table.attach_filter(self._filter_bar_receipts_archived, self._receipt_filter)
        self._archived_receipt_rows = []
        self.archived_receipts_table.cellClicked.connect(self._on_archived_receipt_cell_clicked)

        top = self._make_filter_export_row(
            self._filter_bar_receipts_archived,
            lambda: self._export_receipts_csv(self.archived_receipts_table, "archived_receipts.csv")
        )
        return self._make_panel(top, self._bulk_receipts_archived, self.archived_receipts_table,
                                extra_top_widget=self._receipt_hint())

    def _on_archived_receipt_cell_clicked(self, row_idx, col_idx):
        if col_idx in (0, 5): return
        if row_idx < len(self._archived_receipt_rows):
            self._view_receipt_from_row(self._archived_receipt_rows[row_idx])

    def _render_archived_receipts(self, table, rows):
        self._archived_receipt_rows = list(rows)
        self._checkboxes["receipts_archived"] = {}
        table.setRowCount(len(rows))
        for ri, row in enumerate(rows):
            table.setRowHeight(ri, 46)
            rid = row[4]
            self._add_checkbox_row(table, ri, "receipts_archived", self._bulk_receipts_archived, rid)
            for ci, val in enumerate(row[:4]):
                item = QTableWidgetItem(str(val))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                item.setToolTip("Click to view receipt")
                table.setItem(ri, ci + 1, item)
            table.setCellWidget(ri, 5, _cell_widget(
                _make_flat_btn("Restore", C_GREEN, "#F0FDF4", "#DCFCE7",
                               lambda _, r=rid: self._restore_receipt(r)),
                _make_btn("Delete", C_RED, C_RED2,
                          lambda _, r=rid: self._delete_receipt(r)),
            ))

    def load_receipts_archived(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("""SELECT r.receipt_number, r.transaction_id, r.issue_at, t.status, r.id
                FROM receipts r JOIN transactions t ON r.transaction_id=t.id
                WHERE r.is_archived=1 ORDER BY r.issue_at DESC""")
            self.archived_receipts_table.set_data(cur.fetchall())
            conn.close()
        except Exception as e:
            print(f"load_receipts_archived: {e}")

    def _restore_receipt(self, receipt_id):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT issue_at FROM receipts WHERE id=%s", (receipt_id,))
            row = cur.fetchone()
            orig_date = row[0] if row else None
            cur.execute("UPDATE receipts SET is_archived=0, issue_at=%s WHERE id=%s",
                        (orig_date, receipt_id))
            conn.commit(); cur.close(); conn.close()
            log_activity("Restore Receipt", f"Restored receipt #{receipt_id}")
            self.load_receipts(); self.load_receipts_archived()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))

    def _delete_receipt(self, receipt_id):
        if QMessageBox.question(self, "Move to Trash",
                f"Move receipt #{receipt_id} to Trash?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT id,receipt_number,transaction_id,issue_at FROM receipts WHERE id=%s", (receipt_id,))
            row = cur.fetchone()
            if row:
                data = json.dumps({"id":row[0],"receipt_number":str(row[1]),
                                   "transaction_id":row[2],"issue_at":str(row[3])})
                cur.execute("INSERT INTO trash (record_type,record_id,record_data) VALUES (%s,%s,%s)",
                            ("receipt", receipt_id, data))
            cur.execute("DELETE FROM receipts WHERE id=%s", (receipt_id,))
            conn.commit(); cur.close(); conn.close()
            log_activity("Delete Receipt", f"Moved receipt #{receipt_id} to Trash")
            self.load_receipts_archived(); self.load_trash_receipts()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_restore_receipts(self):
        ids = self._get_checked_ids("receipts_archived")
        if not ids: return
        if QMessageBox.question(self, "Restore Selected", f"Restore {len(ids)} receipt(s)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(ids))
                cur.execute(f"SELECT id, issue_at FROM receipts WHERE id IN ({fmt})", ids)
                date_map = {r[0]: r[1] for r in cur.fetchall()}
                for rid in ids:
                    cur.execute("UPDATE receipts SET is_archived=0, issue_at=%s WHERE id=%s",
                                (date_map.get(rid), rid))
                conn.commit(); cur.close(); conn.close()
                log_activity("Restore Receipt", f"Bulk restored {len(ids)} receipt(s): IDs {ids}")
                self.load_receipts(); self.load_receipts_archived()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_delete_receipts(self):
        ids = self._get_checked_ids("receipts_archived")
        if not ids: return
        if QMessageBox.question(self, "Move to Trash", f"Move {len(ids)} receipt(s) to Trash?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(ids))
                cur.execute(f"SELECT id,receipt_number,transaction_id,issue_at FROM receipts WHERE id IN ({fmt})", ids)
                rows = cur.fetchall()
                cur.executemany("INSERT INTO trash (record_type,record_id,record_data) VALUES (%s,%s,%s)",
                    [("receipt", r[0], json.dumps({"id":r[0],"receipt_number":str(r[1]),
                       "transaction_id":r[2],"issue_at":str(r[3])})) for r in rows])
                cur.executemany("DELETE FROM receipts WHERE id=%s", [(i,) for i in ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Delete Receipt", f"Bulk moved {len(ids)} receipt(s) to Trash: IDs {ids}")
                self.load_receipts_archived(); self.load_trash_receipts()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    # ==========================================================
    #  TAB 3 — SERVICES
    # ==========================================================
    def _create_services_tab(self):
        return self._make_tabbed_section(
            "services_subtabs",
            [
                ("Active Services",   self._create_active_services_panel),
                ("Archived Services", self._create_archived_services_panel),
            ]
        )

    def _create_active_services_panel(self):
        self._filter_bar_services_active = SearchBar("Search active services…")
        self._bulk_services_active = BulkToolbar(
            "Archive Selected", C_AMBER, C_AMBER2,
            lambda c: self._select_all_for("services_active", c),
            self._bulk_archive_services,
        )
        cols = ["", "Service ID", "Service Name", "Unit Price (₱)", "Image", "Variants", "Actions"]
        self.services_table = SortableTable(
            cols, sortable_cols=[1, 2, 3],
            render_fn=self._render_active_services,
        )
        self.services_table._col_key_fns = {1: lambda r: int(r["id"]), 3: lambda r: float(r["price"])}
        self.services_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.services_table.setColumnWidth(0, 44)
        self.services_table.attach_filter(self._filter_bar_services_active, self._service_filter)

        add_stock_btn = QPushButton("Add Stock")
        add_stock_btn.setMinimumHeight(38)
        add_stock_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {C_GREEN}; color: white; border: none;
                padding: 8px 16px; border-radius: 6px;
                font-weight: bold; font-size: 12px;
            }}
            QPushButton:hover {{ background-color: {C_GREEN2}; }}
        """)
        add_stock_btn.clicked.connect(self._open_add_stock_dialog)

        add_svc_btn = QPushButton("+ Add Service")
        add_svc_btn.setMinimumHeight(38)
        add_svc_btn.setStyleSheet(_ADD_BTN_STYLE)
        add_svc_btn.clicked.connect(self.open_add_service_dialog)

        top_row = QWidget()
        tr = QHBoxLayout(top_row)
        tr.setContentsMargins(0, 0, 0, 0)
        tr.setSpacing(8)
        tr.addWidget(self._filter_bar_services_active, 1)
        tr.addWidget(add_stock_btn)
        tr.addWidget(add_svc_btn)

        return self._make_panel(top_row, self._bulk_services_active, self.services_table)

    def _render_active_services(self, table, rows):
        self._checkboxes["services_active"] = {}
        table.setRowCount(len(rows))
        for ri, svc in enumerate(rows):
            table.setRowHeight(ri, 56)
            sid = svc["id"]
            self._add_checkbox_row(table, ri, "services_active", self._bulk_services_active, sid)
            for ci, val in enumerate([str(svc["id"]), svc["name"], f"₱{svc['price']:.2f}"]):
                _set_table_item(table, ri, ci + 1, val)
            # col 4 — image
            img_lbl = QLabel()
            img_lbl.setAlignment(Qt.AlignCenter)
            ip = svc.get("image_path", "")
            if ip and os.path.exists(ip):
                img_lbl.setPixmap(QPixmap(ip).scaled(44, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            else:
                img_lbl.setText("—")
                img_lbl.setStyleSheet(f"color: {C_LIGHT}; font-size: 12px;")
            table.setCellWidget(ri, 4, img_lbl)
            # col 5 — Manage Variants
            table.setCellWidget(ri, 5, _cell_widget(
                _make_flat_btn("Variants", "#7C3AED", "#F5F3FF", "#EDE9FE",
                               lambda _, s=svc: self._open_variants_dialog(s))
            ))
            # col 6 — Edit / Archive
            table.setCellWidget(ri, 6, _cell_widget(
                _make_flat_btn("Edit", C_BLUE, "#EFF6FF", "#DBEAFE",
                               lambda _, s=svc: self._edit_service(s)),
                _make_btn("Archive", C_AMBER, C_AMBER2,
                          lambda _, s=svc: self._archive_service(s)),
            ))

    def load_services(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT id,name,price,image_path FROM services WHERE is_archived=0")
            rows = [{"id":r[0],"name":r[1],"price":float(r[2]),"image_path":r[3] or ""}
                    for r in cur.fetchall()]
            conn.close()
            self.services_table.set_data(rows)
        except Exception as e:
            print(f"load_services: {e}")

    def _bulk_archive_services(self):
        ids = self._get_checked_ids("services_active")
        if not ids: return
        if QMessageBox.question(self, "Archive Selected", f"Archive {len(ids)} service(s)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.executemany("UPDATE services SET is_archived=1 WHERE id=%s", [(i,) for i in ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Archive Service", f"Bulk archived {len(ids)} service(s): IDs {ids}")
                self.load_services(); self.load_archived_services()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _create_archived_services_panel(self):
        self._filter_bar_services_archived = SearchBar("Search archived services…")
        self._bulk_services_archived = BulkToolbar(
            "Delete Selected", C_RED, C_RED2,
            lambda c: self._select_all_for("services_archived", c),
            self._bulk_delete_services,
            action2_label="Restore Selected", action2_color=C_GREEN, action2_hover=C_GREEN2,
            on_action2=self._bulk_restore_services,
        )
        cols = ["", "Service ID", "Service Name", "Unit Price (₱)", "Image", "Actions"]
        self.archive_table = SortableTable(
            cols, sortable_cols=[1, 2, 3],
            render_fn=self._render_archived_services,
            style=ARCHIVE_TABLE_STYLE,
        )
        self.archive_table._col_key_fns = {1: lambda r: int(r["id"]), 3: lambda r: float(r["price"])}
        self.archive_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.archive_table.setColumnWidth(0, 44)
        self.archive_table.attach_filter(self._filter_bar_services_archived, self._service_filter)
        return self._make_panel(self._filter_bar_services_archived,
                                self._bulk_services_archived, self.archive_table)

    def _render_archived_services(self, table, rows):
        self._checkboxes["services_archived"] = {}
        table.setRowCount(len(rows))
        for ri, svc in enumerate(rows):
            table.setRowHeight(ri, 56)
            sid = svc["id"]
            self._add_checkbox_row(table, ri, "services_archived", self._bulk_services_archived, sid)
            for ci, val in enumerate([str(svc["id"]), svc["name"], f"₱{svc['price']:.2f}"]):
                _set_table_item(table, ri, ci + 1, val)
            img_lbl = QLabel()
            img_lbl.setAlignment(Qt.AlignCenter)
            ip = svc.get("image_path", "")
            if ip and os.path.exists(ip):
                img_lbl.setPixmap(QPixmap(ip).scaled(44, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            else:
                img_lbl.setText("—")
                img_lbl.setStyleSheet(f"color: {C_LIGHT}; font-size: 12px;")
            table.setCellWidget(ri, 4, img_lbl)
            table.setCellWidget(ri, 5, _cell_widget(
                _make_flat_btn("Restore", C_GREEN, "#F0FDF4", "#DCFCE7",
                               lambda _, s=svc: self._restore_service(s)),
                _make_btn("Delete", C_RED, C_RED2,
                          lambda _, s=svc: self._delete_service(s)),
            ))

    def load_archived_services(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT id,name,price,image_path FROM services WHERE is_archived=1")
            rows = [{"id":r[0],"name":r[1],"price":float(r[2]),"image_path":r[3] or ""}
                    for r in cur.fetchall()]
            cur.close(); conn.close()
            self.archive_table.set_data(rows)
        except Exception as e:
            print(f"load_archived_services: {e}")

    def _bulk_restore_services(self):
        ids = self._get_checked_ids("services_archived")
        if not ids: return
        if QMessageBox.question(self, "Restore Selected", f"Restore {len(ids)} service(s)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.executemany("UPDATE services SET is_archived=0 WHERE id=%s", [(i,) for i in ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Restore Service", f"Bulk restored {len(ids)} service(s): IDs {ids}")
                self.load_services(); self.load_archived_services()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_delete_services(self):
        ids = self._get_checked_ids("services_archived")
        if not ids: return
        if QMessageBox.question(self, "Move to Trash", f"Move {len(ids)} service(s) to Trash?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(ids))
                cur.execute(f"SELECT id,name,price,image_path FROM services WHERE id IN ({fmt})", ids)
                rows = cur.fetchall()
                cur.executemany("INSERT INTO trash (record_type,record_id,record_data) VALUES (%s,%s,%s)",
                    [("service", r[0], json.dumps({"id":r[0],"name":r[1],"price":str(r[2]),
                       "image_path":r[3] or ""})) for r in rows])
                cur.executemany("DELETE FROM services WHERE id=%s", [(i,) for i in ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Delete Service", f"Bulk moved {len(ids)} service(s) to Trash: IDs {ids}")
                self.load_archived_services(); self.load_services(); self.load_trash_services()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def open_add_service_dialog(self):
        self._refresh_timer.stop()
        dlg = ServiceDialog(svc=None, parent=self)
        if dlg.exec_() == QDialog.Accepted:
            data = dlg.get_service_data()
            image_path = None
            if data["image_path"]:
                try:
                    os.makedirs("service_images", exist_ok=True)
                    dest = os.path.join("service_images", os.path.basename(data["image_path"]))
                    shutil.copy2(data["image_path"], dest)
                    image_path = dest
                except Exception as img_err:
                    QMessageBox.warning(self, "Image Warning",
                        f"Could not copy image — service saved without it.\n{img_err}")
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.execute("INSERT INTO services (name,price,image_path,is_archived) VALUES (%s,%s,%s,0)",
                            (data["name"], data["price"], image_path))
                conn.commit(); cur.close(); conn.close()
                QMessageBox.information(self, "Success", f"Service '{data['name']}' added!")
                log_activity("Add Service", f"Added service: '{data['name']}' at ₱{data['price']:.2f}")
                self.load_services()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))
        self._refresh_timer.start(5000)

    def _edit_service(self, svc):
        self._refresh_timer.stop()
        dlg = ServiceDialog(svc=svc, parent=self)
        if dlg.exec_() == QDialog.Accepted:
            data = dlg.get_service_data()
            image_path = svc.get("image_path") or None
            if data["image_path"] and data["image_path"] != image_path:
                try:
                    os.makedirs("service_images", exist_ok=True)
                    dest = os.path.join("service_images", os.path.basename(data["image_path"]))
                    shutil.copy2(data["image_path"], dest)
                    image_path = dest
                except Exception as img_err:
                    QMessageBox.warning(self, "Image Warning", f"Could not copy image.\n{img_err}")
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.execute("UPDATE services SET name=%s,price=%s,image_path=%s WHERE id=%s",
                            (data["name"], data["price"], image_path, svc["id"]))
                conn.commit(); cur.close(); conn.close()
                log_activity("Edit Service", f"Edited service ID {svc['id']}: '{svc['name']}' → '{data['name']}' at ₱{data['price']:.2f}")
                self.load_services()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))
        self._refresh_timer.start(5000)

    def _archive_service(self, svc):
        if QMessageBox.question(self, "Archive Service", f"Archive '{svc['name']}'?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.execute("UPDATE services SET is_archived=1 WHERE id=%s", (svc["id"],))
                conn.commit(); cur.close(); conn.close()
                log_activity("Archive Service", f"Archived service ID {svc['id']}: '{svc['name']}'")
                self.load_services(); self.load_archived_services()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _restore_service(self, svc):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("UPDATE services SET is_archived=0 WHERE id=%s", (svc["id"],))
            conn.commit(); cur.close(); conn.close()
            log_activity("Restore Service", f"Restored service ID {svc['id']}: '{svc['name']}'")
            self.load_services(); self.load_archived_services()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))

    def _delete_service(self, svc):
        if QMessageBox.question(self, "Move to Trash", f"Move '{svc['name']}' to Trash?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT id,service_id,name,price FROM service_variants WHERE service_id=%s", (svc["id"],))
            variants = [{"id":v[0],"service_id":v[1],"name":v[2],"price":str(v[3])} for v in cur.fetchall()]
            data = json.dumps({"id":svc["id"],"name":svc["name"],"price":str(svc["price"]),
                               "image_path":svc.get("image_path",""),"variants":variants})
            cur.execute("INSERT INTO trash (record_type,record_id,record_data) VALUES (%s,%s,%s)",
                        ("service", svc["id"], data))
            cur.execute("DELETE FROM service_variants WHERE service_id=%s", (svc["id"],))
            cur.execute("DELETE FROM services WHERE id=%s", (svc["id"],))
            conn.commit(); cur.close(); conn.close()
            log_activity("Delete Service", f"Permanently deleted service ID {svc['id']}: '{svc['name']}'")
            self.load_archived_services(); self.load_trash_services()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))

    def _open_variants_dialog(self, svc):
        self._refresh_timer.stop()
        ManageVariantsDialog(svc, self).exec_()
        self._refresh_timer.start(5000)

    def _open_add_stock_dialog(self):
        self._refresh_timer.stop()
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT id, name FROM services WHERE is_archived=0 ORDER BY name")
            services = [{"id": r[0], "name": r[1]} for r in cur.fetchall()]
            conn.close()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))
            self._refresh_timer.start(5000)
            return
        AddStockDialog(services, self).exec_()
        self.load_services()
        self._refresh_timer.start(5000)

    # ==========================================================
    #  TAB 4 — TICKETS
    # ==========================================================
    def _create_tickets_tab(self):
        return self._make_tabbed_section(
            "tickets_subtabs",
            [
                ("Active Tickets",   self._create_active_tickets_panel),
                ("Resolved Tickets", self._create_resolved_tickets_panel),
                ("Closed Tickets",   self._create_closed_tickets_panel),
                ("Archived Tickets", self._create_archived_tickets_panel),
            ]
        )

    def _make_tickets_table(self, render_fn, style=ACTIVE_TABLE_STYLE):
        t = SortableTable(
            ["", "ID", "Customer", "Subject", "Status", "Date", "Actions"],
            sortable_cols=range(1, 6),
            render_fn=render_fn,
            style=style,
        )
        t._col_key_fns = {1: lambda r: int(r[0])}
        t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        t.setColumnWidth(0, 44)
        return t

    def _render_tickets_rows(self, table, rows, key, toolbar, action_fn):
        """Shared row renderer for Open/Resolved/Closed ticket tables."""
        self._checkboxes[key] = {}
        table.setRowCount(len(rows))
        for ri, row in enumerate(rows):
            table.setRowHeight(ri, 50)
            tid = row[0]
            self._add_checkbox_row(table, ri, key, toolbar, tid)
            for ci, val in enumerate([str(row[0]), str(row[1]), str(row[2])]):
                _set_table_item(table, ri, ci + 1, val)
            table.setCellWidget(ri, 4, self._make_status_cell(str(row[3])))
            _set_table_item(table, ri, 5, str(row[4]))
            table.setCellWidget(ri, 6, _cell_widget(*action_fn(row, tid)))

    def _create_active_tickets_panel(self):
        self._filter_bar_tickets_active = FilterBar("Search by ID, customer, or subject…")
        self._bulk_tickets_active = BulkToolbar(
            "Archive Selected", C_AMBER, C_AMBER2,
            lambda c: self._select_all_for("tickets_active", c),
            self._bulk_archive_tickets,
        )
        self.tickets_table = self._make_tickets_table(self._render_active_tickets)
        self.tickets_table.attach_filter(self._filter_bar_tickets_active, self._ticket_filter)
        return self._make_panel(self._filter_bar_tickets_active,
                                self._bulk_tickets_active, self.tickets_table)

    def _render_active_tickets(self, table, rows):
        def actions(row, tid):
            return [
                _make_flat_btn("View", C_BLUE, "#EFF6FF", "#DBEAFE",
                               lambda _, r=row: self._view_ticket(r)),
                _make_btn("Archive", C_AMBER, C_AMBER2,
                          lambda _, t=tid: self._archive_ticket(t)),
            ]
        self._render_tickets_rows(table, rows, "tickets_active",
                                  self._bulk_tickets_active, actions)

    def load_tickets(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("""SELECT id,customer_name,subject,status,created_at,description
                FROM tickets WHERE is_archived=0 AND status IN ('Open','In Progress')
                ORDER BY created_at DESC""")
            self.tickets_table.set_data(cur.fetchall())
            conn.close()
        except Exception as e:
            print(f"load_tickets: {e}")

    def _bulk_archive_tickets(self):
        ids = self._get_checked_ids("tickets_active")
        if not ids: return
        if QMessageBox.question(self, "Archive Selected", f"Archive {len(ids)} ticket(s)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.executemany("UPDATE tickets SET is_archived=1 WHERE id=%s", [(i,) for i in ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Archive Ticket", f"Bulk archived {len(ids)} ticket(s): IDs {ids}")
                self.load_tickets(); self.load_resolved_tickets()
                self.load_closed_tickets(); self.load_archived_tickets()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _view_ticket(self, row):
        self._refresh_timer.stop()
        TicketDetailDialog(row, self).exec_()
        self.load_tickets(); self.load_resolved_tickets()
        self.load_closed_tickets(); self.load_archived_tickets()
        self._refresh_timer.start(5000)

    def _archive_ticket(self, ticket_id):
        if QMessageBox.question(self, "Archive Ticket", f"Archive ticket #{ticket_id}?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.execute("UPDATE tickets SET is_archived=1 WHERE id=%s", (ticket_id,))
                conn.commit(); cur.close(); conn.close()
                log_activity("Archive Ticket", f"Archived ticket #{ticket_id}")
                self.load_tickets(); self.load_resolved_tickets()
                self.load_closed_tickets(); self.load_archived_tickets()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _create_resolved_tickets_panel(self):
        self._filter_bar_tickets_resolved = FilterBar("Search resolved tickets…")
        self._bulk_tickets_resolved = BulkToolbar(
            "Archive Selected", C_AMBER, C_AMBER2,
            lambda c: self._select_all_for("tickets_resolved", c),
            lambda: self._bulk_archive_ticket_group("tickets_resolved"),
        )
        self.resolved_tickets_table = self._make_tickets_table(self._render_resolved_tickets)
        self.resolved_tickets_table.attach_filter(
            self._filter_bar_tickets_resolved, self._ticket_filter)
        return self._make_panel(self._filter_bar_tickets_resolved,
                                self._bulk_tickets_resolved, self.resolved_tickets_table)

    def _render_resolved_tickets(self, table, rows):
        def actions(row, tid):
            return [_make_btn("Archive", C_AMBER, C_AMBER2,
                              lambda _, t=tid: self._archive_ticket(t))]
        self._render_tickets_rows(table, rows, "tickets_resolved",
                                  self._bulk_tickets_resolved, actions)

    def load_resolved_tickets(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("""SELECT id,customer_name,subject,status,created_at,description
                FROM tickets WHERE is_archived=0 AND status='Resolved'
                ORDER BY created_at DESC""")
            self.resolved_tickets_table.set_data(cur.fetchall())
            conn.close()
        except Exception as e:
            print(f"load_resolved_tickets: {e}")

    def _create_closed_tickets_panel(self):
        self._filter_bar_tickets_closed = FilterBar("Search closed tickets…")
        self._bulk_tickets_closed = BulkToolbar(
            "Archive Selected", C_AMBER, C_AMBER2,
            lambda c: self._select_all_for("tickets_closed", c),
            lambda: self._bulk_archive_ticket_group("tickets_closed"),
        )
        self.closed_tickets_table = self._make_tickets_table(self._render_closed_tickets)
        self.closed_tickets_table.attach_filter(
            self._filter_bar_tickets_closed, self._ticket_filter)
        return self._make_panel(self._filter_bar_tickets_closed,
                                self._bulk_tickets_closed, self.closed_tickets_table)

    def _render_closed_tickets(self, table, rows):
        def actions(row, tid):
            return [_make_btn("Archive", C_AMBER, C_AMBER2,
                              lambda _, t=tid: self._archive_ticket(t))]
        self._render_tickets_rows(table, rows, "tickets_closed",
                                  self._bulk_tickets_closed, actions)

    def load_closed_tickets(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("""SELECT id,customer_name,subject,status,created_at,description
                FROM tickets WHERE is_archived=0 AND status='Closed'
                ORDER BY created_at DESC""")
            self.closed_tickets_table.set_data(cur.fetchall())
            conn.close()
        except Exception as e:
            print(f"load_closed_tickets: {e}")

    def _bulk_archive_ticket_group(self, key):
        ids = self._get_checked_ids(key)
        if not ids: return
        if QMessageBox.question(self, "Archive Selected", f"Archive {len(ids)} ticket(s)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.executemany("UPDATE tickets SET is_archived=1 WHERE id=%s", [(i,) for i in ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Archive Ticket", f"Bulk archived {len(ids)} ticket(s): IDs {ids}")
                self.load_resolved_tickets(); self.load_closed_tickets(); self.load_archived_tickets()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _create_archived_tickets_panel(self):
        self._filter_bar_tickets_archived = FilterBar("Search archived tickets…")
        self._bulk_tickets_archived = BulkToolbar(
            "Delete Selected", C_RED, C_RED2,
            lambda c: self._select_all_for("tickets_archived", c),
            self._bulk_delete_tickets,
            action2_label="Restore Selected", action2_color=C_GREEN, action2_hover=C_GREEN2,
            on_action2=self._bulk_restore_tickets_selected,
        )
        self.archived_tickets_table = self._make_tickets_table(
            self._render_archived_tickets, style=ARCHIVE_TABLE_STYLE)
        self.archived_tickets_table.attach_filter(
            self._filter_bar_tickets_archived, self._ticket_filter)
        return self._make_panel(self._filter_bar_tickets_archived,
                                self._bulk_tickets_archived, self.archived_tickets_table)

    def _render_archived_tickets(self, table, rows):
        def actions(row, tid):
            return [
                _make_flat_btn("Restore", C_GREEN, "#F0FDF4", "#DCFCE7",
                               lambda _, t=tid: self._restore_ticket(t)),
                _make_btn("Delete", C_RED, C_RED2,
                          lambda _, t=tid: self._delete_ticket(t)),
            ]
        self._render_tickets_rows(table, rows, "tickets_archived",
                                  self._bulk_tickets_archived, actions)

    def load_archived_tickets(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("""SELECT id,customer_name,subject,status,created_at,description
                FROM tickets WHERE is_archived=1 ORDER BY created_at DESC""")
            self.archived_tickets_table.set_data(cur.fetchall())
            conn.close()
        except Exception as e:
            print(f"load_archived_tickets: {e}")

    def _restore_ticket(self, ticket_id):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("UPDATE tickets SET is_archived=0 WHERE id=%s", (ticket_id,))
            conn.commit(); cur.close(); conn.close()
            log_activity("Restore Ticket", f"Restored ticket #{ticket_id}")
            self.load_tickets(); self.load_archived_tickets()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))

    def _delete_ticket(self, ticket_id):
        if QMessageBox.question(self, "Move to Trash", f"Move ticket #{ticket_id} to Trash?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT id,customer_name,subject,status,created_at FROM tickets WHERE id=%s", (ticket_id,))
            row = cur.fetchone()
            if row:
                data = json.dumps({"id":row[0],"customer_name":row[1],"subject":row[2],
                                   "status":row[3],"created_at":str(row[4])})
                cur.execute("INSERT INTO trash (record_type,record_id,record_data) VALUES (%s,%s,%s)",
                            ("ticket", ticket_id, data))
            cur.execute("DELETE FROM tickets WHERE id=%s", (ticket_id,))
            conn.commit(); cur.close(); conn.close()
            log_activity("Delete Ticket", f"Moved ticket #{ticket_id} to Trash")
            self.load_archived_tickets(); self.load_trash_tickets()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_restore_tickets_selected(self):
        ids = self._get_checked_ids("tickets_archived")
        if not ids: return
        if QMessageBox.question(self, "Restore Selected", f"Restore {len(ids)} ticket(s)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.executemany("UPDATE tickets SET is_archived=0 WHERE id=%s", [(i,) for i in ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Restore Ticket", f"Bulk restored {len(ids)} ticket(s): IDs {ids}")
                self.load_tickets(); self.load_archived_tickets()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_delete_tickets(self):
        ids = self._get_checked_ids("tickets_archived")
        if not ids: return
        if QMessageBox.question(self, "Move to Trash", f"Move {len(ids)} ticket(s) to Trash?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(ids))
                cur.execute(f"SELECT id,customer_name,subject,status,created_at FROM tickets WHERE id IN ({fmt})", ids)
                rows = cur.fetchall()
                cur.executemany("INSERT INTO trash (record_type,record_id,record_data) VALUES (%s,%s,%s)",
                    [("ticket", r[0], json.dumps({"id":r[0],"customer_name":r[1],"subject":r[2],
                       "status":r[3],"created_at":str(r[4])})) for r in rows])
                cur.executemany("DELETE FROM tickets WHERE id=%s", [(i,) for i in ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Delete Ticket", f"Bulk moved {len(ids)} ticket(s) to Trash: IDs {ids}")
                self.load_archived_tickets(); self.load_trash_tickets()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    # ==========================================================
    #  TAB 5 — TRASH
    # ==========================================================
    def _create_trash_tab(self):
        widget = QWidget()
        outer  = QVBoxLayout(widget)
        outer.setContentsMargins(20, 20, 20, 20)
        outer.setSpacing(0)

        # Subtle warning header
        warn = QFrame()
        warn.setStyleSheet(f"""
            QFrame {{
                background-color: #FEF2F2; border: 1px solid #FECACA;
                border-bottom: none; border-radius: 8px 8px 0 0;
            }}
        """)
        warn.setFixedHeight(44)
        wl = QHBoxLayout(warn)
        wl.setContentsMargins(16, 0, 16, 0)
        wl.addWidget(QLabel("Trash",
            styleSheet=f"color: #991B1B; font-size: 13px; font-weight: bold;"))
        wl.addStretch()
        wl.addWidget(QLabel("Items here can be restored or permanently deleted.",
            styleSheet="color: #B91C1C; font-size: 11px;"))
        outer.addWidget(warn)

        subnav = QFrame()
        subnav.setStyleSheet(f"""
            QFrame {{
                background-color: {C_WHITE}; border: 1px solid {C_BORDER};
                border-bottom: none;
            }}
        """)
        snl = QHBoxLayout(subnav)
        snl.setContentsMargins(10, 8, 10, 0)
        snl.setSpacing(4)

        self.trash_subtabs = QTabWidget()
        self.trash_subtabs.setStyleSheet(_SUBTAB_STYLE)

        nav_btns = []
        tabs_defs = [
            ("Transactions", self._create_trash_transactions_panel),
            ("Receipts",     self._create_trash_receipts_panel),
            ("Services",     self._create_trash_services_panel),
            ("Tickets",      self._create_trash_tickets_panel),
            ("Variants",     self._create_trash_variants_panel),
        ]
        for i, (label, factory) in enumerate(tabs_defs):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setChecked(i == 0)
            btn.setStyleSheet(_SUBNAV_BTN_STYLE)
            btn.clicked.connect(
                lambda _, idx=i, btns=nav_btns: self._switch_subtab(self.trash_subtabs, btns, idx)
            )
            nav_btns.append(btn)
            snl.addWidget(btn)
            self.trash_subtabs.addTab(factory(), "")

        snl.addStretch()
        outer.addWidget(subnav)
        outer.addWidget(self.trash_subtabs, 1)
        return widget

    # --  Trash generic helpers  -----------------------------------
    def _make_trash_panel(self, filter_widget, bulk_toolbar, table):
        return self._make_panel(filter_widget, bulk_toolbar, table)

    def _make_trash_table(self, cols, render_fn):
        t = SortableTable(cols, sortable_cols=range(1, len(cols)-1),
                          render_fn=render_fn, style=ARCHIVE_TABLE_STYLE)
        t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        t.setColumnWidth(0, 44)
        return t

    # -- Trash: Transactions ---------------------------------------
    def _create_trash_transactions_panel(self):
        self._filter_bar_trash_txn = FilterBar("Search deleted transactions…")
        self._bulk_trash_txn = BulkToolbar(
            "Delete Forever", C_RED, C_RED2,
            lambda c: self._select_all_for("trash_txn", c),
            self._bulk_perm_delete_transactions,
            action2_label="Restore Selected", action2_color=C_GREEN, action2_hover=C_GREEN2,
            on_action2=self._bulk_restore_trash_transactions,
        )
        self.trash_txn_table = self._make_trash_table(
            ["", "ID", "Customer", "Total", "Date", "Actions"],
            self._render_trash_transactions,
        )
        self.trash_txn_table.attach_filter(
            self._filter_bar_trash_txn,
            lambda r, t, df, dt: (not t or t in str(r.get("id","")).lower()
                                  or t in str(r.get("customer_name","")).lower())
        )
        return self._make_trash_panel(self._filter_bar_trash_txn,
                                      self._bulk_trash_txn, self.trash_txn_table)

    def _render_trash_transactions(self, table, rows):
        self._checkboxes["trash_txn"] = {}
        table.setRowCount(len(rows))
        for ri, row in enumerate(rows):
            table.setRowHeight(ri, 46)
            trash_id = row["trash_id"]
            self._add_checkbox_row(table, ri, "trash_txn", self._bulk_trash_txn, trash_id)
            total = row.get("total_amount", "0")
            for ci, val in enumerate([str(row.get("id","—")), str(row.get("customer_name","—")),
                                       f"₱{float(total):.2f}", str(row.get("transaction_date","—"))]):
                _set_table_item(table, ri, ci + 1, val)
            table.setCellWidget(ri, 5, _cell_widget(
                _make_flat_btn("Restore", C_GREEN, "#F0FDF4", "#DCFCE7",
                               lambda _, t=trash_id: self._restore_trash_transaction(t)),
                _make_btn("Delete Forever", C_RED, C_RED2,
                          lambda _, t=trash_id: self._perm_delete_transaction(t)),
            ))

    def load_trash_transactions(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT id,record_id,record_data,deleted_at FROM trash WHERE record_type='transaction' ORDER BY deleted_at DESC")
            rows = []
            for r in cur.fetchall():
                d = json.loads(r[2]); d["trash_id"] = r[0]; d["deleted_at"] = str(r[3])
                rows.append(d)
            conn.close()
            self.trash_txn_table.set_data(rows)
        except Exception as e:
            print(f"load_trash_transactions: {e}")

    def _restore_trash_transaction(self, trash_id):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT record_id,record_data FROM trash WHERE id=%s", (trash_id,))
            row = cur.fetchone()
            if row:
                d = json.loads(row[1])
                cur.execute("""INSERT IGNORE INTO transactions
                    (id,customer_name,total_amount,transaction_date,status,payment_method,is_archived)
                    VALUES (%s,%s,%s,%s,%s,%s,0)""",
                    (d["id"],d.get("customer_name"),d.get("total_amount"),
                     d.get("transaction_date"),d.get("status"),d.get("payment_method")))
                cur.execute("UPDATE transactions SET is_archived=0 WHERE id=%s", (d["id"],))
                cur.execute("DELETE FROM trash WHERE id=%s", (trash_id,))
                log_activity("Trash Restore", f"Restored transaction #{d['id']} from Trash")
            conn.commit(); cur.close(); conn.close()
            self.load_trash_transactions(); self.load_archived_transactions(); self.load_transactions()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))

    def _perm_delete_transaction(self, trash_id):
        if QMessageBox.warning(self, "Permanent Delete",
                "Permanently delete this transaction? This CANNOT be undone!",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.execute("SELECT record_id FROM trash WHERE id=%s", (trash_id,))
                row = cur.fetchone()
                if row:
                    cur.execute("DELETE FROM transactions_items WHERE transaction_id=%s", (row[0],))
                    cur.execute("DELETE FROM transactions WHERE id=%s", (row[0],))
                cur.execute("DELETE FROM trash WHERE id=%s", (trash_id,))
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Delete Forever", f"Permanently deleted transaction #{row[0] if row else '?'} from Trash")
                self.load_trash_transactions(); self.load_archived_transactions(); self.load_live_stats()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_restore_trash_transactions(self):
        trash_ids = self._get_checked_ids("trash_txn")
        if not trash_ids: return
        if QMessageBox.question(self, "Restore Selected", f"Restore {len(trash_ids)} transaction(s)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(trash_ids))
                cur.execute(f"SELECT record_id,record_data FROM trash WHERE id IN ({fmt})", trash_ids)
                for rec_id, rec_data in cur.fetchall():
                    d = json.loads(rec_data)
                    cur.execute("""INSERT IGNORE INTO transactions
                        (id,customer_name,total_amount,transaction_date,status,payment_method,is_archived)
                        VALUES (%s,%s,%s,%s,%s,%s,0)""",
                        (d["id"],d.get("customer_name"),d.get("total_amount"),
                         d.get("transaction_date"),d.get("status"),d.get("payment_method")))
                    cur.execute("UPDATE transactions SET is_archived=0 WHERE id=%s", (d["id"],))
                cur.executemany("DELETE FROM trash WHERE id=%s", [(i,) for i in trash_ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Restore", f"Bulk restored {len(trash_ids)} transaction(s) from Trash: IDs {trash_ids}")
                self.load_trash_transactions(); self.load_archived_transactions(); self.load_transactions()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_perm_delete_transactions(self):
        trash_ids = self._get_checked_ids("trash_txn")
        if not trash_ids: return
        if QMessageBox.warning(self, "Permanent Delete",
                f"Permanently delete {len(trash_ids)} transaction(s)? CANNOT be undone!",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(trash_ids))
                cur.execute(f"SELECT record_id FROM trash WHERE id IN ({fmt})", trash_ids)
                record_ids = [r[0] for r in cur.fetchall()]
                cur.executemany("DELETE FROM transactions_items WHERE transaction_id=%s", [(i,) for i in record_ids])
                cur.executemany("DELETE FROM transactions WHERE id=%s", [(i,) for i in record_ids])
                cur.executemany("DELETE FROM trash WHERE id=%s", [(i,) for i in trash_ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Delete Forever", f"Permanently deleted {len(trash_ids)} transaction(s) from Trash: IDs {record_ids}")
                self.load_trash_transactions(); self.load_archived_transactions(); self.load_live_stats()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    # -- Trash: Receipts -------------------------------------------
    def _create_trash_receipts_panel(self):
        self._filter_bar_trash_receipts = FilterBar("Search deleted receipts…")
        self._bulk_trash_receipts = BulkToolbar(
            "Delete Forever", C_RED, C_RED2,
            lambda c: self._select_all_for("trash_receipts", c),
            self._bulk_perm_delete_receipts,
            action2_label="Restore Selected", action2_color=C_GREEN, action2_hover=C_GREEN2,
            on_action2=self._bulk_restore_trash_receipts,
        )
        self.trash_receipts_table = self._make_trash_table(
            ["", "ID", "Receipt No", "Transaction ID", "Date", "Actions"],
            self._render_trash_receipts,
        )
        self.trash_receipts_table.attach_filter(
            self._filter_bar_trash_receipts,
            lambda r, t, df, dt: (not t or t in str(r.get("id","")).lower()
                                  or t in str(r.get("receipt_number","")).lower()
                                  or t in str(r.get("transaction_id","")).lower())
        )
        return self._make_trash_panel(self._filter_bar_trash_receipts,
                                      self._bulk_trash_receipts, self.trash_receipts_table)

    def _render_trash_receipts(self, table, rows):
        self._checkboxes["trash_receipts"] = {}
        table.setRowCount(len(rows))
        for ri, row in enumerate(rows):
            table.setRowHeight(ri, 46)
            trash_id = row["trash_id"]
            self._add_checkbox_row(table, ri, "trash_receipts", self._bulk_trash_receipts, trash_id)
            for ci, val in enumerate([str(row.get("id","—")), str(row.get("receipt_number","—")),
                                       str(row.get("transaction_id","—")), str(row.get("issue_at","—"))]):
                _set_table_item(table, ri, ci + 1, val)
            table.setCellWidget(ri, 5, _cell_widget(
                _make_flat_btn("Restore", C_GREEN, "#F0FDF4", "#DCFCE7",
                               lambda _, t=trash_id: self._restore_trash_receipt(t)),
                _make_btn("Delete Forever", C_RED, C_RED2,
                          lambda _, t=trash_id: self._perm_delete_receipt(t)),
            ))

    def load_trash_receipts(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT id,record_id,record_data,deleted_at FROM trash WHERE record_type='receipt' ORDER BY deleted_at DESC")
            rows = []
            for r in cur.fetchall():
                d = json.loads(r[2]); d["trash_id"] = r[0]; d["deleted_at"] = str(r[3])
                rows.append(d)
            conn.close()
            self.trash_receipts_table.set_data(rows)
        except Exception as e:
            print(f"load_trash_receipts: {e}")

    def _restore_trash_receipt(self, trash_id):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT record_id,record_data FROM trash WHERE id=%s", (trash_id,))
            row = cur.fetchone()
            if row:
                d = json.loads(row[1])
                cur.execute("""INSERT IGNORE INTO receipts
                    (id,receipt_number,transaction_id,issue_at,is_archived) VALUES (%s,%s,%s,%s,0)""",
                    (d["id"],d.get("receipt_number"),d.get("transaction_id"),d.get("issue_at")))
                cur.execute("UPDATE receipts SET is_archived=0 WHERE id=%s", (d["id"],))
                cur.execute("DELETE FROM trash WHERE id=%s", (trash_id,))
                log_activity("Trash Restore", f"Restored receipt '{d.get('receipt_number', d['id'])}' from Trash")
            conn.commit(); cur.close(); conn.close()
            self.load_trash_receipts(); self.load_receipts_archived(); self.load_receipts()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))

    def _perm_delete_receipt(self, trash_id):
        if QMessageBox.warning(self, "Permanent Delete",
                "Permanently delete this receipt? CANNOT be undone!",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.execute("SELECT record_id FROM trash WHERE id=%s", (trash_id,))
                row = cur.fetchone()
                if row:
                    cur.execute("DELETE FROM receipts WHERE id=%s", (row[0],))
                cur.execute("DELETE FROM trash WHERE id=%s", (trash_id,))
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Delete Forever", f"Permanently deleted receipt #{row[0] if row else '?'} from Trash")
                self.load_trash_receipts(); self.load_receipts_archived()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_restore_trash_receipts(self):
        trash_ids = self._get_checked_ids("trash_receipts")
        if not trash_ids: return
        if QMessageBox.question(self, "Restore Selected", f"Restore {len(trash_ids)} receipt(s)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(trash_ids))
                cur.execute(f"SELECT record_id,record_data FROM trash WHERE id IN ({fmt})", trash_ids)
                for _, rec_data in cur.fetchall():
                    d = json.loads(rec_data)
                    cur.execute("""INSERT IGNORE INTO receipts
                        (id,receipt_number,transaction_id,issue_at,is_archived) VALUES (%s,%s,%s,%s,0)""",
                        (d["id"],d.get("receipt_number"),d.get("transaction_id"),d.get("issue_at")))
                    cur.execute("UPDATE receipts SET is_archived=0 WHERE id=%s", (d["id"],))
                cur.executemany("DELETE FROM trash WHERE id=%s", [(i,) for i in trash_ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Restore", f"Bulk restored {len(trash_ids)} receipt(s) from Trash: IDs {trash_ids}")
                self.load_trash_receipts(); self.load_receipts_archived(); self.load_receipts()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_perm_delete_receipts(self):
        trash_ids = self._get_checked_ids("trash_receipts")
        if not trash_ids: return
        if QMessageBox.warning(self, "Permanent Delete",
                f"Permanently delete {len(trash_ids)} receipt(s)? CANNOT be undone!",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(trash_ids))
                cur.execute(f"SELECT record_id FROM trash WHERE id IN ({fmt})", trash_ids)
                record_ids = [r[0] for r in cur.fetchall()]
                cur.executemany("DELETE FROM receipts WHERE id=%s", [(i,) for i in record_ids])
                cur.executemany("DELETE FROM trash WHERE id=%s", [(i,) for i in trash_ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Delete Forever", f"Permanently deleted {len(trash_ids)} receipt(s) from Trash: IDs {record_ids}")
                self.load_trash_receipts(); self.load_receipts_archived()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    # -- Trash: Services -------------------------------------------
    def _create_trash_services_panel(self):
        self._filter_bar_trash_services = SearchBar("Search deleted services…")
        self._bulk_trash_services = BulkToolbar(
            "Delete Forever", C_RED, C_RED2,
            lambda c: self._select_all_for("trash_services", c),
            self._bulk_perm_delete_services,
            action2_label="Restore Selected", action2_color=C_GREEN, action2_hover=C_GREEN2,
            on_action2=self._bulk_restore_trash_services,
        )
        self.trash_services_table = SortableTable(
            ["", "ID", "Name", "Price", "Image", "Actions"],
            sortable_cols=range(1, 4),
            render_fn=self._render_trash_services,
            style=ARCHIVE_TABLE_STYLE,
        )
        self.trash_services_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.trash_services_table.setColumnWidth(0, 44)
        self.trash_services_table._is_search_bar = True
        self.trash_services_table.attach_filter(
            self._filter_bar_trash_services,
            lambda r, t: (not t or t in str(r.get("id","")).lower()
                          or t in str(r.get("name","")).lower())
        )
        return self._make_trash_panel(self._filter_bar_trash_services,
                                      self._bulk_trash_services, self.trash_services_table)

    def _render_trash_services(self, table, rows):
        self._checkboxes["trash_services"] = {}
        table.setRowCount(len(rows))
        for ri, svc in enumerate(rows):
            table.setRowHeight(ri, 56)
            trash_id = svc["trash_id"]
            self._add_checkbox_row(table, ri, "trash_services", self._bulk_trash_services, trash_id)
            price = svc.get("price", "0")
            for ci, val in enumerate([str(svc.get("id","—")), str(svc.get("name","—")),
                                       f"₱{float(price):.2f}"]):
                _set_table_item(table, ri, ci + 1, val)
            img_lbl = QLabel()
            img_lbl.setAlignment(Qt.AlignCenter)
            ip = svc.get("image_path", "")
            if ip and os.path.exists(ip):
                img_lbl.setPixmap(QPixmap(ip).scaled(44, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            else:
                img_lbl.setText("—"); img_lbl.setStyleSheet(f"color: {C_LIGHT}; font-size: 12px;")
            table.setCellWidget(ri, 4, img_lbl)
            table.setCellWidget(ri, 5, _cell_widget(
                _make_flat_btn("Restore", C_GREEN, "#F0FDF4", "#DCFCE7",
                               lambda _, t=trash_id: self._restore_trash_service(t)),
                _make_btn("Delete Forever", C_RED, C_RED2,
                          lambda _, t=trash_id: self._perm_delete_service(t)),
            ))

    def load_trash_services(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT id,record_id,record_data,deleted_at FROM trash WHERE record_type='service' ORDER BY deleted_at DESC")
            rows = []
            for r in cur.fetchall():
                d = json.loads(r[2]); d["trash_id"] = r[0]; d["deleted_at"] = str(r[3])
                rows.append(d)
            conn.close()
            self.trash_services_table.set_data(rows)
        except Exception as e:
            print(f"load_trash_services: {e}")

    def _restore_trash_service(self, trash_id):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT record_id,record_data FROM trash WHERE id=%s", (trash_id,))
            row = cur.fetchone()
            if row:
                d = json.loads(row[1])
                cur.execute("""INSERT IGNORE INTO services
                    (id,name,price,image_path,is_archived) VALUES (%s,%s,%s,%s,0)""",
                    (d["id"],d.get("name"),d.get("price"),d.get("image_path") or None))
                cur.execute("UPDATE services SET is_archived=0,image_path=%s WHERE id=%s",
                            (d.get("image_path") or None, d["id"]))
                for v in d.get("variants", []):
                    cur.execute("""INSERT IGNORE INTO service_variants
                        (id,service_id,name,price,is_archived) VALUES (%s,%s,%s,%s,0)""",
                        (v["id"],v["service_id"],v["name"],v["price"]))
                cur.execute("DELETE FROM trash WHERE id=%s", (trash_id,))
                log_activity("Trash Restore", f"Restored service '{d.get('name', d['id'])}' from Trash")
            conn.commit(); cur.close(); conn.close()
            self.load_trash_services(); self.load_archived_services(); self.load_services()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))

    def _perm_delete_service(self, trash_id):
        if QMessageBox.warning(self, "Permanent Delete",
                "Permanently delete this service? CANNOT be undone!",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.execute("SELECT record_id FROM trash WHERE id=%s", (trash_id,))
                row = cur.fetchone()
                if row:
                    cur.execute("DELETE FROM services WHERE id=%s", (row[0],))
                cur.execute("DELETE FROM trash WHERE id=%s", (trash_id,))
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Delete Forever", f"Permanently deleted service #{row[0] if row else '?'} from Trash")
                self.load_trash_services(); self.load_archived_services()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_restore_trash_services(self):
        trash_ids = self._get_checked_ids("trash_services")
        if not trash_ids: return
        if QMessageBox.question(self, "Restore Selected", f"Restore {len(trash_ids)} service(s)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(trash_ids))
                cur.execute(f"SELECT record_id,record_data FROM trash WHERE id IN ({fmt})", trash_ids)
                for _, rec_data in cur.fetchall():
                    d = json.loads(rec_data)
                    cur.execute("""INSERT IGNORE INTO services
                        (id,name,price,image_path,is_archived) VALUES (%s,%s,%s,%s,0)""",
                        (d["id"],d.get("name"),d.get("price"),d.get("image_path") or None))
                    cur.execute("UPDATE services SET is_archived=0,image_path=%s WHERE id=%s",
                                (d.get("image_path") or None, d["id"]))
                    for v in d.get("variants", []):
                        cur.execute("""INSERT IGNORE INTO service_variants
                            (id,service_id,name,price,is_archived) VALUES (%s,%s,%s,%s,0)""",
                            (v["id"],v["service_id"],v["name"],v["price"]))
                cur.executemany("DELETE FROM trash WHERE id=%s", [(i,) for i in trash_ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Restore", f"Bulk restored {len(trash_ids)} service(s) from Trash: IDs {trash_ids}")
                self.load_trash_services(); self.load_archived_services(); self.load_services()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_perm_delete_services(self):
        trash_ids = self._get_checked_ids("trash_services")
        if not trash_ids: return
        if QMessageBox.warning(self, "Permanent Delete",
                f"Permanently delete {len(trash_ids)} service(s)? CANNOT be undone!",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(trash_ids))
                cur.execute(f"SELECT record_id FROM trash WHERE id IN ({fmt})", trash_ids)
                record_ids = [r[0] for r in cur.fetchall()]
                cur.executemany("DELETE FROM services WHERE id=%s", [(i,) for i in record_ids])
                cur.executemany("DELETE FROM trash WHERE id=%s", [(i,) for i in trash_ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Delete Forever", f"Permanently deleted {len(trash_ids)} service(s) from Trash: IDs {record_ids}")
                self.load_trash_services(); self.load_archived_services()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    # -- Trash: Tickets --------------------------------------------
    def _create_trash_tickets_panel(self):
        self._filter_bar_trash_tickets = FilterBar("Search deleted tickets…")
        self._bulk_trash_tickets = BulkToolbar(
            "Delete Forever", C_RED, C_RED2,
            lambda c: self._select_all_for("trash_tickets", c),
            self._bulk_perm_delete_tickets,
            action2_label="Restore Selected", action2_color=C_GREEN, action2_hover=C_GREEN2,
            on_action2=self._bulk_restore_trash_tickets,
        )
        self.trash_tickets_table = self._make_trash_table(
            ["", "ID", "Customer", "Subject", "Status", "Date", "Actions"],
            self._render_trash_tickets,
        )
        self.trash_tickets_table.attach_filter(
            self._filter_bar_trash_tickets,
            lambda r, t, df, dt: (not t or t in str(r.get("id","")).lower()
                                  or t in str(r.get("customer_name","")).lower()
                                  or t in str(r.get("subject","")).lower())
        )
        return self._make_trash_panel(self._filter_bar_trash_tickets,
                                      self._bulk_trash_tickets, self.trash_tickets_table)

    def _render_trash_tickets(self, table, rows):
        self._checkboxes["trash_tickets"] = {}
        table.setRowCount(len(rows))
        for ri, row in enumerate(rows):
            table.setRowHeight(ri, 50)
            trash_id = row["trash_id"]
            self._add_checkbox_row(table, ri, "trash_tickets", self._bulk_trash_tickets, trash_id)
            for ci, val in enumerate([str(row.get("id","—")), str(row.get("customer_name","—")),
                                       str(row.get("subject","—"))]):
                _set_table_item(table, ri, ci + 1, val)
            table.setCellWidget(ri, 4, self._make_status_cell(str(row.get("status","—"))))
            _set_table_item(table, ri, 5, str(row.get("created_at","—")))
            table.setCellWidget(ri, 6, _cell_widget(
                _make_flat_btn("Restore", C_GREEN, "#F0FDF4", "#DCFCE7",
                               lambda _, t=trash_id: self._restore_trash_ticket(t)),
                _make_btn("Delete Forever", C_RED, C_RED2,
                          lambda _, t=trash_id: self._perm_delete_ticket(t)),
            ))

    def load_trash_tickets(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT id,record_id,record_data,deleted_at FROM trash WHERE record_type='ticket' ORDER BY deleted_at DESC")
            rows = []
            for r in cur.fetchall():
                d = json.loads(r[2]); d["trash_id"] = r[0]; d["deleted_at"] = str(r[3])
                rows.append(d)
            conn.close()
            self.trash_tickets_table.set_data(rows)
        except Exception as e:
            print(f"load_trash_tickets: {e}")

    def _restore_trash_ticket(self, trash_id):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT record_id,record_data FROM trash WHERE id=%s", (trash_id,))
            row = cur.fetchone()
            if row:
                d = json.loads(row[1])
                cur.execute("""INSERT IGNORE INTO tickets
                    (id,customer_name,subject,status,created_at,is_archived) VALUES (%s,%s,%s,%s,%s,0)""",
                    (d["id"],d.get("customer_name"),d.get("subject"),d.get("status"),d.get("created_at")))
                cur.execute("UPDATE tickets SET is_archived=0 WHERE id=%s", (d["id"],))
                cur.execute("DELETE FROM trash WHERE id=%s", (trash_id,))
                log_activity("Trash Restore", f"Restored ticket #{d['id']} ('{d.get('subject', '')}') from Trash")
            conn.commit(); cur.close(); conn.close()
            self.load_trash_tickets(); self.load_archived_tickets(); self.load_tickets()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))

    def _perm_delete_ticket(self, trash_id):
        if QMessageBox.warning(self, "Permanent Delete",
                "Permanently delete this ticket? CANNOT be undone!",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.execute("SELECT record_id FROM trash WHERE id=%s", (trash_id,))
                row = cur.fetchone()
                if row:
                    cur.execute("DELETE FROM tickets WHERE id=%s", (row[0],))
                cur.execute("DELETE FROM trash WHERE id=%s", (trash_id,))
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Delete Forever", f"Permanently deleted ticket #{row[0] if row else '?'} from Trash")
                self.load_trash_tickets(); self.load_archived_tickets()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_restore_trash_tickets(self):
        trash_ids = self._get_checked_ids("trash_tickets")
        if not trash_ids: return
        if QMessageBox.question(self, "Restore Selected", f"Restore {len(trash_ids)} ticket(s)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(trash_ids))
                cur.execute(f"SELECT record_id,record_data FROM trash WHERE id IN ({fmt})", trash_ids)
                for _, rec_data in cur.fetchall():
                    d = json.loads(rec_data)
                    cur.execute("""INSERT IGNORE INTO tickets
                        (id,customer_name,subject,status,created_at,is_archived) VALUES (%s,%s,%s,%s,%s,0)""",
                        (d["id"],d.get("customer_name"),d.get("subject"),d.get("status"),d.get("created_at")))
                    cur.execute("UPDATE tickets SET is_archived=0 WHERE id=%s", (d["id"],))
                cur.executemany("DELETE FROM trash WHERE id=%s", [(i,) for i in trash_ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Restore", f"Bulk restored {len(trash_ids)} ticket(s) from Trash: IDs {trash_ids}")
                self.load_trash_tickets(); self.load_archived_tickets(); self.load_tickets()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_perm_delete_tickets(self):
        trash_ids = self._get_checked_ids("trash_tickets")
        if not trash_ids: return
        if QMessageBox.warning(self, "Permanent Delete",
                f"Permanently delete {len(trash_ids)} ticket(s)? CANNOT be undone!",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(trash_ids))
                cur.execute(f"SELECT record_id FROM trash WHERE id IN ({fmt})", trash_ids)
                record_ids = [r[0] for r in cur.fetchall()]
                cur.executemany("DELETE FROM tickets WHERE id=%s", [(i,) for i in record_ids])
                cur.executemany("DELETE FROM trash WHERE id=%s", [(i,) for i in trash_ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Delete Forever", f"Permanently deleted {len(trash_ids)} ticket(s) from Trash: IDs {record_ids}")
                self.load_trash_tickets(); self.load_archived_tickets()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    # -- Trash: Variants -------------------------------------------
    def _create_trash_variants_panel(self):
        self._filter_bar_trash_variants = SearchBar("Search deleted variants…")
        self._bulk_trash_variants = BulkToolbar(
            "Delete Forever", C_RED, C_RED2,
            lambda c: self._select_all_for("trash_variants", c),
            self._bulk_perm_delete_variants,
            action2_label="Restore Selected", action2_color=C_GREEN, action2_hover=C_GREEN2,
            on_action2=self._bulk_restore_trash_variants,
        )
        self.trash_variants_table = SortableTable(
            ["", "ID", "Service", "Variant Name", "Price", "Actions"],
            sortable_cols=range(1, 5),
            render_fn=self._render_trash_variants,
            style=ARCHIVE_TABLE_STYLE,
        )
        self.trash_variants_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.trash_variants_table.setColumnWidth(0, 44)
        self.trash_variants_table._is_search_bar = True
        self.trash_variants_table.attach_filter(
            self._filter_bar_trash_variants,
            lambda r, t: (not t or t in str(r.get("id","")).lower()
                          or t in str(r.get("name","")).lower()
                          or t in str(r.get("service_name","")).lower())
        )
        return self._make_trash_panel(self._filter_bar_trash_variants,
                                      self._bulk_trash_variants, self.trash_variants_table)

    def _render_trash_variants(self, table, rows):
        self._checkboxes["trash_variants"] = {}
        table.setRowCount(len(rows))
        for ri, row in enumerate(rows):
            table.setRowHeight(ri, 46)
            trash_id = row["trash_id"]
            self._add_checkbox_row(table, ri, "trash_variants", self._bulk_trash_variants, trash_id)
            price = row.get("price", "0")
            for ci, val in enumerate([str(row.get("id","—")), str(row.get("service_name","—")),
                                       str(row.get("name","—")), f"₱{float(price):.2f}"]):
                _set_table_item(table, ri, ci + 1, val)
            table.setCellWidget(ri, 5, _cell_widget(
                _make_flat_btn("Restore", C_GREEN, "#F0FDF4", "#DCFCE7",
                               lambda _, t=trash_id: self._restore_trash_variant(t)),
                _make_btn("Delete Forever", C_RED, C_RED2,
                          lambda _, t=trash_id: self._perm_delete_variant(t)),
            ))

    def load_trash_variants(self):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT id,record_id,record_data,deleted_at FROM trash WHERE record_type='variant' ORDER BY deleted_at DESC")
            rows = []
            for r in cur.fetchall():
                d = json.loads(r[2]); d["trash_id"] = r[0]; d["deleted_at"] = str(r[3])
                rows.append(d)
            conn.close()
            self.trash_variants_table.set_data(rows)
        except Exception as e:
            print(f"load_trash_variants: {e}")

    def _restore_trash_variant(self, trash_id):
        try:
            conn = get_db_connection(); cur = conn.cursor()
            cur.execute("SELECT record_id,record_data FROM trash WHERE id=%s", (trash_id,))
            row = cur.fetchone()
            if row:
                d = json.loads(row[1])
                cur.execute("""INSERT IGNORE INTO service_variants
                    (id,service_id,name,price,is_archived) VALUES (%s,%s,%s,%s,0)""",
                    (d["id"],d.get("service_id"),d.get("name"),d.get("price")))
                cur.execute("DELETE FROM trash WHERE id=%s", (trash_id,))
                log_activity("Trash Restore", f"Restored variant '{d.get('name', d['id'])}' (service: '{d.get('service_name', '')}') from Trash")
            conn.commit(); cur.close(); conn.close()
            self.load_trash_variants()
        except Exception as e:
            QMessageBox.critical(self, "DB Error", str(e))

    def _perm_delete_variant(self, trash_id):
        if QMessageBox.warning(self, "Permanent Delete",
                "Permanently delete this variant? CANNOT be undone!",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.execute("DELETE FROM trash WHERE id=%s", (trash_id,))
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Delete Forever", f"Permanently deleted variant (trash ID #{trash_id}) from Trash")
                self.load_trash_variants()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_restore_trash_variants(self):
        trash_ids = self._get_checked_ids("trash_variants")
        if not trash_ids: return
        if QMessageBox.question(self, "Restore Selected", f"Restore {len(trash_ids)} variant(s)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                fmt = ",".join(["%s"] * len(trash_ids))
                cur.execute(f"SELECT record_id,record_data FROM trash WHERE id IN ({fmt})", trash_ids)
                for _, rec_data in cur.fetchall():
                    d = json.loads(rec_data)
                    cur.execute("""INSERT IGNORE INTO service_variants
                        (id,service_id,name,price,is_archived) VALUES (%s,%s,%s,%s,0)""",
                        (d["id"],d.get("service_id"),d.get("name"),d.get("price")))
                cur.executemany("DELETE FROM trash WHERE id=%s", [(i,) for i in trash_ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Restore", f"Bulk restored {len(trash_ids)} variant(s) from Trash: IDs {trash_ids}")
                self.load_trash_variants()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))

    def _bulk_perm_delete_variants(self):
        trash_ids = self._get_checked_ids("trash_variants")
        if not trash_ids: return
        if QMessageBox.warning(self, "Permanent Delete",
                f"Permanently delete {len(trash_ids)} variant(s)? CANNOT be undone!",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = get_db_connection(); cur = conn.cursor()
                cur.executemany("DELETE FROM trash WHERE id=%s", [(i,) for i in trash_ids])
                conn.commit(); cur.close(); conn.close()
                log_activity("Trash Delete Forever", f"Permanently deleted {len(trash_ids)} variant(s) from Trash: IDs {trash_ids}")
                self.load_trash_variants()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", str(e))


    # ==========================================================
    #  TAB 6 — ACTIVITY LOG
    # ==========================================================
    def _create_activity_log_tab(self):
        from PyQt5.QtWidgets import QScrollArea, QComboBox
        outer = QWidget()
        outer_lay = QVBoxLayout(outer)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)

        # Header bar
        header = QFrame()
        header.setStyleSheet(f"""
            QFrame {{
                background-color: {C_WHITE};
                border-bottom: 1px solid {C_BORDER};
            }}
        """)
        header.setFixedHeight(64)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(24, 0, 24, 0)
        hl.setSpacing(12)

        title = QLabel("Activity Log")
        title.setFont(QFont(FONT_UI, 15, QFont.Bold))
        title.setStyleSheet(f"color: {C_DARK};")

        lock_badge = QLabel("Read-only · Cannot be deleted or archived")
        lock_badge.setStyleSheet(f"""
            color: {C_MID}; font-size: 11px;
            background: #F3F4F6; border: 1px solid {C_BORDER};
            border-radius: 8px; padding: 4px 10px;
        """)

        self._log_search = QLineEdit()
        self._log_search.setPlaceholderText("Search logs…")
        self._log_search.setFixedWidth(220)
        self._log_search.setFixedHeight(36)
        self._log_search.setStyleSheet(f"""
            QLineEdit {{
                border: 1.5px solid {C_BORDER}; border-radius: 6px;
                padding: 6px 12px; font-size: 12px;
                color: {C_DARK}; background: {C_BG};
            }}
            QLineEdit:focus {{ border-color: {C_MID}; background: {C_WHITE}; }}
        """)
        self._log_search.textChanged.connect(self._filter_activity_logs)

        # Actor filter
        self._log_actor_filter = QComboBox()
        self._log_actor_filter.addItems(["All Actors", "Admin", "Cashier"])
        self._log_actor_filter.setFixedHeight(36)
        self._log_actor_filter.setFixedWidth(120)
        self._log_actor_filter.setStyleSheet(f"""
            QComboBox {{
                border: 1.5px solid {C_BORDER}; border-radius: 6px;
                padding: 4px 10px; font-size: 12px;
                color: {C_DARK}; background: {C_BG};
            }}
            QComboBox:focus {{ border-color: {C_MID}; }}
            QComboBox::drop-down {{ border: none; width: 20px; }}
            QComboBox QAbstractItemView {{
                background: {C_WHITE}; border: 1px solid {C_BORDER};
                selection-background-color: {C_BG}; color: {C_DARK};
            }}
        """)
        self._log_actor_filter.currentIndexChanged.connect(self._filter_activity_logs)

        # Date range filters
        date_lbl_style = f"color: {C_MID}; font-size: 12px; font-weight: bold;"
        self._log_date_from = QDateEdit(calendarPopup=True)
        self._log_date_from.setDate(QDate.currentDate().addDays(-30))
        self._log_date_from.setFixedHeight(36)
        self._log_date_from.setFixedWidth(120)
        self._log_date_from.setStyleSheet(f"""
            QDateEdit {{
                border: 1.5px solid {C_BORDER}; border-radius: 6px;
                padding: 4px 8px; font-size: 12px; color: {C_DARK}; background: {C_BG};
            }}
            QDateEdit:focus {{ border-color: {C_MID}; }}
            QDateEdit::drop-down {{ width: 20px; border: none; }}
        """)
        self._log_date_from.dateChanged.connect(self._filter_activity_logs)

        self._log_date_to = QDateEdit(calendarPopup=True)
        self._log_date_to.setDate(QDate.currentDate())
        self._log_date_to.setFixedHeight(36)
        self._log_date_to.setFixedWidth(120)
        self._log_date_to.setStyleSheet(self._log_date_from.styleSheet())
        self._log_date_to.dateChanged.connect(self._filter_activity_logs)

        reset_btn = QPushButton("Reset")
        reset_btn.setFixedHeight(36)
        reset_btn.setFixedWidth(80)
        reset_btn.setStyleSheet(_BTN_GHOST)
        reset_btn.clicked.connect(self._reset_log_filters)

        export_btn = _make_export_btn(self._export_activity_log_csv)

        hl.addWidget(title)
        hl.addWidget(lock_badge)
        hl.addStretch()
        hl.addWidget(self._log_search)
        hl.addWidget(self._log_actor_filter)
        hl.addWidget(QLabel("From:", styleSheet=date_lbl_style))
        hl.addWidget(self._log_date_from)
        hl.addWidget(QLabel("To:", styleSheet=date_lbl_style))
        hl.addWidget(self._log_date_to)
        hl.addWidget(reset_btn)
        hl.addWidget(export_btn)
        outer_lay.addWidget(header)

        # Table
        self.activity_log_table = QTableWidget()
        self.activity_log_table.setColumnCount(5)
        self.activity_log_table.setHorizontalHeaderLabels(
            ["#", "Date & Time", "Actor", "Action", "Details"]
        )
        hdr = self.activity_log_table.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.Stretch)
        hdr.setSectionResizeMode(0, QHeaderView.Fixed)
        hdr.setSectionResizeMode(1, QHeaderView.Fixed)
        hdr.setSectionResizeMode(2, QHeaderView.Fixed)
        hdr.setSectionResizeMode(3, QHeaderView.Fixed)
        self.activity_log_table.setColumnWidth(0, 60)
        self.activity_log_table.setColumnWidth(1, 160)
        self.activity_log_table.setColumnWidth(2, 100)
        self.activity_log_table.setColumnWidth(3, 180)
        self.activity_log_table.setAlternatingRowColors(True)
        self.activity_log_table.setStyleSheet(ACTIVE_TABLE_STYLE)
        self.activity_log_table.verticalHeader().setVisible(False)
        self.activity_log_table.setSortingEnabled(False)
        self.activity_log_table.setSelectionMode(QTableWidget.NoSelection)
        self.activity_log_table.setFocusPolicy(Qt.NoFocus)
        self.activity_log_table.setEditTriggers(QTableWidget.NoEditTriggers)

        outer_lay.addWidget(self.activity_log_table, 1)
        return outer

    def load_activity_logs(self):
        try:
            conn = get_db_connection()
            cur  = conn.cursor()
            # Auto-create table if it doesn't exist
            cur.execute("""
                CREATE TABLE IF NOT EXISTS activity_logs (
                    id        INT AUTO_INCREMENT PRIMARY KEY,
                    actor     VARCHAR(100) NOT NULL DEFAULT 'Admin',
                    action    VARCHAR(255) NOT NULL,
                    details   TEXT,
                    logged_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
            cur.execute(
                "SELECT id, logged_at, actor, action, details "
                "FROM activity_logs ORDER BY logged_at DESC"
            )
            self._all_log_rows = cur.fetchall()
            cur.close(); conn.close()
            self._render_activity_logs(self._all_log_rows)
        except Exception as e:
            print(f"load_activity_logs: {e}")

    def _render_activity_logs(self, rows):
        ACTION_COLORS = {
            "Login":               ("#065F46", "#ECFDF5"),
            "Logout":              ("#1E40AF", "#EFF6FF"),
            "Add Service":         ("#065F46", "#ECFDF5"),
            "Edit Service":        ("#1D4ED8", "#EFF6FF"),
            "Archive Service":     ("#92400E", "#FFFBEB"),
            "Restore Service":     ("#065F46", "#ECFDF5"),
            "Delete Service":      ("#991B1B", "#FEF2F2"),
            "Archive Transaction": ("#92400E", "#FFFBEB"),
            "Restore Transaction": ("#065F46", "#ECFDF5"),
            "Delete Transaction":  ("#991B1B", "#FEF2F2"),
            "POS Transaction":     ("#5B21B6", "#F5F3FF"),
            "Add Variant":         ("#065F46", "#ECFDF5"),
            "Edit Variant":        ("#1D4ED8", "#EFF6FF"),
            "Delete Variant":      ("#991B1B", "#FEF2F2"),
            "Add Stock":           ("#0F766E", "#F0FDFA"),
            "Update Ticket Status": ("#5B21B6", "#F5F3FF"),
            "Archive Ticket":      ("#92400E", "#FFFBEB"),
            "Restore Ticket":      ("#065F46", "#ECFDF5"),
            "Delete Ticket":       ("#991B1B", "#FEF2F2"),
            "Trash Restore":       ("#065F46", "#ECFDF5"),
            "Trash Delete Forever": ("#991B1B", "#FEF2F2"),
            "Transaction":         ("#5B21B6", "#F5F3FF"),
            "Reprint Transaction":  ("#0F766E", "#F0FDFA"),
            "Reprint Processed":   ("#0F766E", "#F0FDFA"),
            "Load Order":          ("#1D4ED8", "#EFF6FF"),
            "Load Reprint Order":  ("#0F766E", "#F0FDFA"),
            "Clear Order":         ("#991B1B", "#FEF2F2"),
            "Ticket Submitted":    ("#5B21B6", "#F5F3FF"),
            "Reprint Ticket Submitted": ("#0F766E", "#F0FDFA"),
        }
        table = self.activity_log_table
        table.setRowCount(len(rows))
        for ri, row in enumerate(rows):
            log_id, logged_at, actor, action, details = row
            table.setRowHeight(ri, 46)

            # ID
            id_item = QTableWidgetItem(str(log_id))
            id_item.setFlags(id_item.flags() & ~Qt.ItemIsEditable)
            id_item.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            id_item.setForeground(__import__('PyQt5.QtGui', fromlist=['QColor']).QColor(C_MID))
            table.setItem(ri, 0, id_item)

            # Date & Time
            try:
                dt_str = _dt.strptime(str(logged_at)[:19], "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d  %H:%M:%S")
            except Exception:
                dt_str = str(logged_at)[:19]
            _set_table_item(table, ri, 1, dt_str)

            # Actor
            _set_table_item(table, ri, 2, str(actor))

            # Action badge
            fg, bg = ACTION_COLORS.get(action, (C_DARK, C_BG))
            action_lbl = QLabel(str(action))
            action_lbl.setAlignment(Qt.AlignCenter)
            action_lbl.setStyleSheet(f"""
                QLabel {{
                    background-color: {bg}; color: {fg};
                    border-radius: 8px; padding: 3px 10px;
                    font-size: 11px; font-weight: bold;
                }}
            """)
            cell_w = QWidget()
            cell_l = QHBoxLayout(cell_w)
            cell_l.setContentsMargins(6, 4, 6, 4)
            cell_l.addWidget(action_lbl)
            table.setCellWidget(ri, 3, cell_w)

            # Details
            _set_table_item(table, ri, 4, str(details) if details else "—")

    def _filter_activity_logs(self, *_):
        text  = self._log_search.text().strip().lower()
        actor = self._log_actor_filter.currentText()
        d_from = self._log_date_from.date()
        d_to   = self._log_date_to.date()

        filtered = []
        for r in self._all_log_rows:
            log_id, logged_at, log_actor, action, details = r

            # Actor filter
            if actor != "All Actors" and str(log_actor).strip().lower() != actor.lower():
                continue

            # Date range filter
            try:
                log_date = _dt.strptime(str(logged_at)[:10], "%Y-%m-%d")
                log_qdate = QDate(log_date.year, log_date.month, log_date.day)
                if log_qdate < d_from or log_qdate > d_to:
                    continue
            except Exception:
                pass

            # Text search
            if text:
                if not (text in str(log_id).lower()
                        or text in str(logged_at).lower()
                        or text in str(log_actor).lower()
                        or text in str(action).lower()
                        or text in str(details or "").lower()):
                    continue

            filtered.append(r)

        self._render_activity_logs(filtered)

    def _reset_log_filters(self):
        self._log_search.clear()
        self._log_actor_filter.setCurrentIndex(0)
        self._log_date_from.setDate(QDate.currentDate().addDays(-30))
        self._log_date_to.setDate(QDate.currentDate())
        self._render_activity_logs(self._all_log_rows)

    def _export_activity_log_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Activity Log", "activity_log.csv", "CSV Files (*.csv)"
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(["ID", "Date & Time", "Actor", "Action", "Details"])
                for row in getattr(self, "_all_log_rows", []):
                    writer.writerow(row)
            QMessageBox.information(self, "Export Successful",
                f"✅  Exported {len(self._all_log_rows)} log(s) to:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))


# ==============================================================
#  ENTRY POINT
# ==============================================================
def main():
    app = QApplication(sys.argv)
    from admin_login import LoginWindow
    window = LoginWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()