"""Helles/dunkles Stylesheet im Stil der anderen Florian-Apps."""

LIGHT = """
QWidget { background: #f6f7f9; color: #202428; }
QTabWidget::pane { border: 1px solid #d5d9de; border-radius: 8px; background: #ffffff; }
QTabBar::tab { padding: 8px 16px; background: #e9ecef; border: 1px solid #d5d9de;
               border-bottom: none; border-top-left-radius: 6px; border-top-right-radius: 6px; }
QTabBar::tab:selected { background: #ffffff; font-weight: bold; }
QPushButton { background: #2d7ff9; color: white; border-radius: 6px; padding: 7px 14px; }
QPushButton:hover { background: #1f6bdb; }
QPushButton:disabled { background: #b9c2cc; }
QLineEdit, QComboBox, QSpinBox { background: #ffffff; border: 1px solid #cdd3da;
                                 border-radius: 6px; padding: 6px 8px; }
QTableWidget { background: #ffffff; alternate-background-color: #f0f3f7; }
QHeaderView::section { background: #e9ecef; padding: 6px; border: 1px solid #d5d9de; }
QLabel { background: transparent; }
"""

DARK = """
QWidget { background: #1e2227; color: #e6e9ed; }
QTabWidget::pane { border: 1px solid #343b43; border-radius: 8px; background: #242a30; }
QTabBar::tab { padding: 8px 16px; background: #2b3239; border: 1px solid #343b43;
               border-bottom: none; border-top-left-radius: 6px; border-top-right-radius: 6px; }
QTabBar::tab:selected { background: #242a30; font-weight: bold; }
QPushButton { background: #3d8bfd; color: white; border-radius: 6px; padding: 7px 14px; }
QPushButton:hover { background: #2f78e8; }
QPushButton:disabled { background: #4a525b; color: #9aa3ac; }
QLineEdit, QComboBox, QSpinBox { background: #2b3239; border: 1px solid #3d4650;
                                 border-radius: 6px; padding: 6px 8px; color: #e6e9ed; }
QTableWidget { background: #242a30; alternate-background-color: #2b3239; }
QHeaderView::section { background: #2b3239; padding: 6px; border: 1px solid #3d4650; }
QLabel { background: transparent; }
"""

REGIONS = ("eu", "eu-w", "us", "us-e", "cn", "in", "sg")
