import sys
import os
from PyQt5 import QtWidgets
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QFrame, QGraphicsDropShadowEffect
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon, QColor

# Setup paths
current_dir = os.path.dirname(os.path.abspath(__file__))
admin_dir = os.path.join(current_dir, "Admin")
pos_dir = os.path.join(current_dir, "Py_Try")

for path in [current_dir, admin_dir, pos_dir]:
    if path not in sys.path:
        sys.path.insert(0, path)

from admin_login import LoginWindow   # type: ignore
from main import PrintShopApp         # type: ignore


class LandingPage(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("TrackMyPrint - Welcome")
        self.setFixedSize(900, 600)
        self.setWindowFlags(Qt.Window | Qt.WindowCloseButtonHint)

        screen = QtWidgets.QDesktopWidget().screenGeometry()
        size = self.geometry()
        self.move(
            (screen.width() - size.width()) // 2,
            (screen.height() - size.height()) // 2
        )

        self._init_ui()
        self._apply_styles()

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.bg_frame = QFrame()
        self.bg_frame.setObjectName("bg_frame")
        bg_layout = QVBoxLayout(self.bg_frame)
        bg_layout.setContentsMargins(60, 20, 60, 40)
        bg_layout.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.bg_frame)

        header_layout = QVBoxLayout()
        header_layout.setAlignment(Qt.AlignCenter)
        header_layout.setSpacing(5)

        self.title_label = QLabel("TrackMyPrint")
        self.title_label.setObjectName("main_title")
        self.title_label.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(self.title_label)

        self.subtitle_label = QLabel("NEXT-GEN PRINT MANAGEMENT")
        self.subtitle_label.setObjectName("sub_title")
        self.subtitle_label.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(self.subtitle_label)

        bg_layout.addStretch(1)
        bg_layout.addLayout(header_layout)
        bg_layout.addSpacing(70)

        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(40)
        buttons_layout.setAlignment(Qt.AlignCenter)

        self.pos_card = self._create_card(
            "POS SYSTEM",
            "Execute and manage walk-in print transactions with ease.",
            self._launch_pos
        )
        buttons_layout.addWidget(self.pos_card)

        self.admin_card = self._create_card(
            "ADMIN PORTAL",
            "Configure services, manage accounts, and view analytics.",
            self._launch_admin
        )
        buttons_layout.addWidget(self.admin_card)

        bg_layout.addLayout(buttons_layout)
        bg_layout.addStretch(1)

        footer_label = QLabel("SYSTEM VERSION 1.0 • BASCO, PEREZ, ADRIANO, HISTORILLO, PORE, SALVIO, CRISOSTOMO")
        footer_label.setObjectName("footer_text")
        footer_label.setAlignment(Qt.AlignCenter)
        bg_layout.addWidget(footer_label)

    def _create_card(self, title, desc, callback):
        card = QFrame()
        card.setObjectName("action_card")
        card.setFixedSize(320, 240)
        card.setCursor(Qt.PointingHandCursor)

        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(30)
        shadow.setXOffset(0)
        shadow.setYOffset(15)
        shadow.setColor(QColor(0, 0, 0, 80))
        card.setGraphicsEffect(shadow)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(30, 40, 30, 40)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(15)

        title_lbl = QLabel(title)
        title_lbl.setObjectName("card_title")
        title_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_lbl)

        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background-color: rgba(255, 255, 255, 0.2); margin: 5px 40px;")
        layout.addWidget(line)

        desc_lbl = QLabel(desc)
        desc_lbl.setObjectName("card_desc")
        desc_lbl.setAlignment(Qt.AlignCenter)
        desc_lbl.setWordWrap(True)
        layout.addWidget(desc_lbl)

        card.mousePressEvent = lambda e: callback()

        return card

    def _apply_styles(self):
        self.setStyleSheet("""
            #bg_frame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #04090c, stop:0.4 #0a1921, stop:1 #112d39);
            }
            #main_title {
                color: #ffffff;
                font-family: 'Segoe UI', 'Outfit', sans-serif;
                font-size: 52px;
                font-weight: 900;
                letter-spacing: -1px;
            }
            #sub_title {
                color: rgba(255, 255, 255, 0.5);
                font-family: 'Segoe UI Semibold', Arial;
                font-size: 13px;
                letter-spacing: 4px;
                margin-top: -10px;
            }
            #action_card {
                background-color: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 24px;
            }
            #action_card:hover {
                background-color: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.25);
            }
            #card_title {
                color: #ffffff;
                font-size: 18px;
                font-weight: 800;
                letter-spacing: 2px;
                background: transparent;
            }
            #card_desc {
                color: rgba(255, 255, 255, 0.6);
                font-size: 13px;
                line-height: 1.5;
                background: transparent;
            }
            #footer_text {
                color: rgba(255, 255, 255, 0.3);
                font-family: 'Segoe UI Semibold';
                font-size: 10px;
                letter-spacing: 2px;
            }
        """)

    def _launch_pos(self):
        self.pos_window = PrintShopApp(landing_page=self)
        self.pos_window.show()
        self.hide()

    def _launch_admin(self):
        self.admin_window = LoginWindow(landing_page=self)
        self.admin_window.show()
        self.hide()


if __name__ == "__main__":
    app = QApplication(sys.argv)

    icon_path = os.path.join(pos_dir, "icons", "logo.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    window = LandingPage()
    window.show()
    sys.exit(app.exec_())