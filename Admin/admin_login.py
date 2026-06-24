# =============================================================
# FILE: admin_login.py
# Admin Login Window for TrackMyPrint — connected to printdb
# =============================================================

import sys
import os
import pymysql

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QFrame, QMessageBox, QCheckBox,
    QDialog, QStackedWidget, QComboBox)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QPixmap
from admin_dashboard import AdminDashboard


# =============================================================
# DB CONFIG
# =============================================================
DB_CONFIG = {
    "host":     "localhost",
    "user":     "root",
    "password": "",
    "database": "printdb",
}

# =============================================================
# SECRET MASTER PIN  ← change this to whatever you want
# =============================================================
MASTER_PIN = "107956110051"


# =============================================================
# HELPER — verify credentials
# =============================================================
def authenticate_user(username: str, password: str) -> bool:
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT password_hash, role FROM users WHERE username = %s LIMIT 1",
            (username,)
        )
        result = cursor.fetchone()
        cursor.close()
        conn.close()

        if not result:
            return False
        stored_password, role = result
        if role != "admin":
            return False
        return password == stored_password

    except pymysql.Error as e:
        QMessageBox.critical(None, "Database Error",
            f"Could not connect to the database:\n{str(e)}")
        return False
    except Exception as e:
        QMessageBox.critical(None, "Error", f"Unexpected error:\n{str(e)}")
        return False


# =============================================================
# HELPER — fetch password from DB by username
# =============================================================
def get_admin_password(username: str):
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cur = conn.cursor()
        cur.execute(
            "SELECT password_hash, role FROM users WHERE username = %s LIMIT 1",
            (username,)
        )
        row = cur.fetchone()
        cur.close(); conn.close()

        if not row:
            return "No account found with that username.", False
        if row[1] != "admin":
            return "That account does not have admin access.", False
        return row[0], True

    except Exception as e:
        return f"Database error:\n{str(e)}", False


# =============================================================
# HELPER — fetch all admin usernames from DB
# =============================================================
def get_admin_usernames():
    """Return (list_of_usernames, error_message_or_None)."""
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cur = conn.cursor()
        cur.execute(
            "SELECT username FROM users WHERE role = 'admin' ORDER BY username"
        )
        rows = cur.fetchall()
        cur.close(); conn.close()
        usernames = [r[0] for r in rows]
        return usernames, None

    except Exception as e:
        return [], f"Database error:\n{str(e)}"


# =============================================================
# HELPER — update admin username in DB
# =============================================================
def update_admin_username(old_username: str, new_username: str):
    """Return (True, None) on success, (False, error_msg) on failure."""
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cur = conn.cursor()
        # Check new username does not already exist
        cur.execute("SELECT COUNT(*) FROM users WHERE username = %s", (new_username,))
        if cur.fetchone()[0] > 0:
            cur.close(); conn.close()
            return False, f"Username '{new_username}' is already taken."
        cur.execute(
            "UPDATE users SET username = %s WHERE username = %s AND role = 'admin'",
            (new_username, old_username)
        )
        affected = cur.rowcount
        conn.commit()
        cur.close(); conn.close()
        if affected == 0:
            return False, f"No admin account found with username '{old_username}'."
        return True, None
    except Exception as e:
        return False, f"Database error:\n{str(e)}"


# =============================================================
# HELPER — update admin password in DB
# =============================================================
def update_admin_password(username: str, new_password: str):
    """Return (True, None) on success, (False, error_msg) on failure."""
    try:
        if not new_password:
            return False, "New password cannot be empty."
        conn = pymysql.connect(**DB_CONFIG)
        cur = conn.cursor()
        cur.execute(
            "UPDATE users SET password_hash = %s "
            "WHERE username = %s AND role = 'admin'",
            (new_password, username)
        )
        affected = cur.rowcount
        conn.commit()
        cur.close(); conn.close()
        if affected == 0:
            return False, f"No admin account found with username '{username}'."
        return True, None
    except Exception as e:
        return False, f"Database error:\n{str(e)}"


# =============================================================
# CLASS: ForgotPasswordDialog
#   Page 0 — enter username
#   Page 1 — enter master PIN (max 3 attempts, then locked)
#   Page 2 — choose action: Reveal or Change
#   Page 3 — reveal password
#   Page 4 — change password form
#   Page 5 — success / confirmation
# =============================================================
class ForgotPasswordDialog(QDialog):
    MAX_ATTEMPTS = 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Password Recovery")
        self.setFixedSize(480, 460)
        self.setWindowFlags(Qt.Dialog | Qt.WindowCloseButtonHint)
        self._username      = ""
        self._found_password = ""
        self._pin_attempts  = 0
        self._build_ui()
        self._apply_styles()

    # ----------------------------------------------------------
    # UI scaffold
    # ----------------------------------------------------------
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        accent = QFrame()
        accent.setFixedHeight(5)
        accent.setStyleSheet(
            "background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "stop:0 #00b09b, stop:1 #2c5364);")
        root.addWidget(accent)

        self._header_bar = QFrame()
        self._header_bar.setStyleSheet(
            "QFrame { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "stop:0 #0f2027, stop:1 #2c5364); }")
        self._header_bar.setFixedHeight(54)
        hl = QHBoxLayout(self._header_bar)
        hl.setContentsMargins(20, 0, 20, 0)
        self._header_title = QLabel("Password Recovery")
        self._header_title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        self._header_title.setStyleSheet("color: #ffffff;")
        self._step_lbl = QLabel("Step 1 of 3")
        self._step_lbl.setStyleSheet(
            "color: rgba(255,255,255,0.55); font-size: 10px;")
        self._step_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        hl.addWidget(self._header_title)
        hl.addStretch()
        hl.addWidget(self._step_lbl)
        root.addWidget(self._header_bar)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._page_username())  # 0
        self.stack.addWidget(self._page_pin())       # 1
        self.stack.addWidget(self._page_choose())    # 2
        self.stack.addWidget(self._page_reveal())    # 3
        self.stack.addWidget(self._page_change())    # 4
        self.stack.addWidget(self._page_success())   # 5
        root.addWidget(self.stack, 1)

    # ----------------------------------------------------------
    # Pages
    # ----------------------------------------------------------
    def _page_username(self):
        """Page 0 — enter username."""
        page = QWidget()
        page.setStyleSheet("background-color: #f0f4f8;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(44, 30, 44, 30)
        lay.setSpacing(10)

        icon = QLabel("\U0001f464")
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet("font-size: 32px; background: transparent;")

        info = QLabel("Enter the <b>admin username</b> to look up.")
        info.setAlignment(Qt.AlignCenter)
        info.setStyleSheet("color: #4a6080; font-size: 11px;")
        info.setWordWrap(True)

        lbl = QLabel("Username")
        lbl.setFont(QFont("Segoe UI", 10, QFont.Bold))
        lbl.setStyleSheet("color: #2c3e50;")

        self.fp_username = QLineEdit()
        self.fp_username.setPlaceholderText("Enter your username")
        self.fp_username.setMinimumHeight(44)
        self.fp_username.setObjectName("fp_field")
        self.fp_username.returnPressed.connect(self._step0_next)

        self.fp_err0 = QLabel("")
        self.fp_err0.setObjectName("fp_error")
        self.fp_err0.setWordWrap(True)
        self.fp_err0.hide()

        next_btn = QPushButton("Next  \u2192")
        next_btn.setMinimumHeight(46)
        next_btn.setFont(QFont("Segoe UI", 11, QFont.Bold))
        next_btn.setCursor(Qt.PointingHandCursor)
        next_btn.setObjectName("primary_btn")
        next_btn.clicked.connect(self._step0_next)

        lay.addWidget(icon)
        lay.addWidget(info)
        lay.addSpacing(6)
        lay.addWidget(lbl)
        lay.addWidget(self.fp_username)
        lay.addWidget(self.fp_err0)
        lay.addStretch()
        lay.addWidget(next_btn)
        return page

    def _page_pin(self):
        """Page 1 — master PIN with 3-attempt lockout."""
        page = QWidget()
        page.setStyleSheet("background-color: #f0f4f8;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(44, 30, 44, 30)
        lay.setSpacing(10)

        lock_icon = QLabel("\U0001f512")
        lock_icon.setAlignment(Qt.AlignCenter)
        lock_icon.setStyleSheet("font-size: 32px; background: transparent;")

        info = QLabel("Enter the <b>master PIN</b> to verify your identity.<br>"
                      "<span style='color:#e74c3c;'>You have 3 attempts before the dialog is locked.</span>")
        info.setAlignment(Qt.AlignCenter)
        info.setStyleSheet("color: #4a6080; font-size: 11px;")
        info.setWordWrap(True)

        lbl = QLabel("Master PIN")
        lbl.setFont(QFont("Segoe UI", 10, QFont.Bold))
        lbl.setStyleSheet("color: #2c3e50;")

        self.fp_pin = QLineEdit()
        self.fp_pin.setPlaceholderText("Enter master PIN")
        self.fp_pin.setEchoMode(QLineEdit.Password)
        self.fp_pin.setMinimumHeight(44)
        self.fp_pin.setObjectName("fp_field")
        self.fp_pin.returnPressed.connect(self._step1_next)

        row_show = QHBoxLayout()
        self._show_pin_cb = QCheckBox("Show PIN")
        self._show_pin_cb.setStyleSheet("color: #7f8c8d; font-size: 11px;")
        self._show_pin_cb.toggled.connect(
            lambda c: self.fp_pin.setEchoMode(
                QLineEdit.Normal if c else QLineEdit.Password))
        self._attempts_lbl = QLabel("")
        self._attempts_lbl.setStyleSheet(
            "color: #e74c3c; font-size: 11px; font-weight: bold;")
        row_show.addWidget(self._show_pin_cb)
        row_show.addStretch()
        row_show.addWidget(self._attempts_lbl)

        self.fp_err1 = QLabel("")
        self.fp_err1.setObjectName("fp_error")
        self.fp_err1.setWordWrap(True)
        self.fp_err1.hide()

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        back_btn = QPushButton("\u2190 Back")
        back_btn.setMinimumHeight(46)
        back_btn.setFont(QFont("Segoe UI", 11, QFont.Bold))
        back_btn.setCursor(Qt.PointingHandCursor)
        back_btn.setObjectName("secondary_btn")
        back_btn.clicked.connect(self._go_back_to_username)

        self._verify_btn = QPushButton("Verify PIN  \u2192")
        self._verify_btn.setMinimumHeight(46)
        self._verify_btn.setFont(QFont("Segoe UI", 11, QFont.Bold))
        self._verify_btn.setCursor(Qt.PointingHandCursor)
        self._verify_btn.setObjectName("secondary_btn")
        self._verify_btn.clicked.connect(self._step1_next)

        btn_row.addWidget(back_btn)
        btn_row.addWidget(self._verify_btn)

        lay.addWidget(lock_icon)
        lay.addWidget(info)
        lay.addSpacing(6)
        lay.addWidget(lbl)
        lay.addWidget(self.fp_pin)
        lay.addLayout(row_show)
        lay.addWidget(self.fp_err1)
        lay.addStretch()
        lay.addLayout(btn_row)
        return page

    def _page_choose(self):
        """Page 2 — Reveal or Change action cards."""
        page = QWidget()
        page.setStyleSheet("background-color: #f0f4f8;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(44, 30, 44, 30)
        lay.setSpacing(14)

        heading = QLabel("What would you like to do?")
        heading.setFont(QFont("Segoe UI", 13, QFont.Bold))
        heading.setStyleSheet("color: #1a252f;")
        heading.setAlignment(Qt.AlignCenter)

        sub = QLabel("Choose an action below.")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("color: #7f8c8d; font-size: 11px;")

        # Reveal card
        reveal_card = QFrame()
        reveal_card.setObjectName("action_card")
        reveal_card.setCursor(Qt.PointingHandCursor)
        rc_lay = QHBoxLayout(reveal_card)
        rc_lay.setContentsMargins(18, 16, 18, 16)
        rc_icon = QLabel("\U0001f441")
        rc_icon.setStyleSheet("font-size: 26px; background: transparent;")
        rc_icon.setFixedWidth(44)
        rc_text = QVBoxLayout()
        rc_title = QLabel("Reveal Password")
        rc_title.setFont(QFont("Segoe UI", 11, QFont.Bold))
        rc_title.setStyleSheet("color: #0f2027; background: transparent;")
        rc_sub = QLabel("View the current password for this account.")
        rc_sub.setStyleSheet("color: #4a6080; font-size: 10px; background: transparent;")
        rc_text.addWidget(rc_title)
        rc_text.addWidget(rc_sub)
        rc_arrow = QLabel("\u203a")
        rc_arrow.setStyleSheet("font-size: 22px; color: #2c5364; background: transparent;")
        rc_lay.addWidget(rc_icon)
        rc_lay.addLayout(rc_text, 1)
        rc_lay.addWidget(rc_arrow)
        reveal_card.mousePressEvent = lambda e: self._go_reveal()

        # Change card
        change_card = QFrame()
        change_card.setObjectName("action_card")
        change_card.setCursor(Qt.PointingHandCursor)
        cc_lay = QHBoxLayout(change_card)
        cc_lay.setContentsMargins(18, 16, 18, 16)
        cc_icon = QLabel("\U0001f511")
        cc_icon.setStyleSheet("font-size: 26px; background: transparent;")
        cc_icon.setFixedWidth(44)
        cc_text = QVBoxLayout()
        cc_title = QLabel("Change Password")
        cc_title.setFont(QFont("Segoe UI", 11, QFont.Bold))
        cc_title.setStyleSheet("color: #0f2027; background: transparent;")
        cc_sub = QLabel("Set a new password for this admin account.")
        cc_sub.setStyleSheet("color: #4a6080; font-size: 10px; background: transparent;")
        cc_text.addWidget(cc_title)
        cc_text.addWidget(cc_sub)
        cc_arrow = QLabel("\u203a")
        cc_arrow.setStyleSheet("font-size: 22px; color: #2c5364; background: transparent;")
        cc_lay.addWidget(cc_icon)
        cc_lay.addLayout(cc_text, 1)
        cc_lay.addWidget(cc_arrow)
        change_card.mousePressEvent = lambda e: self._go_change()

        lay.addWidget(heading)
        lay.addWidget(sub)
        lay.addSpacing(4)
        lay.addWidget(reveal_card)
        lay.addWidget(change_card)
        lay.addStretch()
        return page

    def _page_reveal(self):
        """Page 3 — Show current password (masked, then toggle)."""
        page = QWidget()
        page.setStyleSheet("background-color: #f0f4f8;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(44, 26, 44, 26)
        lay.setSpacing(10)

        success_lbl = QLabel("\u2705  Identity verified — password retrieved")
        success_lbl.setObjectName("success_banner")
        success_lbl.setAlignment(Qt.AlignCenter)
        success_lbl.setWordWrap(True)

        self._reveal_acct_lbl = QLabel("")
        self._reveal_acct_lbl.setStyleSheet(
            "color: #2c5364; font-size: 12px; font-weight: bold;"
            "background: transparent;")

        pass_lbl = QLabel("Password")
        pass_lbl.setFont(QFont("Segoe UI", 10, QFont.Bold))
        pass_lbl.setStyleSheet("color: #2c3e50;")

        self.revealed_pass = QLineEdit()
        self.revealed_pass.setReadOnly(True)
        self.revealed_pass.setMinimumHeight(48)
        self.revealed_pass.setObjectName("reveal_field")
        self.revealed_pass.setEchoMode(QLineEdit.Password)

        show_row = QHBoxLayout()
        self._show_revealed_cb = QCheckBox("Show password")
        self._show_revealed_cb.setStyleSheet("color: #7f8c8d; font-size: 11px;")
        self._show_revealed_cb.toggled.connect(
            lambda c: self.revealed_pass.setEchoMode(
                QLineEdit.Normal if c else QLineEdit.Password))
        self.copy_btn = QPushButton("Copy")
        self.copy_btn.setObjectName("copy_btn")
        self.copy_btn.setFixedHeight(32)
        self.copy_btn.setCursor(Qt.PointingHandCursor)
        self.copy_btn.clicked.connect(self._copy_password)
        show_row.addWidget(self._show_revealed_cb)
        show_row.addStretch()
        show_row.addWidget(self.copy_btn)

        btn_row = QHBoxLayout()
        back3 = QPushButton("\u2190 Back")
        back3.setMinimumHeight(44)
        back3.setFont(QFont("Segoe UI", 10, QFont.Bold))
        back3.setCursor(Qt.PointingHandCursor)
        back3.setObjectName("secondary_btn")
        back3.clicked.connect(lambda: (
            self._set_header("Password Recovery", "Step 2 of 3"),
            self.stack.setCurrentIndex(2)
        ))
        close3 = QPushButton("Close")
        close3.setMinimumHeight(44)
        close3.setFont(QFont("Segoe UI", 10, QFont.Bold))
        close3.setCursor(Qt.PointingHandCursor)
        close3.setObjectName("secondary_btn")
        close3.clicked.connect(self.accept)
        btn_row.addWidget(back3)
        btn_row.addWidget(close3)

        lay.addWidget(success_lbl)
        lay.addSpacing(4)
        lay.addWidget(self._reveal_acct_lbl)
        lay.addWidget(pass_lbl)
        lay.addWidget(self.revealed_pass)
        lay.addLayout(show_row)
        lay.addStretch()
        lay.addLayout(btn_row)
        return page

    def _page_change(self):
        """Page 4 — Change password form."""
        page = QWidget()
        page.setStyleSheet("background-color: #f0f4f8;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(44, 22, 44, 22)
        lay.setSpacing(10)

        self._change_acct_lbl = QLabel("")
        self._change_acct_lbl.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self._change_acct_lbl.setStyleSheet("color: #1a252f;")

        new_lbl = QLabel("New password")
        new_lbl.setFont(QFont("Segoe UI", 10, QFont.Bold))
        new_lbl.setStyleSheet("color: #2c3e50;")

        self.new_pass_input = QLineEdit()
        self.new_pass_input.setPlaceholderText("Enter new password")
        self.new_pass_input.setEchoMode(QLineEdit.Password)
        self.new_pass_input.setMinimumHeight(44)
        self.new_pass_input.setObjectName("fp_field")

        show_new = QCheckBox("Show new password")
        show_new.setStyleSheet("color: #7f8c8d; font-size: 11px;")
        show_new.toggled.connect(
            lambda c: self.new_pass_input.setEchoMode(
                QLineEdit.Normal if c else QLineEdit.Password))

        confirm_lbl = QLabel("Confirm new password")
        confirm_lbl.setFont(QFont("Segoe UI", 10, QFont.Bold))
        confirm_lbl.setStyleSheet("color: #2c3e50;")

        self.confirm_pass_input = QLineEdit()
        self.confirm_pass_input.setPlaceholderText("Re-enter new password")
        self.confirm_pass_input.setEchoMode(QLineEdit.Password)
        self.confirm_pass_input.setMinimumHeight(44)
        self.confirm_pass_input.setObjectName("fp_field")
        self.confirm_pass_input.returnPressed.connect(self._do_change_password)

        self.change_pass_err = QLabel("")
        self.change_pass_err.setObjectName("fp_error")
        self.change_pass_err.setWordWrap(True)
        self.change_pass_err.hide()

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        back4 = QPushButton("\u2190 Back")
        back4.setMinimumHeight(44)
        back4.setFont(QFont("Segoe UI", 10, QFont.Bold))
        back4.setCursor(Qt.PointingHandCursor)
        back4.setObjectName("secondary_btn")
        back4.clicked.connect(lambda: (
            self._set_header("Password Recovery", "Step 2 of 3"),
            self.stack.setCurrentIndex(2)
        ))
        save_btn = QPushButton("Save Password  \u2713")
        save_btn.setMinimumHeight(44)
        save_btn.setFont(QFont("Segoe UI", 10, QFont.Bold))
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.setObjectName("secondary_btn")
        save_btn.clicked.connect(self._do_change_password)
        btn_row.addWidget(back4)
        btn_row.addWidget(save_btn)

        lay.addWidget(self._change_acct_lbl)
        lay.addSpacing(4)
        lay.addWidget(new_lbl)
        lay.addWidget(self.new_pass_input)
        lay.addWidget(show_new)
        lay.addWidget(confirm_lbl)
        lay.addWidget(self.confirm_pass_input)
        lay.addWidget(self.change_pass_err)
        lay.addStretch()
        lay.addLayout(btn_row)
        return page

    def _page_success(self):
        """Page 5 — Success after password change."""
        page = QWidget()
        page.setStyleSheet("background-color: #f0f4f8;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(44, 40, 44, 40)
        lay.setSpacing(14)
        lay.setAlignment(Qt.AlignCenter)

        icon = QLabel("\u2705")
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet("font-size: 48px; background: transparent;")

        self.pw_success_msg = QLabel("Password changed successfully!")
        self.pw_success_msg.setAlignment(Qt.AlignCenter)
        self.pw_success_msg.setFont(QFont("Segoe UI", 13, QFont.Bold))
        self.pw_success_msg.setStyleSheet("color: #1e8449;")
        self.pw_success_msg.setWordWrap(True)

        self.pw_success_detail = QLabel("")
        self.pw_success_detail.setAlignment(Qt.AlignCenter)
        self.pw_success_detail.setStyleSheet(
            "color: #4a6080; font-size: 11px;"
            "background: #eafaf1; border: 1px solid #a9dfbf;"
            "border-radius: 8px; padding: 10px 14px;")
        self.pw_success_detail.setWordWrap(True)

        done_btn = QPushButton("Done")
        done_btn.setMinimumHeight(46)
        done_btn.setFont(QFont("Segoe UI", 11, QFont.Bold))
        done_btn.setCursor(Qt.PointingHandCursor)
        done_btn.setObjectName("secondary_btn")
        done_btn.clicked.connect(self.accept)

        lay.addWidget(icon)
        lay.addWidget(self.pw_success_msg)
        lay.addWidget(self.pw_success_detail)
        lay.addStretch()
        lay.addWidget(done_btn)
        return page

    # ----------------------------------------------------------
    # Navigation helpers
    # ----------------------------------------------------------
    def _set_header(self, title, step):
        self._header_title.setText(title)
        self._step_lbl.setText(step)

    def _go_reveal(self):
        self._set_header("Reveal Password", "Step 3 of 3")
        self._reveal_acct_lbl.setText(f"  \U0001f464  {self._username}")
        self.revealed_pass.setText(self._found_password)
        self.revealed_pass.setEchoMode(QLineEdit.Password)
        self._show_revealed_cb.setChecked(False)
        self.stack.setCurrentIndex(3)

    def _go_change(self):
        self._set_header("Change Password", "Step 3 of 3")
        self._change_acct_lbl.setText(f"Change password for:  \U0001f464  {self._username}")
        self.new_pass_input.clear()
        self.confirm_pass_input.clear()
        self.change_pass_err.hide()
        self.stack.setCurrentIndex(4)

    # ----------------------------------------------------------
    # Logic
    # ----------------------------------------------------------
    def _go_back_to_username(self):
        self.fp_pin.clear()
        self.fp_err1.hide()
        self._show_pin_cb.setChecked(False)
        self._set_header("Password Recovery", "Step 1 of 3")
        self.stack.setCurrentIndex(0)

    def _step0_next(self):
        username = self.fp_username.text().strip()
        if not username:
            self._show_err(self.fp_err0, "Please enter your username.")
            return
        password, ok = get_admin_password(username)
        if not ok:
            self._show_err(self.fp_err0, password)
            return
        self._username       = username
        self._found_password = password
        self.fp_pin.clear()
        self.fp_err1.hide()
        self._show_pin_cb.setChecked(False)
        self._set_header("Password Recovery", "Step 2 of 3")
        self.stack.setCurrentIndex(1)
        self.fp_pin.setFocus()

    def _step1_next(self):
        if self._pin_attempts >= self.MAX_ATTEMPTS:
            return
        pin = self.fp_pin.text().strip()
        if not pin:
            self._show_err(self.fp_err1, "Please enter the master PIN.")
            return
        if pin != MASTER_PIN:
            self._pin_attempts += 1
            remaining = self.MAX_ATTEMPTS - self._pin_attempts
            if remaining <= 0:
                self._show_err(
                    self.fp_err1,
                    "\u26d4  Too many incorrect attempts. This dialog is locked.")
                self.fp_pin.setDisabled(True)
                self._show_pin_cb.setDisabled(True)
                self._verify_btn.setDisabled(True)
                self._attempts_lbl.setText("LOCKED")
            else:
                self._show_err(
                    self.fp_err1,
                    f"Incorrect PIN. {remaining} attempt(s) remaining.")
                self._attempts_lbl.setText(
                    f"{remaining} attempt{'s' if remaining != 1 else ''} left")
                self.fp_pin.clear()
                self.fp_pin.setFocus()
            return
        # PIN correct
        self._set_header("Password Recovery", "Step 2 of 3")
        self.stack.setCurrentIndex(2)

    def _do_change_password(self):
        new  = self.new_pass_input.text()
        conf = self.confirm_pass_input.text()
        if not new:
            self._show_err(self.change_pass_err, "New password cannot be empty.")
            return
        if len(new) < 6:
            self._show_err(self.change_pass_err,
                           "Password must be at least 6 characters.")
            return
        if new != conf:
            self._show_err(self.change_pass_err,
                           "Passwords do not match. Please re-enter.")
            self.confirm_pass_input.clear()
            self.confirm_pass_input.setFocus()
            return
        if new == self._found_password:
            self._show_err(self.change_pass_err,
                           "New password is the same as the current one.")
            return
        ok, err = update_admin_password(self._username, new)
        if not ok:
            self._show_err(self.change_pass_err, err)
            return
        self._found_password = new
        self.pw_success_detail.setText(
            f"Password updated for account:\n  \U0001f464  {self._username}")
        self._set_header("Success", "Done")
        self.stack.setCurrentIndex(5)

    def _copy_password(self):
        QApplication.clipboard().setText(self._found_password)
        self.copy_btn.setText("Copied!")
        QTimer.singleShot(1500, lambda: self.copy_btn.setText("Copy"))

    @staticmethod
    def _show_err(label, msg):
        label.setText(msg)
        label.show()

    def _apply_styles(self):
        self.setStyleSheet("""
            QWidget { font-family: 'Segoe UI'; }
            QLineEdit#fp_field {
                border: 1.5px solid #d5dce4; border-radius: 8px;
                padding: 10px 14px; font-size: 13px;
                color: #2c3e50; background-color: #f9fafb; }
            QLineEdit#fp_field:focus {
                border: 2px solid #2c5364; background-color: #ffffff; }
            QLineEdit#reveal_field {
                border: 1.5px solid #a9dfbf; border-radius: 8px;
                padding: 10px 14px; font-size: 13px;
                color: #1e8449; font-weight: bold;
                background-color: #eafaf1; }
            QLabel#fp_error {
                color: #c0392b; background-color: #fdecea;
                border: 1px solid #f5c6cb; border-radius: 6px;
                padding: 8px 12px; font-size: 11px; }
            QLabel#success_banner {
                color: #1e8449; font-size: 12px; font-weight: bold;
                background: #eafaf1; border-radius: 8px; padding: 10px 14px;
                border: 1px solid #a9dfbf; }
            QPushButton#primary_btn {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #0f2027, stop:1 #2c5364);
                color: white; border: none; border-radius: 8px; }
            QPushButton#primary_btn:hover {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #1a3a4a, stop:1 #3a6b80); }
            QPushButton#primary_btn:disabled { background: #95a5a6; }
            QPushButton#secondary_btn {
                background-color: #e0e6ed; color: #4a6080;
                border: none; border-radius: 8px; }
            QPushButton#secondary_btn:hover { background-color: #c8d3dc; }
            QPushButton#copy_btn {
                background-color: #2c5364; color: white;
                border: none; border-radius: 6px;
                padding: 4px 16px; font-size: 11px; font-weight: bold; }
            QPushButton#copy_btn:hover { background-color: #0f2027; }
            QFrame#action_card {
                background-color: #ffffff;
                border: 1.5px solid #dde4ec;
                border-radius: 10px; }
            QFrame#action_card:hover {
                border: 2px solid #2c5364;
                background-color: #f4f8fb; }
        """)




# =============================================================
# CLASS: ForgotUsernameDialog
#   Page 0 — enter master PIN  (max 3 attempts, then locked)
#   Page 1 — choose action: Reveal or Change
#   Page 2 — reveal all admin usernames
#   Page 3 — change username form
#   Page 4 — success / confirmation
# =============================================================
class ForgotUsernameDialog(QDialog):
    MAX_ATTEMPTS = 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Username Recovery")
        self.setFixedSize(480, 440)
        self.setWindowFlags(Qt.Dialog | Qt.WindowCloseButtonHint)
        self._pin_attempts  = 0
        self._all_usernames = []
        self._build_ui()
        self._apply_styles()

    # ----------------------------------------------------------
    # UI scaffold
    # ----------------------------------------------------------
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Gradient accent bar
        accent = QFrame()
        accent.setFixedHeight(5)
        accent.setStyleSheet(
            "background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "stop:0 #00b09b, stop:1 #2c5364);")
        root.addWidget(accent)

        # Header bar with dynamic title
        self._header_bar = QFrame()
        self._header_bar.setStyleSheet(
            "QFrame { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "stop:0 #0f2027, stop:1 #2c5364); }")
        self._header_bar.setFixedHeight(54)
        hl = QHBoxLayout(self._header_bar)
        hl.setContentsMargins(20, 0, 20, 0)
        self._header_title = QLabel("Username Recovery")
        self._header_title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        self._header_title.setStyleSheet("color: #ffffff;")
        # Step indicator
        self._step_lbl = QLabel("Step 1 of 3")
        self._step_lbl.setStyleSheet(
            "color: rgba(255,255,255,0.55); font-size: 10px;")
        self._step_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        hl.addWidget(self._header_title)
        hl.addStretch()
        hl.addWidget(self._step_lbl)
        root.addWidget(self._header_bar)

        # Pages
        self.stack = QStackedWidget()
        self.stack.addWidget(self._page_pin())      # 0
        self.stack.addWidget(self._page_choose())   # 1
        self.stack.addWidget(self._page_reveal())   # 2
        self.stack.addWidget(self._page_change())   # 3
        self.stack.addWidget(self._page_success())  # 4
        root.addWidget(self.stack, 1)

    # ----------------------------------------------------------
    # Pages
    # ----------------------------------------------------------
    def _page_pin(self):
        """Page 0 — Master PIN entry with attempt counter."""
        page = QWidget()
        page.setStyleSheet("background-color: #f0f4f8;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(44, 30, 44, 30)
        lay.setSpacing(10)

        lock_icon = QLabel("\U0001f512")
        lock_icon.setAlignment(Qt.AlignCenter)
        lock_icon.setStyleSheet("font-size: 32px; background: transparent;")

        info = QLabel("Enter the <b>master PIN</b> to continue.<br>"
                      "<span style='color:#e74c3c;'>You have 3 attempts before the dialog is locked.</span>")
        info.setAlignment(Qt.AlignCenter)
        info.setStyleSheet("color: #4a6080; font-size: 11px;")
        info.setWordWrap(True)

        lbl = QLabel("Master PIN")
        lbl.setFont(QFont("Segoe UI", 10, QFont.Bold))
        lbl.setStyleSheet("color: #2c3e50;")

        self.fu_pin = QLineEdit()
        self.fu_pin.setPlaceholderText("Enter master PIN")
        self.fu_pin.setEchoMode(QLineEdit.Password)
        self.fu_pin.setMinimumHeight(44)
        self.fu_pin.setObjectName("fp_field")
        self.fu_pin.returnPressed.connect(self._verify_pin)

        row_show = QHBoxLayout()
        self._show_pin_cb = QCheckBox("Show PIN")
        self._show_pin_cb.setStyleSheet("color: #7f8c8d; font-size: 11px;")
        self._show_pin_cb.toggled.connect(
            lambda c: self.fu_pin.setEchoMode(
                QLineEdit.Normal if c else QLineEdit.Password))
        self._attempts_lbl = QLabel("")
        self._attempts_lbl.setStyleSheet(
            "color: #e74c3c; font-size: 11px; font-weight: bold;")
        row_show.addWidget(self._show_pin_cb)
        row_show.addStretch()
        row_show.addWidget(self._attempts_lbl)

        self.fu_err = QLabel("")
        self.fu_err.setObjectName("fp_error")
        self.fu_err.setWordWrap(True)
        self.fu_err.hide()

        self._verify_btn = QPushButton("Verify PIN  \u2192")
        self._verify_btn.setMinimumHeight(46)
        self._verify_btn.setFont(QFont("Segoe UI", 11, QFont.Bold))
        self._verify_btn.setCursor(Qt.PointingHandCursor)
        self._verify_btn.setObjectName("secondary_btn")
        self._verify_btn.clicked.connect(self._verify_pin)

        lay.addWidget(lock_icon)
        lay.addWidget(info)
        lay.addSpacing(6)
        lay.addWidget(lbl)
        lay.addWidget(self.fu_pin)
        lay.addLayout(row_show)
        lay.addWidget(self.fu_err)
        lay.addStretch()
        lay.addWidget(self._verify_btn)
        return page

    def _page_choose(self):
        """Page 1 — Reveal or Change action cards."""
        page = QWidget()
        page.setStyleSheet("background-color: #f0f4f8;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(44, 30, 44, 30)
        lay.setSpacing(14)

        heading = QLabel("What would you like to do?")
        heading.setFont(QFont("Segoe UI", 13, QFont.Bold))
        heading.setStyleSheet("color: #1a252f;")
        heading.setAlignment(Qt.AlignCenter)

        sub = QLabel("Choose an action below.")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("color: #7f8c8d; font-size: 11px;")

        # ---- Reveal card ----
        reveal_card = QFrame()
        reveal_card.setObjectName("action_card")
        reveal_card.setCursor(Qt.PointingHandCursor)
        rc_lay = QHBoxLayout(reveal_card)
        rc_lay.setContentsMargins(18, 16, 18, 16)

        rc_icon = QLabel("\U0001f441")
        rc_icon.setStyleSheet("font-size: 26px; background: transparent;")
        rc_icon.setFixedWidth(44)

        rc_text_lay = QVBoxLayout()
        rc_title = QLabel("Reveal Username")
        rc_title.setFont(QFont("Segoe UI", 11, QFont.Bold))
        rc_title.setStyleSheet("color: #0f2027; background: transparent;")
        rc_sub = QLabel("View all registered admin usernames.")
        rc_sub.setStyleSheet("color: #4a6080; font-size: 10px; background: transparent;")
        rc_text_lay.addWidget(rc_title)
        rc_text_lay.addWidget(rc_sub)

        rc_arrow = QLabel("\u203a")
        rc_arrow.setStyleSheet(
            "font-size: 22px; color: #2c5364; background: transparent;")

        rc_lay.addWidget(rc_icon)
        rc_lay.addLayout(rc_text_lay, 1)
        rc_lay.addWidget(rc_arrow)

        reveal_btn = QPushButton()
        reveal_btn.setFixedSize(0, 0)   # invisible; card handles click
        reveal_card.mousePressEvent = lambda e: self._go_reveal()

        # ---- Change card ----
        change_card = QFrame()
        change_card.setObjectName("action_card")
        change_card.setCursor(Qt.PointingHandCursor)
        cc_lay = QHBoxLayout(change_card)
        cc_lay.setContentsMargins(18, 16, 18, 16)

        cc_icon = QLabel("\u270f")
        cc_icon.setStyleSheet("font-size: 26px; background: transparent;")
        cc_icon.setFixedWidth(44)

        cc_text_lay = QVBoxLayout()
        cc_title = QLabel("Change Username")
        cc_title.setFont(QFont("Segoe UI", 11, QFont.Bold))
        cc_title.setStyleSheet("color: #0f2027; background: transparent;")
        cc_sub = QLabel("Update an admin account's username.")
        cc_sub.setStyleSheet("color: #4a6080; font-size: 10px; background: transparent;")
        cc_text_lay.addWidget(cc_title)
        cc_text_lay.addWidget(cc_sub)

        cc_arrow = QLabel("\u203a")
        cc_arrow.setStyleSheet(
            "font-size: 22px; color: #2c5364; background: transparent;")

        cc_lay.addWidget(cc_icon)
        cc_lay.addLayout(cc_text_lay, 1)
        cc_lay.addWidget(cc_arrow)

        change_card.mousePressEvent = lambda e: self._go_change()

        lay.addWidget(heading)
        lay.addWidget(sub)
        lay.addSpacing(4)
        lay.addWidget(reveal_card)
        lay.addWidget(change_card)
        lay.addStretch()
        return page

    def _page_reveal(self):
        """Page 2 — Show admin usernames (masked then toggle)."""
        page = QWidget()
        page.setStyleSheet("background-color: #f0f4f8;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(44, 26, 44, 26)
        lay.setSpacing(10)

        success_lbl = QLabel("\u2705  Identity verified — usernames retrieved")
        success_lbl.setObjectName("success_banner")
        success_lbl.setAlignment(Qt.AlignCenter)
        success_lbl.setWordWrap(True)

        info = QLabel("Registered admin username(s):")
        info.setFont(QFont("Segoe UI", 10, QFont.Bold))
        info.setStyleSheet("color: #2c3e50;")

        self.usernames_display = QLineEdit()
        self.usernames_display.setReadOnly(True)
        self.usernames_display.setMinimumHeight(48)
        self.usernames_display.setObjectName("reveal_field")
        self.usernames_display.setEchoMode(QLineEdit.Password)
        self.usernames_display.setPlaceholderText("(usernames hidden)")

        show_row = QHBoxLayout()
        self._show_reveal_cb = QCheckBox("Show usernames")
        self._show_reveal_cb.setStyleSheet("color: #7f8c8d; font-size: 11px;")
        self._show_reveal_cb.toggled.connect(
            lambda c: self.usernames_display.setEchoMode(
                QLineEdit.Normal if c else QLineEdit.Password))

        self.copy_user_btn = QPushButton("Copy")
        self.copy_user_btn.setObjectName("copy_btn")
        self.copy_user_btn.setFixedHeight(32)
        self.copy_user_btn.setCursor(Qt.PointingHandCursor)
        self.copy_user_btn.clicked.connect(self._copy_usernames)

        show_row.addWidget(self._show_reveal_cb)
        show_row.addStretch()
        show_row.addWidget(self.copy_user_btn)

        btn_row = QHBoxLayout()
        back2 = QPushButton("\u2190 Back")
        back2.setMinimumHeight(44)
        back2.setFont(QFont("Segoe UI", 10, QFont.Bold))
        back2.setCursor(Qt.PointingHandCursor)
        back2.setObjectName("secondary_btn")
        back2.clicked.connect(lambda: (
            self._set_header("Username Recovery", "Step 2 of 3"),
            self.stack.setCurrentIndex(1)
        ))

        close2 = QPushButton("Close")
        close2.setMinimumHeight(44)
        close2.setFont(QFont("Segoe UI", 10, QFont.Bold))
        close2.setCursor(Qt.PointingHandCursor)
        close2.setObjectName("secondary_btn")
        close2.clicked.connect(self.accept)

        btn_row.addWidget(back2)
        btn_row.addWidget(close2)

        lay.addWidget(success_lbl)
        lay.addSpacing(4)
        lay.addWidget(info)
        lay.addWidget(self.usernames_display)
        lay.addLayout(show_row)
        lay.addStretch()
        lay.addLayout(btn_row)
        return page

    def _page_change(self):
        """Page 3 — Change username form."""
        from PyQt5.QtWidgets import QComboBox
        page = QWidget()
        page.setStyleSheet("background-color: #f0f4f8;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(44, 22, 44, 22)
        lay.setSpacing(10)

        heading = QLabel("Change Admin Username")
        heading.setFont(QFont("Segoe UI", 12, QFont.Bold))
        heading.setStyleSheet("color: #1a252f;")

        old_lbl = QLabel("Select current username")
        old_lbl.setFont(QFont("Segoe UI", 10, QFont.Bold))
        old_lbl.setStyleSheet("color: #2c3e50;")

        self.old_user_combo = QComboBox()
        self.old_user_combo.setMinimumHeight(44)
        self.old_user_combo.setObjectName("combo_field")
        self.old_user_combo.setStyleSheet("""
            QComboBox#combo_field {
                border: 1.5px solid #d5dce4; border-radius: 8px;
                padding: 8px 14px; font-size: 13px;
                color: #2c3e50; background-color: #f9fafb; }
            QComboBox#combo_field:focus {
                border: 2px solid #2c5364; background-color: #ffffff; }
            QComboBox::drop-down { border: none; }
        """)

        new_lbl = QLabel("New username")
        new_lbl.setFont(QFont("Segoe UI", 10, QFont.Bold))
        new_lbl.setStyleSheet("color: #2c3e50;")

        self.new_user_input = QLineEdit()
        self.new_user_input.setPlaceholderText("Enter new username")
        self.new_user_input.setMinimumHeight(44)
        self.new_user_input.setObjectName("fp_field")

        confirm_lbl = QLabel("Confirm new username")
        confirm_lbl.setFont(QFont("Segoe UI", 10, QFont.Bold))
        confirm_lbl.setStyleSheet("color: #2c3e50;")

        self.confirm_user_input = QLineEdit()
        self.confirm_user_input.setPlaceholderText("Re-enter new username")
        self.confirm_user_input.setMinimumHeight(44)
        self.confirm_user_input.setObjectName("fp_field")
        self.confirm_user_input.returnPressed.connect(self._do_change_username)

        self.change_err = QLabel("")
        self.change_err.setObjectName("fp_error")
        self.change_err.setWordWrap(True)
        self.change_err.hide()

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        back3 = QPushButton("\u2190 Back")
        back3.setMinimumHeight(44)
        back3.setFont(QFont("Segoe UI", 10, QFont.Bold))
        back3.setCursor(Qt.PointingHandCursor)
        back3.setObjectName("secondary_btn")
        back3.clicked.connect(lambda: (
            self._set_header("Username Recovery", "Step 2 of 3"),
            self.stack.setCurrentIndex(1)
        ))

        save_btn = QPushButton("Save Changes  \u2713")
        save_btn.setMinimumHeight(44)
        save_btn.setFont(QFont("Segoe UI", 10, QFont.Bold))
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.setObjectName("secondary_btn")
        save_btn.clicked.connect(self._do_change_username)

        btn_row.addWidget(back3)
        btn_row.addWidget(save_btn)

        lay.addWidget(heading)
        lay.addSpacing(2)
        lay.addWidget(old_lbl)
        lay.addWidget(self.old_user_combo)
        lay.addWidget(new_lbl)
        lay.addWidget(self.new_user_input)
        lay.addWidget(confirm_lbl)
        lay.addWidget(self.confirm_user_input)
        lay.addWidget(self.change_err)
        lay.addStretch()
        lay.addLayout(btn_row)
        return page

    def _page_success(self):
        """Page 4 — Success after username change."""
        page = QWidget()
        page.setStyleSheet("background-color: #f0f4f8;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(44, 40, 44, 40)
        lay.setSpacing(14)
        lay.setAlignment(Qt.AlignCenter)

        icon = QLabel("\u2705")
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet("font-size: 48px; background: transparent;")

        self.success_msg = QLabel("Username changed successfully!")
        self.success_msg.setAlignment(Qt.AlignCenter)
        self.success_msg.setFont(QFont("Segoe UI", 13, QFont.Bold))
        self.success_msg.setStyleSheet("color: #1e8449;")
        self.success_msg.setWordWrap(True)

        self.success_detail = QLabel("")
        self.success_detail.setAlignment(Qt.AlignCenter)
        self.success_detail.setStyleSheet(
            "color: #4a6080; font-size: 11px;"
            "background: #eafaf1; border: 1px solid #a9dfbf;"
            "border-radius: 8px; padding: 10px 14px;")
        self.success_detail.setWordWrap(True)

        close_btn = QPushButton("Done")
        close_btn.setMinimumHeight(46)
        close_btn.setFont(QFont("Segoe UI", 11, QFont.Bold))
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setObjectName("secondary_btn")
        close_btn.clicked.connect(self.accept)

        lay.addWidget(icon)
        lay.addWidget(self.success_msg)
        lay.addWidget(self.success_detail)
        lay.addStretch()
        lay.addWidget(close_btn)
        return page

    # ----------------------------------------------------------
    # Navigation helpers
    # ----------------------------------------------------------
    def _set_header(self, title, step):
        self._header_title.setText(title)
        self._step_lbl.setText(step)

    def _go_reveal(self):
        self._set_header("Reveal Username", "Step 3 of 3")
        self.usernames_display.setText(", ".join(self._all_usernames))
        self.usernames_display.setEchoMode(QLineEdit.Password)
        self._show_reveal_cb.setChecked(False)
        self.stack.setCurrentIndex(2)

    def _go_change(self):
        self._set_header("Change Username", "Step 3 of 3")
        self.old_user_combo.clear()
        self.old_user_combo.addItems(self._all_usernames)
        self.new_user_input.clear()
        self.confirm_user_input.clear()
        self.change_err.hide()
        self.stack.setCurrentIndex(3)

    # ----------------------------------------------------------
    # Logic
    # ----------------------------------------------------------
    def _verify_pin(self):
        if self._pin_attempts >= self.MAX_ATTEMPTS:
            return

        pin = self.fu_pin.text().strip()
        if not pin:
            self._show_err(self.fu_err, "Please enter the master PIN.")
            return

        if pin != MASTER_PIN:
            self._pin_attempts += 1
            remaining = self.MAX_ATTEMPTS - self._pin_attempts
            if remaining <= 0:
                self._show_err(
                    self.fu_err,
                    "\u26d4  Too many incorrect attempts. This dialog is locked.")
                self.fu_pin.setDisabled(True)
                self._show_pin_cb.setDisabled(True)
                self._verify_btn.setDisabled(True)
                self._attempts_lbl.setText("LOCKED")
            else:
                self._show_err(
                    self.fu_err,
                    f"Incorrect PIN. {remaining} attempt(s) remaining.")
                self._attempts_lbl.setText(
                    f"{remaining} attempt{'s' if remaining != 1 else ''} left")
                self.fu_pin.clear()
                self.fu_pin.setFocus()
            return

        # PIN correct
        usernames, err = get_admin_usernames()
        if err:
            self._show_err(self.fu_err, err)
            return
        if not usernames:
            self._show_err(self.fu_err,
                           "No admin accounts found in the database.")
            return

        self._all_usernames = usernames
        self._set_header("Username Recovery", "Step 2 of 3")
        self.stack.setCurrentIndex(1)

    def _do_change_username(self):
        old = self.old_user_combo.currentText().strip()
        new = self.new_user_input.text().strip()
        confirm = self.confirm_user_input.text().strip()

        if not new:
            self._show_err(self.change_err, "New username cannot be empty.")
            return
        if len(new) < 3:
            self._show_err(self.change_err,
                           "New username must be at least 3 characters.")
            return
        if new != confirm:
            self._show_err(self.change_err,
                           "Usernames do not match. Please re-enter.")
            self.confirm_user_input.clear()
            self.confirm_user_input.setFocus()
            return
        if new == old:
            self._show_err(self.change_err,
                           "New username is the same as the current one.")
            return

        ok, err = update_admin_username(old, new)
        if not ok:
            self._show_err(self.change_err, err)
            return

        # Refresh username list in memory
        self._all_usernames = [
            new if u == old else u for u in self._all_usernames
        ]
        self.success_detail.setText(
            f"Changed:\n\u2003<b>{old}</b>  \u2192  <b>{new}</b>")
        self.success_detail.setTextFormat(Qt.RichText)
        self._set_header("Success", "Done")
        self.stack.setCurrentIndex(4)

    def _copy_usernames(self):
        QApplication.clipboard().setText(", ".join(self._all_usernames))
        self.copy_user_btn.setText("Copied!")
        QTimer.singleShot(1500, lambda: self.copy_user_btn.setText("Copy"))

    @staticmethod
    def _show_err(label, msg):
        label.setText(msg)
        label.show()

    def _apply_styles(self):
        self.setStyleSheet("""
            QWidget { font-family: 'Segoe UI'; }
            QLineEdit#fp_field {
                border: 1.5px solid #d5dce4; border-radius: 8px;
                padding: 10px 14px; font-size: 13px;
                color: #2c3e50; background-color: #f9fafb; }
            QLineEdit#fp_field:focus {
                border: 2px solid #2c5364; background-color: #ffffff; }
            QLineEdit#reveal_field {
                border: 1.5px solid #a9dfbf; border-radius: 8px;
                padding: 10px 14px; font-size: 13px;
                color: #1e8449; font-weight: bold;
                background-color: #eafaf1; }
            QLabel#fp_error {
                color: #c0392b; background-color: #fdecea;
                border: 1px solid #f5c6cb; border-radius: 6px;
                padding: 8px 12px; font-size: 11px; }
            QLabel#success_banner {
                color: #1e8449; font-size: 12px; font-weight: bold;
                background: #eafaf1; border-radius: 8px; padding: 10px 14px;
                border: 1px solid #a9dfbf; }
            QPushButton#primary_btn {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #0f2027, stop:1 #2c5364);
                color: white; border: none; border-radius: 8px; }
            QPushButton#primary_btn:hover {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #1a3a4a, stop:1 #3a6b80); }
            QPushButton#primary_btn:disabled { background: #95a5a6; }
            QPushButton#secondary_btn {
                background-color: #e0e6ed; color: #4a6080;
                border: none; border-radius: 8px; }
            QPushButton#secondary_btn:hover { background-color: #c8d3dc; }
            QPushButton#copy_btn {
                background-color: #2c5364; color: white;
                border: none; border-radius: 6px;
                padding: 4px 16px; font-size: 11px; font-weight: bold; }
            QPushButton#copy_btn:hover { background-color: #0f2027; }
            QFrame#action_card {
                background-color: #ffffff;
                border: 1.5px solid #dde4ec;
                border-radius: 10px; }
            QFrame#action_card:hover {
                border: 2px solid #2c5364;
                background-color: #f4f8fb; }
        """)


# =============================================================
# CLASS: LoginWindow
# =============================================================
class LoginWindow(QMainWindow):

    def __init__(self, landing_page=None):
        super().__init__()
        self.landing_page = landing_page
        self.setWindowTitle("TrackMyPrint - Admin Login")
        self.setFixedSize(480, 680)
        self.setWindowFlags(Qt.Window | Qt.WindowCloseButtonHint)
        self._build_ui()
        self._apply_styles()

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        accent = QFrame()
        accent.setFixedHeight(6)
        accent.setStyleSheet(
            "background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "stop:0 #00b09b, stop:1 #2c5364);")
        outer.addWidget(accent)

        card_wrap = QVBoxLayout()
        card_wrap.setContentsMargins(50, 30, 50, 30)
        card_wrap.setAlignment(Qt.AlignVCenter)

        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(40, 25, 40, 25)
        cl.setSpacing(12)

        logo_label = QLabel()
        logo_label.setAlignment(Qt.AlignCenter)
        pix = QPixmap(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png"))
        if not pix.isNull():
            logo_label.setPixmap(pix.scaledToHeight(90, Qt.SmoothTransformation))
        else:
            logo_label.setText("TrackMyPrint")
            logo_label.setFont(QFont("Arial", 20))

        title = QLabel("TrackMyPrint")
        title.setAlignment(Qt.AlignCenter)
        title.setObjectName("title")
        title.setFont(QFont("Segoe UI", 22, QFont.Bold))

        subtitle = QLabel("Admin Portal")
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setObjectName("subtitle")
        subtitle.setFont(QFont("Segoe UI", 11))

        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        divider.setObjectName("divider")

        user_lbl = QLabel("Username")
        user_lbl.setFont(QFont("Segoe UI", 10, QFont.Bold))
        user_lbl.setObjectName("field_label")

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Enter your username")
        self.username_input.setMinimumHeight(46)
        self.username_input.setObjectName("field")
        self.username_input.returnPressed.connect(self._on_login)

        pass_lbl = QLabel("Password")
        pass_lbl.setFont(QFont("Segoe UI", 10, QFont.Bold))
        pass_lbl.setObjectName("field_label")

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Enter your password")
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setMinimumHeight(46)
        self.password_input.setObjectName("field")
        self.password_input.returnPressed.connect(self._on_login)

        # Show password + Forgot password row
        bottom_row = QHBoxLayout()
        bottom_row.setContentsMargins(0, 0, 0, 0)

        self.show_pass = QCheckBox("Show password")
        self.show_pass.setObjectName("show_pass")
        self.show_pass.toggled.connect(
            lambda c: self.password_input.setEchoMode(
                QLineEdit.Normal if c else QLineEdit.Password))

        forgot_btn = QPushButton("Forgot password?")
        forgot_btn.setObjectName("forgot_btn")
        forgot_btn.setCursor(Qt.PointingHandCursor)
        forgot_btn.setFlat(True)
        forgot_btn.clicked.connect(self._open_forgot_password)

        forgot_user_btn = QPushButton("Forgot username?")
        forgot_user_btn.setObjectName("forgot_btn")
        forgot_user_btn.setCursor(Qt.PointingHandCursor)
        forgot_user_btn.setFlat(True)
        forgot_user_btn.clicked.connect(self._open_forgot_username)

        bottom_row.addWidget(self.show_pass)
        bottom_row.addStretch()

        # Place forgot links in a separate row below to prevent overlap
        links_row = QHBoxLayout()
        links_row.addStretch()
        links_row.addWidget(forgot_user_btn)
        links_row.addWidget(forgot_btn)

        self.error_label = QLabel("")
        self.error_label.setObjectName("error")
        self.error_label.setAlignment(Qt.AlignCenter)
        self.error_label.setWordWrap(True)
        self.error_label.hide()

        self.login_btn = QPushButton("Login")
        self.login_btn.setMinimumHeight(48)
        self.login_btn.setObjectName("login_btn")
        self.login_btn.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self.login_btn.setCursor(Qt.PointingHandCursor)
        self.login_btn.clicked.connect(self._on_login)

        self.back_btn = QPushButton("\u2190 Back to Main Menu")
        self.back_btn.setFixedSize(150, 28)
        self.back_btn.setObjectName("back_to_landing_btn")
        self.back_btn.setCursor(Qt.PointingHandCursor)
        self.back_btn.clicked.connect(self._return_to_landing)

        footer = QLabel("2025 TrackMyPrint")
        footer.setAlignment(Qt.AlignCenter)
        footer.setObjectName("footer")

        cl.addWidget(logo_label)
        cl.addWidget(title)
        cl.addWidget(subtitle)
        cl.addWidget(divider)
        cl.addSpacing(4)
        cl.addWidget(user_lbl)
        cl.addWidget(self.username_input)
        cl.addWidget(pass_lbl)
        cl.addWidget(self.password_input)
        cl.addLayout(bottom_row)
        cl.addLayout(links_row)
        cl.addWidget(self.error_label)
        cl.addSpacing(4)
        cl.addWidget(self.login_btn)
        cl.addSpacing(12)
        cl.addWidget(self.back_btn, 0, Qt.AlignCenter)
        cl.addSpacing(8)
        cl.addWidget(footer)

        card_wrap.addWidget(card)
        outer.addLayout(card_wrap, 1)

    def _on_login(self):
        user = self.username_input.text().strip()
        pw   = self.password_input.text()
        if not user or not pw:
            self.error_label.setText("Please enter both username and password.")
            self.error_label.show()
            return
        if authenticate_user(user, pw):
            from admin_dashboard import log_activity
            log_activity("Login", f"Admin '{user}' logged in successfully", actor=user)
            self.dashboard = AdminDashboard(landing_page=self.landing_page)
            self.dashboard.show()
            self.close()
        else:
            from admin_dashboard import log_activity
            log_activity("Failed Login", f"Failed login attempt for username '{user}'", actor=user)
            self.error_label.setText("Invalid username or password.")
            self.error_label.show()

    def _return_to_landing(self):
        if self.landing_page:
            self.landing_page.show()
            self.close()
        else:
            QMessageBox.information(self, "Navigation", "Landing page reference not found.")

    def _open_forgot_password(self):
        ForgotPasswordDialog(self).exec_()

    def _open_forgot_username(self):
        ForgotUsernameDialog(self).exec_()

    def _apply_styles(self):
        self.setStyleSheet("""
            QMainWindow, QWidget { background-color: #f0f4f8; }
            QFrame#card { background-color: #ffffff; border-radius: 16px;
                border: 1px solid #e1e8ed; }
            QLabel#title { color: #1a252f; }
            QLabel#subtitle { color: #7f8c8d; }
            QFrame#divider { color: #e1e8ed; margin: 4px 0; }
            QLabel#field_label { color: #2c3e50; }
            QLineEdit#field { border: 1.5px solid #d5dce4; border-radius: 8px;
                padding: 10px 14px; font-size: 13px; color: #2c3e50;
                background-color: #f9fafb; }
            QLineEdit#field:focus { border: 2px solid #2c5364;
                background-color: #ffffff; }
            QCheckBox#show_pass { color: #7f8c8d; font-size: 11px; }
            QPushButton#forgot_btn { color: #2c5364; font-size: 11px; font-weight: bold;
                background: transparent; border: none; padding: 0;
                text-decoration: underline; }
            QPushButton#forgot_btn:hover { color: #0f2027; }
            QLabel#error { color: #c0392b; background-color: #fdecea;
                border: 1px solid #f5c6cb; border-radius: 6px;
                padding: 8px 12px; font-size: 12px; }
            QPushButton#login_btn { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 #0f2027, stop:1 #2c5364); color: white; border: none;
                border-radius: 8px; }
            QPushButton#login_btn:hover { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 #1a3a4a, stop:1 #3a6b80); }
            QPushButton#login_btn:pressed { background: #0f2027; }
            QPushButton#login_btn:disabled { background: #95a5a6; }
            QPushButton#back_to_landing_btn {
                background: transparent;
                color: #7f8c8d;
                border: 1px solid #bdc3c7;
                border-radius: 6px;
                font-size: 10px;
                font-weight: bold;
            }
            QPushButton#back_to_landing_btn:hover {
                background: #ffffff;
                color: #2c5364;
                border-color: #2c5364;
            }
            QLabel#footer { color: #bdc3c7; font-size: 10px; }
        """)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("TrackMyPrint")
    window = LoginWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()