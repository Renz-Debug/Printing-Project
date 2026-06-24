# -*- coding: utf-8 -*-

import sys
import traceback
from datetime import datetime

import pymysql
from PyQt5 import QtWidgets, QtCore, QtGui
from PyQt5.QtGui import QIntValidator
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QMessageBox, QDialog,
    QVBoxLayout, QHBoxLayout, QLabel, QDoubleSpinBox,
    QPushButton, QSpinBox, QLineEdit, QTextEdit, QComboBox,
    QFrame, QWidget
)
from PyQt5.QtCore import QTimer

from print_shop import Ui_MainWindow


# ======================================================================
#  DATABASE
# ======================================================================
DB_CONFIG = {
    "host":     "localhost",
    "user":     "root",
    "password": "",
    "database": "printdb",
}

def _connect():
    try:
        return pymysql.connect(**DB_CONFIG)
    except Exception as e:
        QMessageBox.critical(None, "DB Connection Failed", str(e))
        return None

def _log(action: str, details: str = ""):
    """Log a cashier activity directly to the activity_logs table."""
    conn = _connect()
    if conn is None:
        return
    try:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS activity_logs (
                id         INT AUTO_INCREMENT PRIMARY KEY,
                actor      VARCHAR(100) NOT NULL DEFAULT 'Cashier',
                action     VARCHAR(255) NOT NULL,
                details    TEXT,
                logged_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cur.execute(
            "INSERT INTO activity_logs (actor, action, details) VALUES (%s, %s, %s)",
            ("Cashier", action, details)
        )
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f"[_log error] {e}")


def _fetch_services():
    conn = _connect()
    if conn is None:
        return []
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, name, price, image_path FROM services WHERE is_archived = 0 ORDER BY id"
        )
        rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "price": float(r[2]), "image_path": r[3] or ""} for r in rows]
    except Exception as e:
        QMessageBox.warning(None, "DB Error", str(e))
        return []
    finally:
        conn.close()
    conn = _connect()
    if conn is None:
        return []
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, name, price, image_path FROM services WHERE is_archived = 0 ORDER BY id"
        )
        rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "price": float(r[2]), "image_path": r[3] or ""} for r in rows]
    except Exception as e:
        QMessageBox.warning(None, "DB Error", str(e))
        return []
    finally:
        conn.close()

def _next_receipt_no():
    conn = _connect()
    if conn is None:
        return "R0001"
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM receipts")
        n = cur.fetchone()[0]
        return f"R{n + 1:04d}"
    except Exception:
        return "R0001"
    finally:
        conn.close()


# FIX: Rewrote _deduct_stock to use variant_id stored directly in
# items_snapshot instead of the fragile loop-in-loop with LIMIT 1.
# Each order key now carries its own variant_id so the correct row is
# always targeted, even when the same service appears with different variants.
def _deduct_stock(transaction_id: int, items_snapshot: dict) -> bool:
    """Deduct stock from inventory after a successful order."""
    conn = _connect()
    if conn is None:
        return False
    cur = None
    try:
        cur = conn.cursor()

        for order_name, order_data in items_snapshot.items():
            qty = order_data.get("qty", 0)
            if qty <= 0:
                continue

            variant_id = order_data.get("variant_id")
            service_id = order_data.get("service_id")

            if variant_id:
                # Deduct from the exact variant recorded at order time
                cur.execute(
                    "UPDATE service_variants SET stock = stock - %s "
                    "WHERE id=%s AND stock >= %s",
                    (qty, variant_id, qty)
                )
            elif service_id:
                # No variant — fall back to first active variant for this service
                cur.execute(
                    "SELECT id FROM service_variants "
                    "WHERE service_id=%s AND is_archived=0 ORDER BY id LIMIT 1",
                    (service_id,)
                )
                row = cur.fetchone()
                if row:
                    cur.execute(
                        "UPDATE service_variants SET stock = stock - %s "
                        "WHERE id=%s AND stock >= %s",
                        (qty, row[0], qty)
                    )

        conn.commit()
        return True
    except Exception as e:
        print(f"Stock deduction error: {e}")
        if conn:
            conn.rollback()
        return False
    finally:
        if cur:
            cur.close()
        conn.close()


def _save_order(items_snapshot, total, receipt_no, payment, change,
                payment_method="Cash", customer_name="Walk-in Customer",
                contact_number=None):
    conn = _connect()
    if conn is None:
        return False, None
    cur = None
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO transactions "
            "(customer_name, contact_number, total_amount, payment_method, status, "
            "transaction_date, payment_amount, change_amount) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (customer_name, contact_number, total, payment_method,
             "Completed", datetime.now(), payment, change)
        )
        tid = cur.lastrowid

        for name, data in items_snapshot.items():
            sid = data.get("service_id")
            if sid is None:
                cur.execute(
                    "SELECT id FROM services WHERE name=%s AND is_archived=0 LIMIT 1",
                    (name,)
                )
                row = cur.fetchone()
                sid = row[0] if row else None

            if sid is None:
                continue

            cur.execute(
                "INSERT INTO transactions_items "
                "(transaction_id, service_id, quantity, unit_price) "
                "VALUES (%s,%s,%s,%s)",
                (tid, sid, data["qty"], data["price"])
            )

        cur.execute(
            "INSERT INTO receipts (receipt_number, transaction_id, issue_at) "
            "VALUES (%s,%s,%s)",
            (receipt_no, tid, datetime.now())
        )

        conn.commit()

        # Deduct stock after successful transaction
        _deduct_stock(tid, items_snapshot)

        return True, tid

    except Exception as e:
        QMessageBox.warning(None, "DB Save Error", str(e))
        return False, None
    finally:
        if cur:  cur.close()
        conn.close()

def _fetch_variants(service_id: int) -> list:
    """Return list of {id, name, price, stock} for a service's active variants."""
    conn = _connect()
    if conn is None:
        return []
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, name, price, COALESCE(stock, 0) as stock FROM service_variants "
            "WHERE service_id=%s AND is_archived=0 ORDER BY id",
            (service_id,)
        )
        return [{"id": r[0], "name": r[1], "price": float(r[2]), "stock": int(r[3])} for r in cur.fetchall()]
    except Exception:
        return []
    finally:
        conn.close()


def _fetch_tickets_by_name(customer_name: str) -> list:
    conn = _connect()
    if conn is None:
        return []
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, subject, status, created_at "
            "FROM tickets "
            "WHERE LOWER(customer_name) = LOWER(%s) AND is_archived = 0 "
            "ORDER BY created_at DESC",
            (customer_name,)
        )
        return cur.fetchall()
    except Exception as e:
        QMessageBox.warning(None, "DB Error", str(e))
        return []
    finally:
        conn.close()


def _save_ticket(customer_name: str, subject: str, description: str,
                 transaction_id=None, ticket_type: str = "standard") -> bool:
    conn = _connect()
    if conn is None:
        return False
    try:
        cur = conn.cursor()
        full_subject = subject
        if ticket_type == "reprint":
            full_subject = f"[REPRINT][TXN#{transaction_id}] {subject}" if transaction_id else f"[REPRINT] {subject}"
        elif transaction_id:
            full_subject = f"[TXN#{transaction_id}] {subject}"

        # Add ticket_type column if it doesn't exist yet (safe migration)
        try:
            cur.execute("ALTER TABLE tickets ADD COLUMN ticket_type VARCHAR(20) NOT NULL DEFAULT 'standard'")
            conn.commit()
        except Exception:
            pass  # Column already exists

        cur.execute(
            "INSERT INTO tickets (customer_name, subject, description, status, is_archived, created_at, ticket_type) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (customer_name, full_subject, description, "Open", 0, datetime.now(), ticket_type)
        )
        conn.commit()
        return True
    except Exception as e:
        QMessageBox.warning(None, "Ticket Error", str(e))
        return False
    finally:
        conn.close()


def _save_reprint_transaction(original_transaction_id: int, customer_name: str,
                               contact_number=None) -> tuple:
    """
    Creates a ₱0 reprint transaction copying items from the original.
    Returns (True, new_transaction_id, receipt_no) or (False, None, None).
    """
    conn = _connect()
    if conn is None:
        return False, None, None
    cur = None
    try:
        cur = conn.cursor()

        # Fetch original items
        cur.execute(
            "SELECT service_id, quantity, unit_price FROM transactions_items WHERE transaction_id=%s",
            (original_transaction_id,)
        )
        items = cur.fetchall()
        if not items:
            return False, None, None

        # Generate receipt number with RE- prefix
        cur.execute("SELECT COUNT(*) FROM receipts")
        n = cur.fetchone()[0]
        receipt_no = f"RE-R{n + 1:04d}"

        # Insert ₱0 transaction
        cur.execute(
            "INSERT INTO transactions "
            "(customer_name, contact_number, total_amount, payment_method, status, "
            "transaction_date, payment_amount, change_amount) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (customer_name, contact_number, 0.0, "Reprint", "Completed",
             datetime.now(), 0.0, 0.0)
        )
        new_tid = cur.lastrowid

        # Copy items
        for sid, qty, unit_price in items:
            cur.execute(
                "INSERT INTO transactions_items (transaction_id, service_id, quantity, unit_price) "
                "VALUES (%s, %s, %s, %s)",
                (new_tid, sid, qty, unit_price)
            )

        # Insert receipt
        cur.execute(
            "INSERT INTO receipts (receipt_number, transaction_id, issue_at) "
            "VALUES (%s, %s, %s)",
            (receipt_no, new_tid, datetime.now())
        )

        conn.commit()
        return True, new_tid, receipt_no
    except Exception as e:
        if conn:
            conn.rollback()
        QMessageBox.warning(None, "Reprint Error", str(e))
        return False, None, None
    finally:
        if cur:
            cur.close()
        conn.close()


# ======================================================================
#  VARIANT PICKER DIALOG
# ======================================================================
class VariantPickerDialog(QDialog):
    def __init__(self, service_name: str, variants: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Select Options")
        self.setFixedSize(440, min(160 + len(variants) * 66, 560))
        self.setWindowFlags(QtCore.Qt.Dialog | QtCore.Qt.WindowCloseButtonHint)
        self.selected_variants = []  # list of (variant, qty)
        self._variants = variants
        self._service_name = service_name
        self._qty_spins = {}  # variant id -> QSpinBox
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("QDialog { background-color: #FAFAFA; }")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QFrame()
        header.setStyleSheet("QFrame { background-color: #111827; }")
        header.setFixedHeight(56)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(20, 0, 20, 0)
        title = QLabel(f"Select options for: {self._service_name}")
        title.setFont(QtGui.QFont("Segoe UI", 12, QtGui.QFont.Bold))
        title.setStyleSheet("color: #F9FAFB; background: transparent;")
        hl.addWidget(title)
        root.addWidget(header)

        # Column headers
        col_hdr = QWidget()
        col_hdr.setStyleSheet("background: #F3F4F6; border-bottom: 1px solid #E5E7EB;")
        col_hdr.setFixedHeight(30)
        chl = QHBoxLayout(col_hdr)
        chl.setContentsMargins(20, 0, 20, 0)
        for txt, stretch in [("Variant", 3), ("Price", 1), ("Stock", 1), ("Qty", 1)]:
            lbl = QLabel(txt)
            lbl.setStyleSheet("color: #6B7280; font-size: 11px; font-weight: bold;")
            chl.addWidget(lbl, stretch)
        root.addWidget(col_hdr)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: #FAFAFA; border: none; }")
        container = QWidget()
        container.setStyleSheet("background: #FAFAFA;")
        vl = QVBoxLayout(container)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(0)

        for i, v in enumerate(self._variants):
            stock = v.get("stock", 0)
            out_of_stock = stock <= 0
            row_bg = "#FFFFFF" if i % 2 == 0 else "#F9FAFB"

            row = QWidget()
            row.setStyleSheet(f"background: {row_bg}; border-bottom: 1px solid #F3F4F6;")
            row.setFixedHeight(56)
            rl = QHBoxLayout(row)
            rl.setContentsMargins(20, 8, 20, 8)
            rl.setSpacing(8)

            name_lbl = QLabel(v['name'])
            name_lbl.setStyleSheet(
                f"color: {'#9CA3AF' if out_of_stock else '#111827'}; "
                f"font-size: 13px; font-weight: bold; background: transparent;"
            )

            price_lbl = QLabel(f"₱{v['price']:.2f}")
            price_lbl.setStyleSheet("color: #374151; font-size: 12px; background: transparent;")

            if out_of_stock:
                stock_lbl = QLabel("Out of Stock")
                stock_lbl.setStyleSheet("color: #B91C1C; font-size: 11px; font-weight: bold; background: transparent;")
            elif stock < 10:
                stock_lbl = QLabel(f"{stock} left")
                stock_lbl.setStyleSheet("color: #D97706; font-size: 11px; font-weight: bold; background: transparent;")
            else:
                stock_lbl = QLabel(str(stock))
                stock_lbl.setStyleSheet("color: #059669; font-size: 11px; background: transparent;")

            spin = QSpinBox()
            spin.setRange(0, stock if not out_of_stock else 0)
            spin.setValue(0)
            spin.setFixedWidth(64)
            spin.setFixedHeight(34)
            spin.setEnabled(not out_of_stock)
            spin.setStyleSheet("""
                QSpinBox { border: 1.5px solid #E5E7EB; border-radius: 6px;
                    padding: 4px 6px; font-size: 13px; font-weight: bold;
                    color: #111827; background: #FFFFFF; }
                QSpinBox:focus { border-color: #6B7280; }
                QSpinBox:disabled { background: #F3F4F6; color: #9CA3AF; }
            """)
            self._qty_spins[v["id"]] = (spin, v)

            rl.addWidget(name_lbl, 3)
            rl.addWidget(price_lbl, 1)
            rl.addWidget(stock_lbl, 1)
            rl.addWidget(spin, 1)
            vl.addWidget(row)

        vl.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        footer = QWidget()
        footer.setStyleSheet("background: #FFFFFF; border-top: 1px solid #E5E7EB;")
        footer.setFixedHeight(62)
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(20, 10, 20, 10)
        fl.setSpacing(8)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setMinimumHeight(40)
        cancel_btn.setStyleSheet("""
            QPushButton { background: #F3F4F6; color: #374151; border: none;
                padding: 8px 24px; border-radius: 6px; font-weight: bold; font-size: 12px; }
            QPushButton:hover { background: #E5E7EB; }
        """)
        cancel_btn.clicked.connect(self.reject)
        add_btn = QPushButton("Add to Order")
        add_btn.setMinimumHeight(40)
        add_btn.setStyleSheet("""
            QPushButton { background: #111827; color: white; border: none;
                padding: 8px 24px; border-radius: 6px; font-weight: bold; font-size: 13px; }
            QPushButton:hover { background: #374151; }
        """)
        add_btn.clicked.connect(self._on_add)
        self._add_btn = add_btn
        fl.addWidget(cancel_btn); fl.addStretch(); fl.addWidget(add_btn)
        root.addWidget(footer)

    def keyPressEvent(self, event):
        # Prevent Enter/Return from closing the dialog so spinboxes work freely
        if event.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
            return
        super().keyPressEvent(event)

    def _on_add(self):
        self.selected_variants = [
            (v, spin.value())
            for spin, v in self._qty_spins.values()
            if spin.value() > 0
        ]
        if not self.selected_variants:
            QMessageBox.warning(self, "Nothing Selected", "Please set a quantity for at least one option.")
            return
        self.accept()

    # Keep backward compat — single variant selection
    @property
    def selected_variant(self):
        if self.selected_variants:
            return self.selected_variants[0][0]
        return None


# ======================================================================
#  VIEW MY TICKETS DIALOG
# ======================================================================
class ViewMyTicketsDialog(QDialog):
    STATUS_COLORS = {
        "Open":        ("#E74C3C", "#FDEDEC"),
        "In Progress": ("#E67E22", "#FEF9E7"),
        "Closed":      ("#27AE60", "#EAFAF1"),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("View My Tickets")
        self.setFixedSize(520, 560)
        self.setWindowFlags(QtCore.Qt.Dialog | QtCore.Qt.WindowCloseButtonHint)
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("QDialog { background-color: #FAFAFA; }")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QFrame()
        header.setStyleSheet("QFrame { background-color: #111827; }")
        header.setFixedHeight(58)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(24, 0, 24, 0)
        icon_lbl = QLabel("\U0001f4cb")
        icon_lbl.setFont(QtGui.QFont("Segoe UI", 16))
        icon_lbl.setStyleSheet("color: white; background: transparent;")
        title_lbl = QLabel("My Tickets")
        title_lbl.setFont(QtGui.QFont("Segoe UI", 13, QtGui.QFont.Bold))
        title_lbl.setStyleSheet("color: #F9FAFB; background: transparent; letter-spacing: 1px;")
        hl.addWidget(icon_lbl); hl.addSpacing(8); hl.addWidget(title_lbl); hl.addStretch()
        root.addWidget(header)

        search_frame = QFrame()
        search_frame.setStyleSheet("QFrame { background-color: #FFFFFF; border-bottom: 1px solid #E5E7EB; }")
        search_frame.setFixedHeight(68)
        sl = QHBoxLayout(search_frame)
        sl.setContentsMargins(20, 12, 20, 12); sl.setSpacing(8)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter your name to find tickets...")
        self.name_input.setMinimumHeight(42)
        self.name_input.setStyleSheet("""
            QLineEdit { border: 1.5px solid #E5E7EB; border-radius: 6px;
                padding: 8px 12px; font-size: 13px; color: #111827; background-color: #F9FAFB; }
            QLineEdit:focus { border: 1.5px solid #6B7280; background-color: #fff; }
        """)
        self.name_input.returnPressed.connect(self._search)

        search_btn = QPushButton("Search")
        search_btn.setMinimumHeight(42); search_btn.setMinimumWidth(84)
        search_btn.setStyleSheet("""
            QPushButton { background-color: #111827; color: white; border: none;
                border-radius: 6px; font-weight: bold; font-size: 13px; }
            QPushButton:hover { background-color: #374151; }
        """)
        search_btn.clicked.connect(self._search)
        sl.addWidget(self.name_input, 1); sl.addWidget(search_btn)
        root.addWidget(search_frame)

        self.results_area = QtWidgets.QScrollArea()
        self.results_area.setWidgetResizable(True)
        self.results_area.setStyleSheet("""
            QScrollArea { background-color: #FAFAFA; border: none; }
            QScrollBar:vertical { width: 6px; background: #FAFAFA; }
            QScrollBar::handle:vertical { background: #D1D5DB; border-radius: 3px; }
        """)
        self.results_container = QWidget()
        self.results_container.setStyleSheet("background-color: #FAFAFA;")
        self.results_layout = QVBoxLayout(self.results_container)
        self.results_layout.setContentsMargins(20, 16, 20, 16); self.results_layout.setSpacing(8)
        self.placeholder_lbl = QLabel("Enter your name above and press Search\nto see all your tickets.")
        self.placeholder_lbl.setAlignment(QtCore.Qt.AlignCenter)
        self.placeholder_lbl.setStyleSheet("color: #9CA3AF; font-size: 13px; padding: 40px;")
        self.results_layout.addWidget(self.placeholder_lbl); self.results_layout.addStretch()
        self.results_area.setWidget(self.results_container)
        root.addWidget(self.results_area, 1)

        footer = QWidget()
        footer.setStyleSheet("background-color: #FFFFFF; border-top: 1px solid #E5E7EB;")
        footer.setFixedHeight(60)
        fl = QHBoxLayout(footer); fl.setContentsMargins(20, 10, 20, 10)
        close_btn = QPushButton("Close"); close_btn.setMinimumHeight(40)
        close_btn.setStyleSheet("""
            QPushButton { background-color: #F3F4F6; color: #374151; border: none;
                padding: 8px 28px; border-radius: 6px; font-weight: bold; font-size: 13px; }
            QPushButton:hover { background-color: #E5E7EB; }
        """)
        close_btn.clicked.connect(self.accept)
        fl.addStretch(); fl.addWidget(close_btn)
        root.addWidget(footer)

    def _search(self):
        name = self.name_input.text().strip()
        if not name:
            return
        tickets = _fetch_tickets_by_name(name)
        while self.results_layout.count():
            item = self.results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not tickets:
            no_result = QLabel(f"No tickets found for \"{name}\".\n\nMake sure you enter the exact name\nyou used when submitting.")
            no_result.setAlignment(QtCore.Qt.AlignCenter)
            no_result.setStyleSheet("color: #6B7280; font-size: 13px; padding: 40px;")
            self.results_layout.addWidget(no_result); self.results_layout.addStretch(); return
        count_lbl = QLabel(f"{len(tickets)} ticket(s) for  \"{name}\"")
        count_lbl.setStyleSheet(
            "color: #374151; font-size: 12px; font-weight: bold;"
            "background: #F3F4F6; border: 1px solid #E5E7EB; border-radius: 6px; padding: 8px 14px;")
        self.results_layout.addWidget(count_lbl)
        for ticket in tickets:
            tid, subject, status, created_at = ticket
            self.results_layout.addWidget(self._build_ticket_card(tid, subject, status, created_at))
        self.results_layout.addStretch()

    def _build_ticket_card(self, tid, subject, status, created_at):
        fg, bg = self.STATUS_COLORS.get(status, ("#6B7280", "#F3F4F6"))
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{ background-color: #FFFFFF; border: 1px solid #E5E7EB;
                border-left: 3px solid {fg}; border-radius: 6px; }}
        """)
        cl = QHBoxLayout(card); cl.setContentsMargins(14, 12, 14, 12); cl.setSpacing(10)
        left = QVBoxLayout(); left.setSpacing(3)
        id_lbl = QLabel(f"Ticket #{tid}")
        id_lbl.setFont(QtGui.QFont("Segoe UI", 10, QtGui.QFont.Bold))
        id_lbl.setStyleSheet("color: #111827;")
        subj_lbl = QLabel(subject); subj_lbl.setStyleSheet("color: #4B5563; font-size: 12px;"); subj_lbl.setWordWrap(True)
        date_lbl = QLabel(f"\U0001f4c5  {created_at}"); date_lbl.setStyleSheet("color: #9CA3AF; font-size: 11px;")
        left.addWidget(id_lbl); left.addWidget(subj_lbl); left.addWidget(date_lbl)
        status_lbl = QLabel(status); status_lbl.setAlignment(QtCore.Qt.AlignCenter); status_lbl.setFixedWidth(90)
        status_lbl.setStyleSheet(f"""
            QLabel {{ background-color: {bg}; color: {fg}; border: 1px solid {fg};
                border-radius: 10px; padding: 3px 8px; font-weight: bold; font-size: 11px; }}
        """)
        cl.addLayout(left, 1); cl.addWidget(status_lbl, 0, QtCore.Qt.AlignVCenter)
        return card


# ======================================================================
#  SUBMIT TICKET DIALOG
# ======================================================================
class SubmitTicketDialog(QDialog):
    def __init__(self, parent=None, transaction_id=None):
        super().__init__(parent)
        self.setWindowTitle("Submit a Ticket")
        self.setFixedSize(500, 520)
        self._transaction_id = transaction_id
        self._ticket_type    = "standard"
        self._pos            = parent
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("QDialog { background-color: #FAFAFA; }")
        root = QVBoxLayout(self); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)

        header = QFrame(); header.setStyleSheet("QFrame { background-color: #111827; }"); header.setFixedHeight(58)
        hl = QHBoxLayout(header); hl.setContentsMargins(24, 0, 24, 0)
        title_lbl = QLabel("Submit a Ticket")
        title_lbl.setFont(QtGui.QFont("Segoe UI", 13, QtGui.QFont.Bold))
        title_lbl.setStyleSheet("color: #F9FAFB; background: transparent;")
        hl.addWidget(title_lbl); hl.addStretch()
        root.addWidget(header)

        body = QWidget(); body.setStyleSheet("background-color: #FAFAFA;")
        bl = QVBoxLayout(body); bl.setContentsMargins(28, 22, 28, 22); bl.setSpacing(12)

        field_style = """
            QLineEdit, QTextEdit { border: 1.5px solid #E5E7EB; border-radius: 6px;
                padding: 9px 12px; font-size: 13px; color: #111827; background-color: #FFFFFF; }
            QLineEdit:focus, QTextEdit:focus { border: 1.5px solid #6B7280; background-color: #fff; }
        """
        lbl_style = "color: #374151; font-size: 11px; font-weight: bold; letter-spacing: 0.5px;"

        if self._transaction_id:
            txn_badge = QLabel(f"Attached to Transaction #{self._transaction_id}")
            txn_badge.setStyleSheet("background:#F3F4F6; color:#374151; padding:8px 12px; border-radius:6px; border:1px solid #E5E7EB; font-size:12px;")
            bl.addWidget(txn_badge)

        # ── Ticket type selector ──
        bl.addWidget(QLabel("TICKET TYPE", styleSheet=lbl_style))
        type_row = QHBoxLayout(); type_row.setSpacing(8)
        self._btn_standard = QPushButton("Admin will handle")
        self._btn_reprint  = QPushButton("Cashier will handle")
        _active   = "QPushButton { background:#111827; color:white; border:1.5px solid #111827; border-radius:8px; font-size:12px; font-weight:bold; padding:10px 8px; }"
        _inactive = "QPushButton { background:#F9FAFB; color:#374151; border:1.5px solid #E5E7EB; border-radius:8px; font-size:12px; font-weight:bold; padding:10px 8px; }"
        for btn in (self._btn_standard, self._btn_reprint):
            btn.setCheckable(True); btn.setMinimumHeight(42)
        self._btn_standard.setChecked(True)
        self._btn_standard.setStyleSheet(_active)
        self._btn_reprint.setStyleSheet(_inactive)
        self._btn_standard.clicked.connect(lambda: self._select_type("standard"))
        self._btn_reprint.clicked.connect(lambda: self._select_type("reprint"))
        type_row.addWidget(self._btn_standard); type_row.addWidget(self._btn_reprint)
        bl.addLayout(type_row)

        # Cashier reprint info banner
        self._reprint_banner = QLabel(
            "The cashier will look up the transaction from history and issue a free re-print. A ticket will be saved as a record."
        )
        self._reprint_banner.setWordWrap(True)
        self._reprint_banner.setStyleSheet(
            "background:#EFF6FF; color:#1D4ED8; border:1px solid #BFDBFE; "
            "border-radius:6px; padding:8px 12px; font-size:12px;"
        )
        self._reprint_banner.hide()
        bl.addWidget(self._reprint_banner)

        bl.addWidget(QLabel("SUBJECT", styleSheet=lbl_style))
        self.subject_input = QLineEdit(); self.subject_input.setPlaceholderText("Brief description of your concern")
        self.subject_input.setMinimumHeight(42); self.subject_input.setStyleSheet(field_style)
        bl.addWidget(self.subject_input)

        bl.addWidget(QLabel("MESSAGE", styleSheet=lbl_style))
        self.desc_input = QTextEdit(); self.desc_input.setPlaceholderText("Describe your concern in detail...")
        self.desc_input.setMinimumHeight(120); self.desc_input.setMaximumHeight(120)
        self.desc_input.setStyleSheet(field_style)
        bl.addWidget(self.desc_input)

        self.error_lbl = QLabel("")
        self.error_lbl.setStyleSheet("color:#B91C1C; background:#FEF2F2; border:1px solid #FECACA; border-radius:6px; padding:8px 12px; font-size:12px;")
        self.error_lbl.setWordWrap(True); self.error_lbl.hide(); bl.addWidget(self.error_lbl)

        btn_row = QHBoxLayout(); btn_row.setSpacing(8)
        cancel_btn = QPushButton("Cancel"); cancel_btn.setMinimumHeight(42)
        cancel_btn.setStyleSheet("QPushButton { background:#F3F4F6; color:#374151; border:none; padding:8px 22px; border-radius:6px; font-weight:bold; font-size:13px; } QPushButton:hover { background:#E5E7EB; }")
        cancel_btn.clicked.connect(self.reject)
        self._submit_btn = QPushButton("Submit to Admin"); self._submit_btn.setMinimumHeight(42)
        self._submit_btn.setMinimumWidth(180)
        self._submit_btn.setStyleSheet("QPushButton { background:#111827; color:white; border:none; padding:8px 22px; border-radius:6px; font-weight:bold; font-size:13px; } QPushButton:hover { background:#374151; }")
        self._submit_btn.clicked.connect(self._on_submit)
        btn_row.addWidget(cancel_btn); btn_row.addStretch(); btn_row.addWidget(self._submit_btn)
        bl.addLayout(btn_row)
        root.addWidget(body, 1)

    def _select_type(self, t):
        self._ticket_type = t
        _active   = "QPushButton { background:#111827; color:white; border:1.5px solid #111827; border-radius:8px; font-size:12px; font-weight:bold; padding:10px 8px; }"
        _inactive = "QPushButton { background:#F9FAFB; color:#374151; border:1.5px solid #E5E7EB; border-radius:8px; font-size:12px; font-weight:bold; padding:10px 8px; }"
        self._btn_standard.setChecked(t == "standard")
        self._btn_reprint.setChecked(t == "reprint")
        self._btn_standard.setStyleSheet(_active if t == "standard" else _inactive)
        self._btn_reprint.setStyleSheet(_active if t == "reprint" else _inactive)
        self._reprint_banner.setVisible(t == "reprint")
        if t == "reprint" and not self.subject_input.text().strip():
            self.subject_input.setText("Re-print Request")
        self._submit_btn.setText("Submit + Open History" if t == "reprint" else "Submit to Admin")

    def _on_submit(self):
        name    = "Cashier"
        subject = self.subject_input.text().strip()
        desc    = self.desc_input.toPlainText().strip()
        if not subject: self._show_error("Please enter a subject."); return
        if not desc:    self._show_error("Please describe your concern."); return

        ok = _save_ticket(name, subject, desc, self._transaction_id, self._ticket_type)
        if not ok:
            return

        # Log immediately after save — always fires regardless of ticket type
        if self._ticket_type == "reprint":
            _log("Reprint Ticket Submitted",
                f"Customer: {name} | Subject: {subject}"
                + (f" | TXN #{self._transaction_id}" if self._transaction_id else ""))
        else:
            _log("Ticket Submitted",
                f"Customer: {name} | Subject: {subject}"
                + (f" | TXN #{self._transaction_id}" if self._transaction_id else ""))

        if self._ticket_type == "reprint":
            self.accept()
            if self._pos is not None:
                dlg = ViewHistoryDialog(self._pos, pos_window=self._pos, reprint_mode=True)
                dlg.exec_()
        else:
            self.accept()

    def _show_error(self, msg):
        self.error_lbl.setText(msg); self.error_lbl.show()


# ======================================================================
#  PAYMENT DIALOG
# ======================================================================
class PaymentDialog(QDialog):
    def __init__(self, total: float, pos_window=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Process Payment")
        self.payment_value   = 0.0
        self.payment_method  = "Cash"
        self.customer_name   = "Walk-in Customer"
        self.contact_number  = None
        self._total          = total
        self._pos            = pos_window
        self._reorder_mode   = False
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("QDialog { background: #FAFAFA; } QLabel#title { font-size:16px; font-weight:bold; color:#111827; } QLabel#due { font-size:13px; color:#6B7280; }")
        self._stack = QtWidgets.QStackedWidget()
        self._stack.addWidget(self._build_main_page())
        self._stack.addWidget(self._build_gcash_page())
        self._stack.addWidget(self._build_search_page())
        root = QVBoxLayout(self); root.setContentsMargins(0,0,0,0); root.addWidget(self._stack)
        self.setFixedSize(440, 430)

    def _build_main_page(self):
        page = QWidget(); lay = QVBoxLayout(page); lay.setContentsMargins(28,20,28,20); lay.setSpacing(10)
        t = QLabel("Process Payment"); t.setObjectName("title"); t.setAlignment(QtCore.Qt.AlignCenter); lay.addWidget(t)
        s = QLabel(f"Amount Due:  \u20b1{self._total:,.2f}"); s.setObjectName("due"); s.setAlignment(QtCore.Qt.AlignCenter); lay.addWidget(s)
        info_frame = QFrame(); info_frame.setStyleSheet("QFrame { background:#F9FAFB; border:1px solid #E5E7EB; border-radius:8px; }")
        ifl = QVBoxLayout(info_frame); ifl.setContentsMargins(14,8,14,8); ifl.setSpacing(4)
        opt_lbl = QLabel("Customer Info  (optional)"); opt_lbl.setStyleSheet("color:#9CA3AF; font-size:10px; font-weight:bold; letter-spacing:1px;")
        ifl.addWidget(opt_lbl)
        fld = "QLineEdit { border:1.5px solid #E5E7EB; border-radius:6px; padding:6px 10px; font-size:13px; color:#111827; background:#FFFFFF; } QLineEdit:focus { border-color:#6B7280; }"
        self._name_input = QLineEdit(); self._name_input.setPlaceholderText("Customer name (leave blank for Walk-in)"); self._name_input.setMinimumHeight(36); self._name_input.setStyleSheet(fld); ifl.addWidget(self._name_input)
        self._contact_input = QLineEdit(); self._contact_input.setPlaceholderText("Contact number (optional)"); self._contact_input.setMinimumHeight(36); self._contact_input.setMaxLength(11); self._contact_input.setValidator(QtGui.QRegExpValidator(QtCore.QRegExp("[0-9]*"), self._contact_input)); self._contact_input.setStyleSheet(fld); ifl.addWidget(self._contact_input)
        lay.addWidget(info_frame)
        tog = QHBoxLayout(); tog.setSpacing(8)
        self._btn_cash = QPushButton("Cash"); self._btn_gcash = QPushButton("GCash")
        for btn in (self._btn_cash, self._btn_gcash):
            btn.setCheckable(True); btn.setMinimumHeight(38)
            btn.setStyleSheet("QPushButton { background:#F3F4F6; color:#374151; border:1.5px solid #E5E7EB; border-radius:6px; font-size:13px; font-weight:bold; } QPushButton:checked { background:#111827; color:#fff; border-color:#111827; } QPushButton:hover:!checked { background:#E5E7EB; }")
        self._btn_cash.setChecked(True); self._btn_cash.clicked.connect(lambda: self._select_method("Cash")); self._btn_gcash.clicked.connect(lambda: self._select_method("GCash"))
        tog.addWidget(self._btn_cash); tog.addWidget(self._btn_gcash); lay.addLayout(tog)
        self._spin_wrap = QWidget(); sw = QVBoxLayout(self._spin_wrap); sw.setContentsMargins(0,0,0,0)
        self.spin = QDoubleSpinBox(); self.spin.setRange(0,999999); self.spin.setDecimals(2); self.spin.setValue(self._total); self.spin.setPrefix("\u20b1 ")
        self.spin.setStyleSheet("QDoubleSpinBox { font-size:15px; padding:8px; border:1.5px solid #E5E7EB; border-radius:6px; background:#fff; color:#111827; } QDoubleSpinBox:focus { border-color:#6B7280; }")
        sw.addWidget(self.spin); lay.addWidget(self._spin_wrap)
        br = QHBoxLayout(); br.setSpacing(8)
        btn_no = QPushButton("Cancel"); btn_no.setMinimumHeight(40); btn_no.setStyleSheet("QPushButton { background:#F3F4F6; color:#374151; border:none; border-radius:6px; font-size:13px; font-weight:bold; padding:10px; } QPushButton:hover { background:#E5E7EB; }")
        self._btn_confirm = QPushButton("Confirm"); self._btn_confirm.setMinimumHeight(40); self._btn_confirm.setStyleSheet("QPushButton { background:#111827; color:#fff; border:none; border-radius:6px; font-size:13px; font-weight:bold; padding:10px; } QPushButton:hover { background:#374151; }")
        btn_no.clicked.connect(self.reject); self._btn_confirm.clicked.connect(self._on_confirm_click)
        br.addWidget(btn_no); br.addWidget(self._btn_confirm); lay.addLayout(br)
        return page

    def _build_gcash_page(self):
        page = QWidget(); lay = QVBoxLayout(page); lay.setContentsMargins(28,18,28,18); lay.setSpacing(10)
        h = QLabel("GCash Payment"); h.setObjectName("title"); h.setAlignment(QtCore.Qt.AlignCenter); lay.addWidget(h)
        a = QLabel(f"Send exactly  \u20b1{self._total:,.2f}  to this GCash number"); a.setStyleSheet("color:#6B7280; font-size:12px;"); a.setAlignment(QtCore.Qt.AlignCenter); lay.addWidget(a)
        qr = QLabel(); qr.setFixedSize(150,150); qr.setAlignment(QtCore.Qt.AlignCenter); qr.setStyleSheet("QLabel { border:2px solid #E5E7EB; border-radius:8px; background:#fff; }"); qr.setPixmap(self._draw_demo_qr(150)); lay.addWidget(qr, 0, QtCore.Qt.AlignCenter)
        rl = QLabel("Enter 13-digit GCash Reference Number:"); rl.setStyleSheet("color:#374151; font-size:12px; font-weight:bold;"); lay.addWidget(rl)
        self._ref_input = QLineEdit(); self._ref_input.setPlaceholderText("e.g. 1234567890123"); self._ref_input.setMaxLength(13); self._ref_input.setMinimumHeight(42)
        self._ref_input.setStyleSheet("QLineEdit { border:1.5px solid #E5E7EB; border-radius:6px; padding:8px 12px; font-size:14px; color:#111827; background:#F9FAFB; letter-spacing:2px; } QLineEdit:focus { border-color:#6B7280; background:#fff; }")
        self._ref_input.textChanged.connect(self._on_ref_changed); lay.addWidget(self._ref_input)
        self._ref_error = QLabel(""); self._ref_error.setStyleSheet("color:#DC2626; font-size:11px;"); self._ref_error.hide(); lay.addWidget(self._ref_error)
        br = QHBoxLayout(); br.setSpacing(8)
        bb = QPushButton("Back"); bb.setMinimumHeight(40); bb.setStyleSheet("QPushButton { background:#F3F4F6; color:#374151; border:none; border-radius:6px; font-size:13px; font-weight:bold; padding:10px; } QPushButton:hover { background:#E5E7EB; }")
        self._btn_verify = QPushButton("Verify & Confirm"); self._btn_verify.setMinimumHeight(40); self._btn_verify.setEnabled(False)
        self._btn_verify.setStyleSheet("QPushButton { background:#111827; color:#fff; border:none; border-radius:6px; font-size:13px; font-weight:bold; padding:10px; } QPushButton:hover { background:#374151; } QPushButton:disabled { background:#E5E7EB; color:#9CA3AF; }")
        bb.clicked.connect(self._go_back_to_main); self._btn_verify.clicked.connect(self._verify_ref)
        br.addWidget(bb); br.addWidget(self._btn_verify); lay.addLayout(br)
        return page

    def _build_search_page(self):
        page = QWidget(); lay = QVBoxLayout(page); lay.setContentsMargins(20,16,20,16); lay.setSpacing(8)
        back_row = QHBoxLayout()
        back_btn = QPushButton("Back"); back_btn.setFixedHeight(32); back_btn.setStyleSheet("QPushButton { background:#F3F4F6; color:#374151; border:none; border-radius:6px; font-size:12px; font-weight:bold; padding:0 12px; } QPushButton:hover { background:#E5E7EB; }")
        back_btn.clicked.connect(self._go_back_to_main)
        title2 = QLabel("Search Customer"); title2.setStyleSheet("font-size:14px; font-weight:bold; color:#111827;")
        back_row.addWidget(back_btn); back_row.addSpacing(8); back_row.addWidget(title2); back_row.addStretch(); lay.addLayout(back_row)
        hint = QLabel("Search by name or contact number to load a past order"); hint.setStyleSheet("color:#6B7280; font-size:11px;"); lay.addWidget(hint)
        sr = QHBoxLayout(); sr.setSpacing(6)
        self._cust_search = QLineEdit(); self._cust_search.setPlaceholderText("Enter name or contact number\u2026"); self._cust_search.setMinimumHeight(38)
        self._cust_search.setStyleSheet("QLineEdit { border:1.5px solid #E5E7EB; border-radius:6px; padding:8px 12px; font-size:13px; color:#111827; background:#F9FAFB; } QLineEdit:focus { border:1.5px solid #6B7280; background:#fff; }")
        search_btn = QPushButton("Search"); search_btn.setFixedHeight(38); search_btn.setFixedWidth(80)
        search_btn.setStyleSheet("QPushButton { background:#111827; color:#fff; border:none; border-radius:6px; font-size:13px; font-weight:bold; } QPushButton:hover { background:#374151; }")
        search_btn.clicked.connect(self._do_customer_search); self._cust_search.returnPressed.connect(self._do_customer_search)
        sr.addWidget(self._cust_search, 1); sr.addWidget(search_btn); lay.addLayout(sr)
        self._results_list = QtWidgets.QListWidget()
        self._results_list.setStyleSheet("QListWidget { border:1.5px solid #E5E7EB; border-radius:6px; background:#FFFFFF; font-size:12px; } QListWidget::item { padding:10px 12px; border-bottom:1px solid #F3F4F6; } QListWidget::item:hover { background:#F9FAFB; } QListWidget::item:selected { background:#EFF6FF; color:#1D4ED8; }")
        self._results_list.itemClicked.connect(self._on_customer_selected); lay.addWidget(self._results_list, 1)
        self._search_status = QLabel(""); self._search_status.setStyleSheet("color:#6B7280; font-size:12px;"); self._search_status.setAlignment(QtCore.Qt.AlignCenter); lay.addWidget(self._search_status)
        return page

    def _go_to_search(self):
        self._cust_search.clear(); self._results_list.clear(); self._search_status.setText("")
        self._stack.setCurrentIndex(2); self.setFixedSize(440, 480); self._cust_search.setFocus()

    def _do_customer_search(self):
        query = self._cust_search.text().strip()
        if not query: return
        self._results_list.clear()
        conn = _connect()
        if conn is None: return
        try:
            cur = conn.cursor()
            cur.execute("""SELECT DISTINCT t.customer_name, t.contact_number,
                COUNT(*) as txn_count, MAX(t.transaction_date) as last_visit
                FROM transactions t WHERE t.is_archived=0
                  AND (LOWER(t.customer_name) LIKE %s OR t.contact_number LIKE %s)
                GROUP BY t.customer_name, t.contact_number ORDER BY last_visit DESC LIMIT 20""",
                (f"%{query.lower()}%", f"%{query}%"))
            results = cur.fetchall()
        except Exception: results = []
        finally: conn.close()
        if not results:
            self._search_status.setText(f"\u274c  No customers found for \"{query}\".\nYou can type their info manually on the previous page."); return
        self._search_status.setText(f"{len(results)} customer(s) found \u2014 click one to load their last order")
        self._search_results_data = results
        for row in results:
            cname, ccontact, txn_count, last_visit = row
            contact_str = ccontact if ccontact else "No contact"
            display = f"{cname}  \u00b7  {contact_str}  \u00b7  {txn_count} order(s)  \u00b7  Last: {str(last_visit)[:10]}"
            item = QtWidgets.QListWidgetItem(display); item.setData(QtCore.Qt.UserRole, (cname, ccontact)); self._results_list.addItem(item)

    def _on_customer_selected(self, item):
        cname, ccontact = item.data(QtCore.Qt.UserRole)
        conn = _connect()
        if conn is None: return
        try:
            cur = conn.cursor()
            cur.execute("""SELECT t.id,
                COALESCE((SELECT GROUP_CONCAT(s.name ORDER BY s.name SEPARATOR ', ')
                    FROM transactions_items ti JOIN services s ON ti.service_id=s.id WHERE ti.transaction_id=t.id),'N/A'),
                t.total_amount, t.transaction_date FROM transactions t WHERE t.is_archived=0
                  AND t.customer_name=%s AND ((%s IS NULL AND t.contact_number IS NULL) OR t.contact_number=%s)
                ORDER BY t.transaction_date DESC LIMIT 5""", (cname, ccontact, ccontact))
            txns = cur.fetchall()
        except Exception: txns = []
        finally: conn.close()
        if not txns: self._search_status.setText("No transactions found for this customer."); return
        if len(txns) == 1: self._confirm_reorder(cname, ccontact, txns[0])
        else: self._show_txn_picker(cname, ccontact, txns)

    def _show_txn_picker(self, cname, ccontact, txns):
        self._results_list.clear()
        self._search_status.setText(f"Multiple orders for {cname} \u2014 pick one:")
        for txn in txns:
            tid, services, amount, date = txn
            display = f"#{tid}  \u00b7  {services}  \u00b7  \u20b1{float(amount):,.2f}  \u00b7  {str(date)[:16]}"
            item = QtWidgets.QListWidgetItem(display); item.setData(QtCore.Qt.UserRole, (cname, ccontact, tid)); self._results_list.addItem(item)
        try: self._results_list.itemClicked.disconnect()
        except Exception: pass
        self._results_list.itemClicked.connect(self._on_txn_picked)

    def _on_txn_picked(self, item):
        cname, ccontact, tid = item.data(QtCore.Qt.UserRole)
        conn = _connect()
        if conn is None: return
        try:
            cur = conn.cursor()
            cur.execute("""SELECT COALESCE((SELECT GROUP_CONCAT(s.name ORDER BY s.name SEPARATOR ', ')
                FROM transactions_items ti JOIN services s ON ti.service_id=s.id WHERE ti.transaction_id=t.id),'N/A'),
                t.total_amount, t.transaction_date FROM transactions t WHERE t.id=%s""", (tid,))
            row = cur.fetchone()
        except Exception: row = None
        finally: conn.close()
        if row: self._confirm_reorder(cname, ccontact, (tid, row[0], row[1], row[2]))

    def _confirm_reorder(self, cname, ccontact, txn_row):
        tid, services, amount, date = txn_row
        msg = (f"Customer: {cname}\nContact: {ccontact or '\u2014'}\n"
               f"Order: {services}\nAmount: \u20b1{float(amount):,.2f}\nDate: {str(date)[:16]}\n\n"
               f"Load this order into the current bill?")
        if QMessageBox.question(self, "Load Order", msg, QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes) != QMessageBox.Yes: return
        self._name_input.setText(cname); self._contact_input.setText(ccontact or "")
        if self._pos is not None:
            self._pos.load_order_from_transaction(tid)
            new_total = self._pos.total; self._total = new_total; self.spin.setValue(new_total)
        self._reorder_mode = True; self._go_back_to_main()

    def _select_method(self, method):
        self.payment_method = method; self._btn_cash.setChecked(method == "Cash"); self._btn_gcash.setChecked(method == "GCash")
        self._spin_wrap.setVisible(method == "Cash"); self.setFixedSize(440, 390 if method == "GCash" else 430)

    def _on_confirm_click(self):
        if self.payment_method == "GCash": self._stack.setCurrentIndex(1); self.setFixedSize(440, 540)
        else: self._collect_customer_info(); self.payment_value = self.spin.value(); self.accept()

    def _collect_customer_info(self):
        name = self._name_input.text().strip(); contact = self._contact_input.text().strip()
        self.customer_name = name if name else "Walk-in Customer"; self.contact_number = contact if contact else None

    def _go_back_to_main(self):
        self._stack.setCurrentIndex(0); self.setFixedSize(440, 430)
        try: self._results_list.itemClicked.disconnect(); self._results_list.itemClicked.connect(self._on_customer_selected)
        except Exception: pass

    def _on_ref_changed(self, text):
        d = ''.join(c for c in text if c.isdigit())
        if d != text: self._ref_input.setText(d); return
        self._btn_verify.setEnabled(len(d) == 13); self._ref_error.hide()

    def _verify_ref(self):
        ref = self._ref_input.text().strip()
        if len(ref) != 13 or not ref.isdigit(): self._ref_error.setText("Must be exactly 13 digits."); self._ref_error.show(); return
        self._collect_customer_info(); self.payment_value = self._total; self.accept()

    def _draw_demo_qr(self, size):
        from PyQt5.QtGui import QPixmap, QPainter, QColor
        import random; random.seed(42)
        px = QPixmap(size, size); px.fill(QColor("#FFFFFF")); p = QPainter(px); cell = size // 25; p.setPen(QtCore.Qt.NoPen)
        for r in range(25):
            for c in range(25):
                if (r<8 and c<8) or (r<8 and c>16) or (r>16 and c<8): continue
                if random.random() > 0.5: p.fillRect(c*cell,r*cell,cell,cell,QColor("#111827"))
        for fx,fy in [(0,0),(18*cell,0),(0,18*cell)]:
            p.fillRect(fx,fy,7*cell,7*cell,QColor("#111827")); p.fillRect(fx+cell,fy+cell,5*cell,5*cell,QColor("#FFFFFF")); p.fillRect(fx+2*cell,fy+2*cell,3*cell,3*cell,QColor("#111827"))
        p.end(); return px


# ======================================================================
#  MAIN WINDOW
# ======================================================================
class PrintShopApp(QMainWindow):

    def __init__(self, landing_page=None):
        super().__init__()
        self.landing_page = landing_page
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.setWindowTitle("TrackMyPrint \u2014 POS")

        self.order_items: dict = {}
        self.total: float      = 0.0
        self._last_transaction_id  = None
        self._cached_service_ids   = []
        self._qty_updating         = False
        self._loaded_customer_name  = ""
        self._loaded_contact_number = ""
        self._reprint_source_txn    = None

        self._hide_remove_button()
        self._inject_ticket_button()
        self._style()
        self._load_service_buttons()
        self._connect_signals()

        self.ui.lblTotal.setText("Total:  \u20b10.00")
        self.ui.btnPrintReceipt.setEnabled(False)

        self._service_timer = QTimer(self)
        self._service_timer.timeout.connect(self._refresh_services_if_changed)
        self._service_timer.start(5000)

    def _hide_remove_button(self):
        self.ui.btnRemoveItem.hide()
        self.ui.btnRemoveItem.setEnabled(False)

    def _inject_ticket_button(self):
        self.btnSubmitTicket   = QPushButton("Submit a Ticket")
        self.btnViewHistory    = QPushButton("Transaction History")
        self.btnBackHome       = QPushButton("← Back to Menu")
        receipt_btn = self.ui.btnPrintReceipt
        parent_layout = receipt_btn.parent().layout()
        if parent_layout is not None:
            for i in range(parent_layout.count()):
                item = parent_layout.itemAt(i)
                if item and item.widget() is receipt_btn:
                    parent_layout.insertWidget(i + 1, self.btnSubmitTicket)
                    parent_layout.insertWidget(i + 2, self.btnViewHistory)
                    parent_layout.insertWidget(i + 3, self.btnBackHome)
                    break
        else:
            self.ui.panelOrder.layout().addWidget(self.btnSubmitTicket)
            self.ui.panelOrder.layout().addWidget(self.btnViewHistory)
            self.ui.panelOrder.layout().addWidget(self.btnBackHome)

        if not self.landing_page:
            self.btnBackHome.hide()

    def _load_service_buttons(self):
        while self.ui.gridServices.count():
            item = self.ui.gridServices.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        services = _fetch_services()
        self._cached_service_ids = [(s["id"], s["name"], s["price"]) for s in services]

        if not services:
            empty = QLabel("No services available.\nAdd services in the Admin panel.")
            empty.setAlignment(QtCore.Qt.AlignCenter)
            empty.setStyleSheet("color: #9CA3AF; font-size: 13px; padding: 20px;")
            self.ui.gridServices.addWidget(empty, 0, 0, 1, 2)
            return

        COLS = 2
        for idx, svc in enumerate(services):
            row = idx // COLS
            col = idx % COLS

            btn = QtWidgets.QPushButton(self.ui.panelServices)
            btn.setMinimumSize(QtCore.QSize(170, 130))
            btn.setObjectName(f"svcBtn_{svc['id']}")

            if svc["image_path"]:
                import os
                if os.path.exists(svc["image_path"]):
                    icon = QtGui.QIcon(svc["image_path"])
                    btn.setIcon(icon)
                    btn.setIconSize(QtCore.QSize(72, 72))

            btn.setText(f"{svc['name']}\n\u20b1{svc['price']:.2f}")
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #F9FAFB; border-radius: 8px;
                    border: 1px solid #E5E7EB; color: #111827;
                    font-size: 12px; font-weight: bold;
                }
                QPushButton:hover   { background-color: #F3F4F6; border-color: #D1D5DB; }
                QPushButton:pressed { background-color: #E5E7EB; }
            """)
            btn.clicked.connect(
                lambda checked, n=svc["name"], p=svc["price"], sid=svc["id"]: self._add(n, p, sid)
            )
            self.ui.gridServices.addWidget(btn, row, col)

    def _refresh_services_if_changed(self):
        services = _fetch_services()
        snapshot = [(s["id"], s["name"], s["price"]) for s in services]
        if snapshot != self._cached_service_ids:
            self._load_service_buttons()

    def _connect_signals(self):
        self.ui.btnClearOrder.clicked.connect(self._clear)
        self.ui.btnPlaceOrder.clicked.connect(self._place_order)
        self.ui.btnPrintReceipt.clicked.connect(self._print_receipt)
        self.btnSubmitTicket.clicked.connect(self._open_ticket_dialog)
        self.btnViewHistory.clicked.connect(self._open_view_history_dialog)
        self.btnBackHome.clicked.connect(self._go_back_home)

    def _go_back_home(self):
        if self.landing_page:
            self.landing_page.show()
            self.close()

    def _style(self):
        self.setStyleSheet("""
            QMainWindow { background: #F3F4F6; }
            QWidget#centralwidget { background: #F3F4F6; }
            QFrame#panelServices, QFrame#panelOrder, QFrame#panelReceipt {
                background: #FFFFFF; border-radius: 10px; border: 1px solid #E5E7EB;
            }
            QLabel#headerServices, QLabel#headerOrder, QLabel#headerReceipt {
                background: #111827; border-radius: 6px; color: #F9FAFB;
                font-size: 11px; font-weight: bold; padding: 10px 14px; letter-spacing: 2px;
            }
        """)
        self.ui.orderList.setStyleSheet("""
            QListWidget { background: #FAFAFA; border: 1px solid #E5E7EB; border-radius: 6px;
                font-size: 13px; font-family: Segoe UI; color: #111827; }
            QListWidget::item { padding: 0px; border-bottom: 1px solid #F3F4F6; }
            QListWidget::item:selected { background: #F3F4F6; color: #111827; }
        """)
        self.ui.receiptBox.setStyleSheet("""
            QTextEdit { background: #FAFAFA; border: 1px solid #E5E7EB; border-radius: 6px;
                font-size: 11pt; font-family: Courier New; color: #111827; padding: 10px; }
        """)
        self.ui.lblTotal.setStyleSheet(
            "QLabel { font-size: 15pt; font-family: Segoe UI; font-weight: bold; color: #111827; padding: 4px 10px; }")
        self.btnSubmitTicket.setMinimumHeight(42)
        self.btnSubmitTicket.setStyleSheet("""
            QPushButton { background-color: #111827; border-radius: 6px; border: none;
                color: #fff; font-size: 12pt; font-weight: bold; padding: 8px; }
            QPushButton:hover { background-color: #374151; }
        """)
        self.btnViewHistory.setMinimumHeight(42)
        self.btnViewHistory.setStyleSheet("""
            QPushButton { background-color: #F3F4F6; border-radius: 6px; border: 1px solid #E5E7EB;
                color: #374151; font-size: 12pt; font-weight: bold; padding: 8px; }
            QPushButton:hover { background-color: #E5E7EB; }
        """)
        self.ui.btnClearOrder.setMinimumHeight(42)
        self.ui.btnClearOrder.setStyleSheet("""
            QPushButton { background-color: #FEF2F2; border-radius: 6px; border: 1px solid #FECACA;
                color: #B91C1C; font-size: 12pt; font-weight: bold; padding: 8px; }
            QPushButton:hover { background-color: #FEE2E2; }
        """)
        self.ui.btnPlaceOrder.setMinimumHeight(52)
        self.ui.btnPlaceOrder.setStyleSheet("""
            QPushButton { background-color: #111827; border-radius: 6px; border: none; color: #fff;
                font-size: 14pt; font-weight: bold; letter-spacing: 2px; padding: 10px; }
            QPushButton:hover { background-color: #374151; }
            QPushButton:pressed { background-color: #0f172a; }
        """)
        self.ui.btnPrintReceipt.setMinimumHeight(42)
        self.ui.btnPrintReceipt.setStyleSheet("""
            QPushButton { background-color: #F0FDF4; border-radius: 6px; border: 1px solid #BBF7D0;
                color: #15803D; font-size: 12pt; font-weight: bold; padding: 8px; }
            QPushButton:hover { background-color: #DCFCE7; }
            QPushButton:disabled { background-color: #F9FAFB; color: #D1D5DB; border-color: #E5E7EB; }
        """)

    # ------------------------------------------------------------------ #
    #  ORDER LOGIC
    # ------------------------------------------------------------------ #
    def _add(self, name: str, price: float, service_id: int = None):
        available_stock = 999999
        variant_id = None

        if service_id is not None:
            variants = _fetch_variants(service_id)
            if variants:
                dlg = VariantPickerDialog(name, variants, self)
                if dlg.exec_() != QDialog.Accepted or not dlg.selected_variants:
                    return
                # Add each selected variant with its quantity
                for v, qty in dlg.selected_variants:
                    if v.get("stock", 0) <= 0:
                        QMessageBox.warning(self, "Out of Stock",
                            f"{name} ({v['name']}) is out of stock!")
                        continue
                    order_key = f"{name} ({v['name']})"
                    v_price   = v["price"]
                    v_id      = v.get("id")
                    max_stock = v.get("stock", 0)
                    if order_key in self.order_items:
                        current_qty = self.order_items[order_key]["qty"]
                        new_qty = current_qty + qty
                        if new_qty > max_stock:
                            QMessageBox.warning(self, "Stock Limit",
                                f"Only {max_stock} units available for {order_key}. "
                                f"You already have {current_qty} in the order.")
                            new_qty = max_stock
                        added = new_qty - current_qty
                        self.order_items[order_key]["qty"] = new_qty
                        self.total += v_price * added
                    else:
                        capped_qty = min(qty, max_stock)
                        self.order_items[order_key] = {
                            "price":      v_price,
                            "qty":        capped_qty,
                            "service_id": service_id,
                            "variant_id": v_id,
                            "max_stock":  max_stock,
                        }
                        self.total += v_price * capped_qty
                self._refresh_list()
                self._refresh_total()
                return

        # No variants — add directly
        if name in self.order_items:
            current_qty   = self.order_items[name]["qty"]
            available_stock = self.order_items[name].get("max_stock", 999999)
            if current_qty >= available_stock:
                QMessageBox.warning(self, "Stock Limit",
                    f"Cannot add more. Only {available_stock} units in stock for this item.")
                return
            self.order_items[name]["qty"] += 1
        else:
            self.order_items[name] = {
                "price":      price,
                "qty":        1,
                "service_id": service_id,
                "variant_id": variant_id,
                "max_stock":  available_stock,
            }
        self.total += price
        self._refresh_list()
        self._refresh_total()

    def _change_qty(self, name: str, delta: int):
        if name not in self.order_items: return
        price     = self.order_items[name]["price"]
        old_qty   = self.order_items[name]["qty"]
        new_qty   = old_qty + delta
        max_stock = self.order_items[name].get("max_stock", 999999)
        if delta > 0 and new_qty > max_stock: return
        self.total -= price * old_qty
        if new_qty <= 0: del self.order_items[name]
        else: self.order_items[name]["qty"] = new_qty; self.total += price * new_qty
        self._refresh_list(); self._refresh_total()

    def _set_qty_guarded(self, name: str, text: str):
        if self._qty_updating: return
        self._set_qty(name, text)

    def _set_qty(self, name: str, text: str):
        if self._qty_updating: return
        if name not in self.order_items: return
        self._qty_updating = True
        try:
            new_qty = int(text.strip())
        except ValueError:
            self._qty_updating = False; self._refresh_list(); return
        max_stock = self.order_items[name].get("max_stock", 999999)
        if new_qty > max_stock: new_qty = max_stock
        price = self.order_items[name]["price"]; old_qty = self.order_items[name]["qty"]
        self.total -= price * old_qty
        if new_qty <= 0: del self.order_items[name]
        else: self.order_items[name]["qty"] = new_qty; self.total += price * new_qty
        self._refresh_list(); self._refresh_total(); self._qty_updating = False

    def _clear(self):
        if not self.order_items: return
        if QMessageBox.question(self, "Clear Order", "Clear everything?",
                QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            _log("Clear Order", "Cashier cleared the current order")
            self.order_items.clear(); self.total = 0.0
            self._refresh_list(); self._refresh_total()

    def _refresh_list(self):
        self.ui.orderList.clear()
        for name, d in self.order_items.items():
            line_total = d["price"] * d["qty"]
            item = QtWidgets.QListWidgetItem()
            item.setSizeHint(QtCore.QSize(0, 52))
            self.ui.orderList.addItem(item)
            row_widget = QWidget(); row_widget.setStyleSheet("background: transparent;")
            hl = QHBoxLayout(row_widget); hl.setContentsMargins(12, 6, 10, 6); hl.setSpacing(8)
            info_col = QVBoxLayout(); info_col.setSpacing(1)
            name_lbl = QLabel(name); name_lbl.setStyleSheet("font-size: 13px; font-weight: bold; color: #111827;")
            max_stock  = d.get("max_stock", 999999)
            stock_text = f" (Stock: {max_stock})" if max_stock < 999999 else ""
            price_lbl  = QLabel(f"\u20b1{d['price']:.2f} each  \u00b7  \u20b1{line_total:,.2f}{stock_text}")
            price_lbl.setStyleSheet("font-size: 11px; color: #6B7280;")
            info_col.addWidget(name_lbl); info_col.addWidget(price_lbl)
            hl.addLayout(info_col, 1)
            minus_btn = QPushButton("\u2212"); minus_btn.setFixedSize(28, 28)
            minus_btn.setStyleSheet("""
                QPushButton { background-color: #F3F4F6; border: 1px solid #E5E7EB; border-radius: 14px;
                    color: #374151; font-size: 15px; font-weight: bold; }
                QPushButton:hover { background-color: #FEE2E2; border-color: #FECACA; color: #B91C1C; }
            """)
            minus_btn.clicked.connect(lambda _, n=name: self._change_qty(n, -1))
            qty_input = QLineEdit(str(d["qty"])); qty_input.setFixedWidth(46)
            qty_input.setAlignment(QtCore.Qt.AlignCenter); qty_input.setValidator(QIntValidator(0, 999999))
            qty_input.setStyleSheet("""
                QLineEdit { font-size: 13px; font-weight: bold; color: #111827;
                    background: #F9FAFB; border: 1px solid #E5E7EB; border-radius: 5px; padding: 2px 4px; }
                QLineEdit:focus { border: 1.5px solid #6B7280; background: #fff; }
            """)
            qty_input.returnPressed.connect(lambda n=name, w=qty_input: self._set_qty(n, w.text()))
            qty_input.editingFinished.connect(lambda n=name, w=qty_input: self._set_qty_guarded(n, w.text()))
            plus_btn = QPushButton("+"); plus_btn.setFixedSize(28, 28)
            plus_btn.setStyleSheet("""
                QPushButton { background-color: #F3F4F6; border: 1px solid #E5E7EB; border-radius: 14px;
                    color: #374151; font-size: 15px; font-weight: bold; }
                QPushButton:hover { background-color: #D1FAE5; border-color: #6EE7B7; color: #065F46; }
            """)
            plus_btn.clicked.connect(lambda _, n=name: self._change_qty(n, +1))
            hl.addWidget(minus_btn); hl.addWidget(qty_input); hl.addWidget(plus_btn)
            self.ui.orderList.setItemWidget(item, row_widget)

    def _refresh_total(self):
        self.ui.lblTotal.setText(f"Total:  \u20b1{self.total:,.2f}")

    def _place_order(self):
        try:
            if not self.order_items:
                QMessageBox.warning(self, "Empty", "Add at least one item."); return

            # ── Reprint flow — no payment needed ──
            is_reprint = any(d.get("is_reprint") for d in self.order_items.values())
            if is_reprint:
                source_txn = getattr(self, "_reprint_source_txn", None)
                customer_name  = self._loaded_customer_name  or "Walk-in Customer"
                contact_number = self._loaded_contact_number or None
                conn = _connect(); receipt_no = "RE-R0001"
                if conn:
                    try:
                        cur = conn.cursor()
                        cur.execute("SELECT COUNT(*) FROM receipts")
                        n = cur.fetchone()[0]; receipt_no = f"RE-R{n+1:04d}"
                        conn.close()
                    except Exception: pass
                snap = {k: dict(v) for k, v in self.order_items.items()}
                ok, tid = _save_order(snap, 0.0, receipt_no, 0.0, 0.0,
                                      "Reprint", customer_name, contact_number)
                if ok and tid:
                    items_summary = ", ".join([f"{n} x{d['qty']}" for n, d in snap.items()])
                    _log("Reprint Transaction",
                        f"Receipt {receipt_no} | Customer: {customer_name} | "
                        f"Original TXN: #{source_txn} | Items: {items_summary}")
                self._last_transaction_id = tid if ok else None
                self._make_receipt(snap, 0.0, 0.0, receipt_no, "Reprint", customer_name)
                self.ui.btnPrintReceipt.setEnabled(True)
                self.order_items.clear(); self.total = 0.0
                self._loaded_customer_name  = ""
                self._loaded_contact_number = ""
                self._reprint_source_txn    = None
                self._refresh_list(); self._refresh_total()
                return

            # ── Normal payment flow ──
            dlg = PaymentDialog(self.total, pos_window=self, parent=self)
            if self._loaded_customer_name:
                dlg._name_input.setText(self._loaded_customer_name)
            if self._loaded_contact_number:
                dlg._contact_input.setText(self._loaded_contact_number)
            if dlg.exec_() != QDialog.Accepted: return
            if dlg._reorder_mode and not self.order_items: return
            payment = dlg.payment_value; payment_method = dlg.payment_method
            customer_name = dlg.customer_name; contact_number = dlg.contact_number
            if payment < self.total:
                QMessageBox.warning(self, "Not enough", f"\u20b1{payment:,.2f} is less than \u20b1{self.total:,.2f}."); return
            change = 0.0 if payment_method == "GCash" else payment - self.total
            receipt_no = _next_receipt_no()
            snap = {k: dict(v) for k, v in self.order_items.items()}
            ok, tid = _save_order(snap, self.total, receipt_no, payment, change,
                                  payment_method, customer_name, contact_number)
            if ok and tid:
                items_summary = ", ".join([f"{n} x{d['qty']}" for n, d in snap.items()])
                _log("Transaction",
                    f"Receipt {receipt_no} | Customer: {customer_name} | "
                    f"Total: ₱{self.total:,.2f} | Method: {payment_method} | Items: {items_summary}")
            self._last_transaction_id = tid if ok else None
            self._make_receipt(snap, payment, change, receipt_no, payment_method, customer_name)
            self.ui.btnPrintReceipt.setEnabled(True)
            self.order_items.clear(); self.total = 0.0
            self._loaded_customer_name  = ""
            self._loaded_contact_number = ""
            self._refresh_list(); self._refresh_total()
        except Exception:
            QMessageBox.critical(self, "Unexpected Error", traceback.format_exc())

    def _open_view_history_dialog(self):
        dlg = ViewHistoryDialog(self, pos_window=self)
        dlg.exec_()

    # NOTE: _open_view_tickets_dialog removed — it was dead code that
    # only called _open_view_history_dialog() and was never connected.

    def load_order_from_transaction(self, transaction_id: int):
        conn = _connect()
        if conn is None: return
        try:
            cur = conn.cursor()
            # Also fetch customer name + contact so they carry over to Payment dialog
            cur.execute(
                "SELECT customer_name, contact_number FROM transactions WHERE id=%s",
                (transaction_id,)
            )
            txn_info = cur.fetchone()
            cur.execute("""SELECT s.id, s.name, ti.unit_price, ti.quantity
                FROM transactions_items ti JOIN services s ON ti.service_id=s.id
                WHERE ti.transaction_id=%s""", (transaction_id,))
            items = cur.fetchall()
        except Exception as e:
            QMessageBox.warning(self, "DB Error", str(e)); return
        finally:
            conn.close()
        if not items:
            QMessageBox.information(self, "No Items", "No items found for that transaction."); return
        if self.order_items:
            reply = QMessageBox.question(self, "Load Order",
                "Replace the current order?\n\nYes = replace, No = add to existing.",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
            if reply == QMessageBox.Cancel: return
            if reply == QMessageBox.Yes: self.order_items.clear(); self.total = 0.0
        for sid, sname, unit_price, qty in items:
            key = sname
            if key in self.order_items: self.order_items[key]["qty"] += qty
            else: self.order_items[key] = {
                "price": float(unit_price), "qty": int(qty),
                "service_id": sid, "variant_id": None, "max_stock": 999999
            }
            self.total += float(unit_price) * int(qty)
        # Store customer info so _place_order can pre-fill the Payment dialog
        if txn_info:
            self._loaded_customer_name  = txn_info[0] or ""
            self._loaded_contact_number = txn_info[1] or ""
        _log("Load Order", f"Loaded Transaction #{transaction_id} into current order at normal price")
        self._refresh_list(); self._refresh_total()

    def _open_ticket_dialog(self, checked=False, transaction_id=None):
        dlg = SubmitTicketDialog(self, transaction_id=transaction_id)
        if dlg.exec_() == QDialog.Accepted:
            if dlg._ticket_type == "standard":
                QMessageBox.information(self, "Ticket Submitted",
                    "Your ticket has been submitted to the admin!\n\n"
                    "Our team will review it shortly.\n"
                    "You can check the status at the counter.")

    def _make_receipt(self, items, payment, change, receipt_no,
                      payment_method="Cash", customer_name="Walk-in Customer"):
        W = 42; now = datetime.now().strftime("%Y-%m-%d  %H:%M:%S")
        is_reprint = (payment_method == "Reprint")
        if is_reprint:
            lines = ["="*W, "     *** RE-PRINT — NO CHARGE ***", "="*W,
                     f"  Receipt : {receipt_no}", f"  Date    : {now}",
                     f"  Customer: {customer_name}", f"  Note    : Re-printed by admin",
                     "="*W, f"  {'ITEM':<20} {'QTY':>4}  {'AMOUNT':>8}", "-"*W]
        else:
            lines = ["="*W, "       PRINT SHOP RECEIPT", "="*W,
                     f"  Receipt : {receipt_no}", f"  Date    : {now}",
                     f"  Customer: {customer_name}", f"  Method  : {payment_method}",
                     "="*W, f"  {'ITEM':<20} {'QTY':>4}  {'AMOUNT':>8}", "-"*W]
        subtotal = 0.0
        for name, d in items.items():
            lt = d["price"] * d["qty"]; subtotal += lt
            lines.append(f"  {name:<20} x{d['qty']:>2}  \u20b1{lt:>7.2f}")
        lines += ["-"*W, f"  {'TOTAL':<26} \u20b1{subtotal:>7.2f}"]
        if is_reprint:
            lines += [f"  {'AMOUNT CHARGED':<26} \u20b10.00", "="*W,
                      "   Re-printed — customer did not pay again.", "="*W]
        elif payment_method == "GCash":
            lines.append(f"  {'GCASH PAYMENT':<26} \u20b1{payment:>7.2f}")
            lines.append("="*W)
        else:
            lines += [f"  {'PAYMENT':<26} \u20b1{payment:>7.2f}",
                      f"  {'CHANGE':<26} \u20b1{change:>7.2f}", "="*W]
        lines.append("    Thank you for your business!")
        lines.append("="*W)
        self.ui.receiptBox.setPlainText("\n".join(lines))

    def load_reprint_order(self, transaction_id: int, customer_name: str, contact_number=None):
        """Load items from a past transaction into the current order at ₱0 for a re-print."""
        conn = _connect()
        if conn is None:
            return
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT s.id, s.name, ti.unit_price, ti.quantity "
                "FROM transactions_items ti JOIN services s ON ti.service_id=s.id "
                "WHERE ti.transaction_id=%s", (transaction_id,)
            )
            items = cur.fetchall()
        except Exception as e:
            QMessageBox.warning(self, "DB Error", str(e)); return
        finally:
            conn.close()

        if not items:
            QMessageBox.information(self, "No Items", "No items found for that transaction.")
            return

        # Clear current order and load items at ₱0
        self.order_items.clear()
        self.total = 0.0
        for sid, sname, unit_price, qty in items:
            self.order_items[sname] = {
                "price": 0.0,   # ₱0 — cashier's fault, no charge
                "qty": int(qty),
                "service_id": sid,
                "variant_id": None,
                "max_stock": 999999,
                "is_reprint": True,
                "original_price": float(unit_price),
            }

        self._loaded_customer_name  = customer_name
        self._loaded_contact_number = contact_number or ""
        self._reprint_source_txn    = transaction_id
        _log("Load Reprint Order",
            f"Loaded Transaction #{transaction_id} for free re-print | Customer: {customer_name}")
        self._refresh_list()
        self._refresh_total()
        QMessageBox.information(self, "Re-print Loaded",
            f"Items loaded for re-print.\n"
            f"Customer: {customer_name}\n"
            f"Original Transaction: #{transaction_id}\n\n"
            "Total is ₱0.00 — no charge to the customer.\n"
            "Press 'Place Order' to issue the re-print receipt.")

    def _print_receipt(self):
        receipt_text = self.ui.receiptBox.toPlainText()
        if not receipt_text.strip():
            return
        dlg = ReceiptPreviewDialog(receipt_text, self)
        if dlg.exec_() == QDialog.Accepted:
            self.ui.receiptBox.clear()
            self.ui.btnPrintReceipt.setEnabled(False)

    def process_reprint_from_ticket(self, original_transaction_id: int,
                                     customer_name: str, contact_number=None):
        """
        Called by the admin dashboard (or internally) to process a reprint ticket.
        Creates a ₱0 transaction, generates a RE-PRINT receipt, and displays it.
        """
        ok, new_tid, receipt_no = _save_reprint_transaction(
            original_transaction_id, customer_name, contact_number
        )
        if not ok:
            QMessageBox.critical(self, "Reprint Failed",
                "Could not create the re-print transaction. Please check the DB.")
            return

        # Build items snapshot from the original transaction for receipt display
        conn = _connect()
        items_snap = {}
        if conn:
            try:
                cur = conn.cursor()
                cur.execute(
                    "SELECT s.name, ti.unit_price, ti.quantity "
                    "FROM transactions_items ti JOIN services s ON ti.service_id=s.id "
                    "WHERE ti.transaction_id=%s", (original_transaction_id,)
                )
                for sname, unit_price, qty in cur.fetchall():
                    items_snap[sname] = {"price": float(unit_price), "qty": int(qty)}
            except Exception:
                pass
            finally:
                conn.close()

        self._last_transaction_id = new_tid
        self._make_receipt(items_snap, 0.0, 0.0, receipt_no,
                           payment_method="Reprint", customer_name=customer_name)
        self.ui.btnPrintReceipt.setEnabled(True)
        _log("Reprint Processed",
            f"Receipt {receipt_no} | Customer: {customer_name} | Original TXN #{original_transaction_id}")

        QMessageBox.information(self, "Re-print Ready",
            f"Re-print receipt {receipt_no} is ready!\n\n"
            f"Customer: {customer_name}\n"
            f"Amount charged: ₱0.00\n\n"
            "Click 'Print Receipt' to print.")
        try:
            from PyQt5.QtPrintSupport import QPrinter, QPrintDialog
            from PyQt5.QtGui import QTextDocument
            printer = QPrinter(QPrinter.HighResolution)
            if QPrintDialog(printer, self).exec_() == QPrintDialog.Accepted:
                doc = QTextDocument()
                doc.setPlainText(self.ui.receiptBox.toPlainText())
                doc.print_(printer)
                self.ui.receiptBox.clear()
                self.ui.btnPrintReceipt.setEnabled(False)
        except Exception:
            QMessageBox.critical(self, "Print Error", traceback.format_exc())


# ======================================================================
#  LOAD ORDER PREVIEW DIALOG
# ======================================================================
class _LoadOrderPreviewDialog(QDialog):
    """
    Shows the receipt of a past transaction and lets the cashier
    load that order into the current bill with a single button click.
    """
    def __init__(self, transaction_id: int, pos_window, parent=None):
        super().__init__(parent)
        self._transaction_id = transaction_id
        self._pos = pos_window
        self.setWindowTitle("Order Preview")
        self.setFixedSize(480, 580)
        self.setWindowFlags(QtCore.Qt.Dialog | QtCore.Qt.WindowCloseButtonHint)
        self._build_ui()
        self._load()

    def _build_ui(self):
        self.setStyleSheet("QDialog { background-color: #FAFAFA; }")
        root = QVBoxLayout(self); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)

        # Header
        header = QFrame(); header.setStyleSheet("QFrame { background-color: #111827; }"); header.setFixedHeight(56)
        hl = QHBoxLayout(header); hl.setContentsMargins(20, 0, 20, 0)
        title = QLabel("Order Preview"); title.setFont(QtGui.QFont("Segoe UI", 13, QtGui.QFont.Bold)); title.setStyleSheet("color:#F9FAFB; background:transparent;")
        hl.addWidget(title); hl.addStretch()
        root.addWidget(header)

        # Hint
        hint = QLabel("Review the order below, then click Load Order to add it to the current bill.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#6B7280; font-size:11px; background:#F9FAFB; border-bottom:1px solid #E5E7EB; padding:8px 20px;")
        root.addWidget(hint)

        # Receipt box
        self.receipt_box = QTextEdit(); self.receipt_box.setReadOnly(True)
        self.receipt_box.setStyleSheet(
            "QTextEdit { background:#FFFFFF; border:none; font-size:11pt; "
            "font-family:\"Courier New\"; color:#111827; padding:18px 20px; }")
        root.addWidget(self.receipt_box, 1)

        # Footer
        footer = QWidget(); footer.setStyleSheet("background-color:#FFFFFF; border-top:1px solid #E5E7EB;"); footer.setFixedHeight(60)
        fl = QHBoxLayout(footer); fl.setContentsMargins(20, 10, 20, 10); fl.setSpacing(8)
        load_btn = QPushButton("Load Order into Bill"); load_btn.setMinimumHeight(40)
        load_btn.setStyleSheet(
            "QPushButton { background:#111827; color:#fff; border:none; padding:8px 20px; "
            "border-radius:6px; font-weight:bold; font-size:13px; } "
            "QPushButton:hover { background:#374151; }")
        load_btn.clicked.connect(self._load_order)
        cancel_btn = QPushButton("Cancel"); cancel_btn.setMinimumHeight(40)
        cancel_btn.setStyleSheet(
            "QPushButton { background:#F3F4F6; color:#374151; border:none; padding:8px 24px; "
            "border-radius:6px; font-weight:bold; font-size:13px; } "
            "QPushButton:hover { background:#E5E7EB; }")
        cancel_btn.clicked.connect(self.reject)
        fl.addWidget(load_btn); fl.addStretch(); fl.addWidget(cancel_btn)
        root.addWidget(footer)

    def _load(self):
        conn = _connect()
        if conn is None: self.receipt_box.setPlainText("Could not connect."); return
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT customer_name, contact_number, payment_amount, change_amount, payment_method "
                "FROM transactions WHERE id=%s", (self._transaction_id,))
            txn = cur.fetchone()
            if txn is None: self.receipt_box.setPlainText("Transaction not found."); return
            cname, ccontact, pamount, camount, pmethod = txn
            cur.execute(
                "SELECT s.name, ti.quantity, ti.unit_price "
                "FROM transactions_items ti JOIN services s ON ti.service_id=s.id "
                "WHERE ti.transaction_id=%s", (self._transaction_id,))
            items = cur.fetchall()
            self.receipt_box.setPlainText(
                self._format(items, float(pamount), float(camount),
                             str(pmethod or "Cash"),
                             str(cname or "Walk-in Customer"),
                             str(ccontact) if ccontact else None))
        except Exception as e:
            self.receipt_box.setPlainText(f"Error:\n{e}")
        finally:
            conn.close()

    def _format(self, items, payment, change, pm, cname, ccontact):
        W = 42
        lines = ["="*W, "       PRINT SHOP RECEIPT", "="*W,
                 f"  Customer: {cname}"]
        if ccontact: lines.append(f"  Contact : {ccontact}")
        lines += [f"  Method  : {pm}", "="*W,
                  f"  {'ITEM':<20} {'QTY':>4}  {'AMOUNT':>8}", "-"*W]
        subtotal = 0.0
        for name, qty, up in items:
            lt = float(up) * int(qty); subtotal += lt
            lines.append(f"  {name:<20} x{qty:>2}  ₱{lt:>7.2f}")
        lines += ["-"*W, f"  {'TOTAL':<26} ₱{subtotal:>7.2f}",
                  "="*W]
        return "\n".join(lines)

    def _load_order(self):
        self._pos.load_order_from_transaction(self._transaction_id)
        self.accept()


# ======================================================================
#  VIEW HISTORY DIALOG
# ======================================================================
class ViewHistoryDialog(QDialog):
    def __init__(self, parent=None, pos_window=None, reprint_mode=False):
        super().__init__(parent)
        self._pos = pos_window
        self._reprint_mode = reprint_mode
        self.setWindowTitle("History — Re-print Mode" if reprint_mode else "History")
        self.setFixedSize(960, 620)
        self.setWindowFlags(QtCore.Qt.Dialog | QtCore.Qt.WindowCloseButtonHint)
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("QDialog { background-color: #FAFAFA; }")
        root = QVBoxLayout(self); root.setContentsMargins(0,0,0,0); root.setSpacing(0)
        header = QFrame(); header.setStyleSheet("QFrame { background-color: #111827; }"); header.setFixedHeight(56)
        hl = QHBoxLayout(header); hl.setContentsMargins(24,0,24,0)
        title = QLabel("History — Re-print Mode" if self._reprint_mode else "History")
        title.setFont(QtGui.QFont("Segoe UI",13,QtGui.QFont.Bold)); title.setStyleSheet("color:#F9FAFB; background:transparent;")
        hl.addWidget(title); hl.addStretch(); root.addWidget(header)

        # Reprint mode banner
        if self._reprint_mode:
            banner = QLabel("Re-print Mode — Select a transaction to re-print for free. The customer will not be charged.")
            banner.setWordWrap(True)
            banner.setStyleSheet("background:#EFF6FF; color:#1D4ED8; border-bottom:1px solid #BFDBFE; padding:10px 20px; font-size:12px; font-weight:bold;")
            root.addWidget(banner)

        subnav = QFrame(); subnav.setStyleSheet("QFrame { background:#FFFFFF; border-bottom:1px solid #E5E7EB; }"); subnav.setFixedHeight(48)
        snl = QHBoxLayout(subnav); snl.setContentsMargins(16,0,16,0); snl.setSpacing(4)
        self._nav_btns = {}
        for label, idx in [("Transactions", 0), ("My Tickets", 1)]:
            btn = QPushButton(label); btn.setCheckable(True)
            btn.setStyleSheet("QPushButton { background:transparent; color:#6B7280; border:none; border-bottom:2px solid transparent; padding:12px 20px; font-weight:bold; font-size:13px; } QPushButton:checked { color:#111827; border-bottom:2px solid #111827; } QPushButton:hover:!checked { color:#374151; }")
            btn.clicked.connect(lambda _, i=idx: self._switch(i)); self._nav_btns[idx] = btn; snl.addWidget(btn)
        snl.addStretch(); root.addWidget(subnav)
        self._stack = QtWidgets.QStackedWidget()
        self._txn_page    = _TxnPage(self, pos_window=self._pos, reprint_mode=self._reprint_mode)
        self._ticket_page = _TicketPage(self)
        self._stack.addWidget(self._txn_page); self._stack.addWidget(self._ticket_page)
        root.addWidget(self._stack, 1)
        footer = QWidget(); footer.setStyleSheet("background-color:#FFFFFF; border-top:1px solid #E5E7EB;"); footer.setFixedHeight(58)
        fl = QHBoxLayout(footer); fl.setContentsMargins(20,10,20,10)
        self._count_lbl = QLabel(""); self._count_lbl.setStyleSheet("color:#6B7280; font-size:12px;")
        close_btn = QPushButton("Close"); close_btn.setMinimumHeight(38)
        close_btn.setStyleSheet("QPushButton { background:#F3F4F6; color:#374151; border:none; padding:8px 28px; border-radius:6px; font-weight:bold; font-size:13px; } QPushButton:hover { background:#E5E7EB; }")
        close_btn.clicked.connect(self.accept)
        fl.addWidget(self._count_lbl); fl.addStretch(); fl.addWidget(close_btn); root.addWidget(footer)
        self._switch(0)

    def _switch(self, idx):
        self._stack.setCurrentIndex(idx)
        for i, btn in self._nav_btns.items(): btn.setChecked(i == idx)
        counts = {0: self._txn_page.count(), 1: self._ticket_page.count()}
        self._count_lbl.setText(f"{counts[idx]} {['transaction(s)','ticket(s)'][idx]}")


_TABLE_STYLE = """
    QTableWidget { background:#FFFFFF; gridline-color:#E5E7EB; border:none; }
    QTableWidget::item { padding:8px; color:#111827; background:#FFFFFF; border:none; }
    QTableWidget::item:selected { background:#EFF6FF; color:#1D4ED8; }
    QHeaderView::section { background-color:#111827; color:white;
        padding:10px; font-weight:bold; font-size:12px; min-height:36px; border:none; }
"""

def _make_table(cols):
    t = QtWidgets.QTableWidget()
    t.setColumnCount(len(cols)); t.setHorizontalHeaderLabels(cols)
    t.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
    t.setAlternatingRowColors(False); t.setStyleSheet(_TABLE_STYLE)
    t.verticalHeader().setVisible(False); t.verticalHeader().setDefaultSectionSize(44)
    t.setSortingEnabled(False); t.setFocusPolicy(QtCore.Qt.NoFocus)
    t.setEditTriggers(QtWidgets.QTableWidget.NoEditTriggers); t.setWordWrap(False)
    return t

def _make_search(placeholder):
    inp = QLineEdit(); inp.setPlaceholderText(placeholder); inp.setMinimumHeight(38)
    inp.setStyleSheet("QLineEdit { border:1.5px solid #E5E7EB; border-radius:6px; padding:8px 12px; font-size:13px; color:#111827; background-color:#F9FAFB; } QLineEdit:focus { border:1.5px solid #6B7280; background:#fff; }")
    return inp

def _set_item(table, ri, ci, text):
    item = QtWidgets.QTableWidgetItem(str(text))
    item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
    item.setTextAlignment(QtCore.Qt.AlignVCenter | QtCore.Qt.AlignLeft)
    table.setItem(ri, ci, item)


class _TxnPage(QWidget):
    def __init__(self, parent=None, pos_window=None, reprint_mode=False):
        super().__init__(parent); self._rows = []; self._visible_rows = []
        self._pos = pos_window
        self._reprint_mode = reprint_mode
        lay = QVBoxLayout(self); lay.setContentsMargins(16,12,16,12); lay.setSpacing(8)
        sr = QHBoxLayout(); sr.setSpacing(8)
        self._search = _make_search("Search by name, contact, ID, receipt number, or service\u2026")
        self._search.textChanged.connect(self._filter); sr.addWidget(self._search, 1)
        rb = QPushButton("\u21bb"); rb.setFixedSize(38,38)
        rb.setStyleSheet("QPushButton { background:#F3F4F6; color:#374151; border:1px solid #E5E7EB; border-radius:6px; font-size:16px; font-weight:bold; } QPushButton:hover { background:#E5E7EB; }")
        rb.clicked.connect(self._load); sr.addWidget(rb); lay.addLayout(sr)
        if reprint_mode:
            hint = QLabel("Select a transaction to re-print — customer will NOT be charged.")
            hint.setStyleSheet("color:#1D4ED8; font-size:11px; background:#EFF6FF; border:1px solid #BFDBFE; border-radius:5px; padding:5px 10px;")
        else:
            hint = QLabel("Click a row to view receipt  |  Use Load Order to re-charge at normal price")
            hint.setStyleSheet("color:#6B7280; font-size:11px; background:#F9FAFB; border:1px solid #E5E7EB; border-radius:5px; padding:5px 10px;")
        lay.addWidget(hint)
        cols = ["ID","Receipt No","Customer","Contact","Service(s)","Amount","Payment","Date","Status",""]
        self._table = _make_table(cols)
        self._table.horizontalHeader().setSectionResizeMode(9, QtWidgets.QHeaderView.Fixed)
        self._table.setColumnWidth(9, 110)
        self._table.setSelectionMode(QtWidgets.QTableWidget.SingleSelection)
        self._table.setSelectionBehavior(QtWidgets.QTableWidget.SelectRows)
        self._table.cellClicked.connect(self._on_row_click); lay.addWidget(self._table)
        self._load()

    def _load(self):
        conn = _connect()
        if conn is None: return
        try:
            cur = conn.cursor()
            cur.execute("""
                SELECT t.id,
                    COALESCE((SELECT r.receipt_number FROM receipts r
                        WHERE r.transaction_id=t.id ORDER BY r.issue_at DESC LIMIT 1), '\u2014'),
                    t.customer_name, COALESCE(t.contact_number,'\u2014'),
                    COALESCE((SELECT GROUP_CONCAT(s.name ORDER BY s.name SEPARATOR ', ')
                        FROM transactions_items ti JOIN services s ON ti.service_id=s.id
                        WHERE ti.transaction_id=t.id),'N/A'),
                    t.total_amount, COALESCE(t.payment_method,'Cash'),
                    t.transaction_date, t.status
                FROM transactions t WHERE t.is_archived=0
                ORDER BY t.transaction_date DESC
            """)
            self._rows = cur.fetchall()
        except Exception: self._rows = []
        finally: conn.close()
        self._render(self._rows)

    def _do_reprint(self, txn_id, customer_name, contact_number):
        """Free re-print — from ticket flow, no charge."""
        reply = QMessageBox.question(self, "Confirm Free Re-print",
            f"Issue a FREE re-print for transaction #{txn_id}?\n"
            f"Customer: {customer_name}\n\n"
            "Total will be ₱0.00 — no charge to the customer.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if reply != QMessageBox.Yes: return
        self._pos.load_reprint_order(txn_id, customer_name, contact_number)
        p = self.parent()
        while p:
            if isinstance(p, ViewHistoryDialog): p.accept(); break
            p = p.parent() if hasattr(p, 'parent') else None

    def _do_load_order(self, txn_id, customer_name, contact_number):
        """Normal re-order — customer pays again at original price."""
        reply = QMessageBox.question(self, "Load Order",
            f"Load transaction #{txn_id} into the current bill?\n"
            f"Customer: {customer_name}\n\n"
            "The customer will pay the normal price.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if reply != QMessageBox.Yes: return
        self._pos.load_order_from_transaction(txn_id)
        p = self.parent()
        while p:
            if isinstance(p, ViewHistoryDialog): p.accept(); break
            p = p.parent() if hasattr(p, 'parent') else None

    def _render(self, rows):
        self._visible_rows = list(rows)
        self._table.setRowCount(len(rows))
        for ri, row in enumerate(rows):
            for ci, val in enumerate(row[:9]):
                text = f"\u20b1{float(val):,.2f}" if ci == 5 else str(val) if val else "\u2014"
                _set_item(self._table, ri, ci, text)
            if self._pos is None: continue
            payment_method = str(row[6]) if row[6] else ""
            if payment_method == "Reprint": continue  # skip already-reprinted rows
            tid = int(row[0])
            cname = str(row[2])
            ccontact = str(row[3]) if row[3] and str(row[3]) != "\u2014" else None
            if self._reprint_mode:
                # Free re-print — from ticket flow
                btn = QPushButton("Re-print")
                btn.setFixedHeight(28)
                btn.setStyleSheet(
                    "QPushButton { background:#1D4ED8; color:white; border:none; "
                    "border-radius:5px; font-size:11px; font-weight:bold; padding:0 8px; } "
                    "QPushButton:hover { background:#1E40AF; }"
                )
                btn.clicked.connect(lambda _, t=tid, n=cname, c=ccontact: self._do_reprint(t, n, c))
            else:
                # Normal re-order — customer pays again
                btn = QPushButton("Load Order")
                btn.setFixedHeight(28)
                btn.setStyleSheet(
                    "QPushButton { background:#374151; color:white; border:none; "
                    "border-radius:5px; font-size:11px; font-weight:bold; padding:0 8px; } "
                    "QPushButton:hover { background:#111827; }"
                )
                btn.clicked.connect(lambda _, t=tid, n=cname, c=ccontact: self._do_load_order(t, n, c))
            cell = QWidget(); cl = QHBoxLayout(cell); cl.setContentsMargins(4,4,4,4)
            cl.addWidget(btn); self._table.setCellWidget(ri, 9, cell)

    def _do_reprint(self, txn_id, customer_name, contact_number):
        reply = QMessageBox.question(self, "Confirm Re-print",
            f"Issue a free re-print for transaction #{txn_id}?\n"
            f"Customer: {customer_name}\n\n"
            "Total will be ₱0.00 — no charge.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if reply != QMessageBox.Yes:
            return
        self._pos.load_reprint_order(txn_id, customer_name, contact_number)
        p = self.parent()
        while p:
            if isinstance(p, ViewHistoryDialog):
                p.accept(); break
            p = p.parent() if hasattr(p, 'parent') else None

    def _filter(self, text):
        text = text.strip().lower()
        filtered = self._rows if not text else [r for r in self._rows
            if text in str(r[0]).lower()
            or text in str(r[1]).lower()
            or text in str(r[2]).lower()
            or text in str(r[3] or "").lower()
            or text in str(r[4]).lower()]
        self._render(filtered)

    def _on_row_click(self, row_idx, col):
        if col == 9: return
        if row_idx >= len(self._visible_rows): return
        row = self._visible_rows[row_idx]; txn_id = int(row[0])
        conn = _connect()
        if conn is None: return
        try:
            cur = conn.cursor()
            cur.execute("SELECT receipt_number, issue_at FROM receipts WHERE transaction_id=%s ORDER BY issue_at DESC LIMIT 1", (txn_id,))
            receipt = cur.fetchone()
        except Exception: receipt = None
        finally: conn.close()
        if receipt is None:
            QMessageBox.information(self, "No Receipt", f"No receipt found for transaction #{txn_id}."); return
        dlg = _ReceiptPreviewDialog(str(receipt[0]), txn_id, str(receipt[1]), self); dlg.exec_()

    def count(self): return len(self._rows)


class _TicketPage(QWidget):
    STATUS_COLORS = {"Open":("#E74C3C","#FDEDEC"),"In Progress":("#E67E22","#FEF9E7"),
                     "Closed":("#27AE60","#EAFAF1"),"Resolved":("#27AE60","#EAFAF1")}
    def __init__(self, parent=None):
        super().__init__(parent); self._rows = []
        lay = QVBoxLayout(self); lay.setContentsMargins(16,12,16,12); lay.setSpacing(8)
        # Search bar for filtering tickets
        sr = QHBoxLayout(); sr.setSpacing(8)
        self._search = _make_search("Search tickets by subject or status\u2026")
        self._search.textChanged.connect(self._filter); sr.addWidget(self._search, 1)
        rb = QPushButton("\u21bb"); rb.setFixedSize(38,38)
        rb.setStyleSheet("QPushButton { background:#F3F4F6; color:#374151; border:1px solid #E5E7EB; border-radius:6px; font-size:16px; font-weight:bold; } QPushButton:hover { background:#E5E7EB; }")
        rb.clicked.connect(self._load); sr.addWidget(rb)
        lay.addLayout(sr)
        self._table = _make_table(["ID","Subject","Status","Date"]); lay.addWidget(self._table)
        self._ph = QLabel("No tickets found.")
        self._ph.setAlignment(QtCore.Qt.AlignCenter)
        self._ph.setStyleSheet("color:#9CA3AF; font-size:13px; padding:40px;")
        self._ph.hide(); lay.addWidget(self._ph)
        self._load()

    def _load(self):
        conn = _connect()
        if conn is None: return
        try:
            cur = conn.cursor()
            cur.execute("SELECT id,subject,status,created_at FROM tickets WHERE is_archived=0 ORDER BY created_at DESC")
            self._rows = cur.fetchall()
        except Exception: self._rows = []
        finally: conn.close()
        self._render(self._rows)

    def _filter(self, text):
        text = text.strip().lower()
        filtered = self._rows if not text else [
            r for r in self._rows
            if text in str(r[1]).lower() or text in str(r[2]).lower()
        ]
        self._render(filtered)

    def _render(self, rows):
        self._table.setRowCount(len(rows))
        if not rows:
            self._ph.show(); return
        self._ph.hide()
        for ri, row in enumerate(rows):
            _set_item(self._table, ri, 0, str(row[0]))
            _set_item(self._table, ri, 1, str(row[1]))
            status = str(row[2]); fg, bg = self.STATUS_COLORS.get(status, ("#6B7280","#F3F4F6"))
            lbl = QLabel(status); lbl.setAlignment(QtCore.Qt.AlignCenter)
            lbl.setStyleSheet(f"QLabel {{ background-color:{bg}; color:{fg}; border:1px solid {fg}; border-radius:10px; padding:3px 8px; font-weight:bold; font-size:11px; }}")
            w = QWidget(); wl = QHBoxLayout(w); wl.setContentsMargins(6,4,6,4); wl.addWidget(lbl)
            self._table.setCellWidget(ri, 2, w)
            _set_item(self._table, ri, 3, str(row[3]))

    def count(self): return len(self._rows)


class _ReceiptPreviewDialog(QDialog):
    def __init__(self, receipt_number, transaction_id, issue_at, parent=None):
        super().__init__(parent)
        self._receipt_number = receipt_number; self._transaction_id = transaction_id; self._issue_at = issue_at
        self.setWindowTitle(f"Receipt \u2014 {receipt_number}"); self.setFixedSize(480,600)
        self.setWindowFlags(QtCore.Qt.Dialog | QtCore.Qt.WindowCloseButtonHint)
        self._build_ui(); self._load()

    def _build_ui(self):
        self.setStyleSheet("QDialog { background-color: #FAFAFA; }")
        root = QVBoxLayout(self); root.setContentsMargins(0,0,0,0); root.setSpacing(0)
        header = QFrame(); header.setStyleSheet("QFrame { background-color: #111827; }"); header.setFixedHeight(56)
        hl = QHBoxLayout(header); hl.setContentsMargins(20,0,20,0)
        title = QLabel(f"Receipt  {self._receipt_number}"); title.setFont(QtGui.QFont("Segoe UI",13,QtGui.QFont.Bold)); title.setStyleSheet("color:#F9FAFB; background:transparent;")
        hl.addWidget(title); hl.addStretch(); root.addWidget(header)
        self.receipt_box = QTextEdit(); self.receipt_box.setReadOnly(True)
        self.receipt_box.setStyleSheet("QTextEdit { background:#FFFFFF; border:none; font-size:11pt; font-family:\"Courier New\"; color:#111827; padding:18px 20px; }")
        root.addWidget(self.receipt_box, 1)
        footer = QWidget(); footer.setStyleSheet("background-color:#FFFFFF; border-top:1px solid #E5E7EB;"); footer.setFixedHeight(60)
        fl = QHBoxLayout(footer); fl.setContentsMargins(20,10,20,10); fl.setSpacing(8)
        reprint_btn = QPushButton("Reprint"); reprint_btn.setMinimumHeight(40)
        reprint_btn.setStyleSheet("QPushButton { background:#111827; color:#fff; border:none; padding:8px 20px; border-radius:6px; font-weight:bold; font-size:13px; } QPushButton:hover { background:#374151; }")
        reprint_btn.clicked.connect(self._reprint); fl.addWidget(reprint_btn); fl.addStretch()
        close_btn = QPushButton("Close"); close_btn.setMinimumHeight(40)
        close_btn.setStyleSheet("QPushButton { background:#F3F4F6; color:#374151; border:none; padding:8px 28px; border-radius:6px; font-weight:bold; font-size:13px; } QPushButton:hover { background:#E5E7EB; }")
        close_btn.clicked.connect(self.accept); fl.addWidget(close_btn); root.addWidget(footer)

    def _reprint(self):
        try:
            from PyQt5.QtPrintSupport import QPrinter, QPrintDialog
            from PyQt5.QtGui import QTextDocument
            printer = QPrinter(QPrinter.HighResolution)
            if QPrintDialog(printer, self).exec_() == QPrintDialog.Accepted:
                doc = QTextDocument(); doc.setPlainText(self.receipt_box.toPlainText()); doc.print_(printer)
        except Exception as e:
            QMessageBox.critical(self, "Print Error", str(e))

    def _load(self):
        conn = _connect()
        if conn is None: self.receipt_box.setPlainText("Could not connect."); return
        try:
            cur = conn.cursor()
            cur.execute("SELECT customer_name,contact_number,payment_amount,change_amount,payment_method FROM transactions WHERE id=%s", (self._transaction_id,))
            txn = cur.fetchone()
            if txn is None: self.receipt_box.setPlainText("Transaction not found."); return
            cname, ccontact, pamount, camount, pmethod = txn
            cur.execute("SELECT s.name,ti.quantity,ti.unit_price FROM transactions_items ti JOIN services s ON ti.service_id=s.id WHERE ti.transaction_id=%s", (self._transaction_id,))
            items = cur.fetchall()
            self.receipt_box.setPlainText(self._format(items, float(pamount), float(camount),
                str(pmethod or "Cash"), str(cname or "Walk-in Customer"), str(ccontact) if ccontact else None))
        except Exception as e: self.receipt_box.setPlainText(f"Error:\n{e}")
        finally: conn.close()

    def _format(self, items, payment, change, pm, cname, ccontact):
        W = 42
        try:
            from datetime import datetime as _dt
            date_str = _dt.strptime(self._issue_at[:19], "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d  %H:%M:%S")
        except: date_str = self._issue_at
        is_reprint = (pm == "Reprint" or self._receipt_number.startswith("RE-"))
        if is_reprint:
            lines = ["="*W, "     *** RE-PRINT — NO CHARGE ***", "="*W,
                     f"  Receipt : {self._receipt_number}", f"  Date    : {date_str}",
                     f"  Customer: {cname}", f"  Note    : Re-printed by admin"]
        else:
            lines = ["="*W,"       PRINT SHOP RECEIPT","="*W,
                     f"  Receipt : {self._receipt_number}", f"  Date    : {date_str}", f"  Customer: {cname}"]
            if ccontact: lines.append(f"  Contact : {ccontact}")
            lines.append(f"  Method  : {pm}")
        lines += ["="*W, f"  {'ITEM':<20} {'QTY':>4}  {'AMOUNT':>8}", "-"*W]
        subtotal = 0.0
        for name, qty, up in items:
            lt = float(up)*int(qty); subtotal += lt; lines.append(f"  {name:<20} x{qty:>2}  \u20b1{lt:>7.2f}")
        lines += ["-"*W, f"  {'TOTAL':<26} \u20b1{subtotal:>7.2f}"]
        if is_reprint:
            lines += [f"  {'AMOUNT CHARGED':<26} \u20b10.00", "="*W,
                      "   Re-printed — customer did not pay again.", "="*W]
        elif pm == "GCash": lines.append(f"  {'GCASH PAYMENT':<26} \u20b1{payment:>7.2f}")
        else: lines += [f"  {'PAYMENT':<26} \u20b1{payment:>7.2f}", f"  {'CHANGE':<26} \u20b1{change:>7.2f}"]
        if not is_reprint: lines += ["="*W,"    Thank you for your business!","="*W]
        return "\n".join(lines)


# ======================================================================
#  RECEIPT PREVIEW DIALOG
# ======================================================================
class ReceiptPreviewDialog(QDialog):
    """Shows the receipt for confirmation before sending to printer."""
    def __init__(self, receipt_text: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Receipt Preview")
        self.setFixedSize(480, 620)
        self.setWindowFlags(QtCore.Qt.Dialog | QtCore.Qt.WindowCloseButtonHint)
        self._receipt_text = receipt_text
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("QDialog { background-color: #FAFAFA; }")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header
        header = QFrame()
        header.setStyleSheet("QFrame { background-color: #111827; }")
        header.setFixedHeight(56)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(20, 0, 20, 0)
        title = QLabel("Receipt Preview")
        title.setFont(QtGui.QFont("Segoe UI", 13, QtGui.QFont.Bold))
        title.setStyleSheet("color: #F9FAFB; background: transparent;")
        hint = QLabel("Review before printing")
        hint.setStyleSheet("color: #9CA3AF; font-size: 11px; background: transparent;")
        hl.addWidget(title)
        hl.addStretch()
        hl.addWidget(hint)
        root.addWidget(header)

        # Receipt text
        self._box = QTextEdit()
        self._box.setReadOnly(True)
        self._box.setPlainText(self._receipt_text)
        self._box.setStyleSheet("""
            QTextEdit { background: #FFFFFF; border: none;
                font-size: 11pt; font-family: "Courier New";
                color: #111827; padding: 18px 20px; }
        """)
        root.addWidget(self._box, 1)

        # Footer
        footer = QWidget()
        footer.setStyleSheet("background: #FFFFFF; border-top: 1px solid #E5E7EB;")
        footer.setFixedHeight(62)
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(20, 10, 20, 10)
        fl.setSpacing(8)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setMinimumHeight(40)
        cancel_btn.setStyleSheet("""
            QPushButton { background: #F3F4F6; color: #374151; border: none;
                padding: 8px 24px; border-radius: 6px; font-weight: bold; font-size: 13px; }
            QPushButton:hover { background: #E5E7EB; }
        """)
        cancel_btn.clicked.connect(self.reject)

        print_btn = QPushButton("Print Receipt")
        print_btn.setMinimumHeight(40)
        print_btn.setStyleSheet("""
            QPushButton { background: #111827; color: white; border: none;
                padding: 8px 28px; border-radius: 6px; font-weight: bold; font-size: 13px; }
            QPushButton:hover { background: #374151; }
        """)
        print_btn.clicked.connect(self._do_print)

        fl.addWidget(cancel_btn)
        fl.addStretch()
        fl.addWidget(print_btn)
        root.addWidget(footer)

    def _do_print(self):
        try:
            from PyQt5.QtPrintSupport import QPrinter, QPrintDialog
            from PyQt5.QtGui import QTextDocument
            printer = QPrinter(QPrinter.HighResolution)
            if QPrintDialog(printer, self).exec_() == QPrintDialog.Accepted:
                doc = QTextDocument()
                doc.setPlainText(self._receipt_text)
                doc.print_(printer)
                self.accept()
        except Exception:
            QMessageBox.critical(self, "Print Error", traceback.format_exc())


# ======================================================================
#  ENTRY POINT
# ======================================================================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setWindowIcon(QtGui.QIcon("icons/logo.png"))
    win = PrintShopApp()
    win.show()
    sys.exit(app.exec_())