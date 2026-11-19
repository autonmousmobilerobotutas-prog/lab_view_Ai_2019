"""A small, centralized desktop theme with system/light/dark choices."""
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QWidget


def apply_theme(widget: QWidget, choice: str = "system") -> None:
    dark = choice == "dark" or (
        choice == "system"
        and QApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128
    )
    bg, surface, text, border, muted = (
        ("#151c26", "#202b39", "#edf3fa", "#40516a", "#b6c6d9") if dark
        else ("#f2f5f9", "#ffffff", "#182b43", "#cbd6e3", "#53677f")
    )
    palette = widget.palette()
    palette.setColor(QPalette.ColorRole.Link, "#81c5ff" if dark else "#145d9e")
    palette.setColor(QPalette.ColorRole.LinkVisited, "#c1adff" if dark else "#633897")
    widget.setPalette(palette)
    widget.setStyleSheet(f"""
        QWidget {{ color: {text}; font-family: 'Segoe UI'; font-size: 13px; }}
        QMainWindow, QDialog {{ background: {bg}; }}
        QLabel#app_title {{ font-size: 19px; font-weight: 700; }}
        QLabel#subtitle {{ color: {muted}; }}
        QTreeWidget, QTableWidget, QListWidget, QPlainTextEdit, QLineEdit, QSpinBox {{
            background: {surface}; border: 1px solid {border}; border-radius: 5px;
            padding: 5px; selection-background-color: #2468ab; selection-color: white;
        }}
        QSpinBox {{ min-width: 48px; padding-right: 16px; }}
        QTreeWidget::item, QListWidget::item {{ padding: 5px; }}
        QPushButton, QComboBox {{ background: {surface}; border: 1px solid {border};
            border-radius: 5px; min-height: 28px; padding: 3px 10px; }}
        QPushButton:hover {{ border-color: #2478bd; }}
        QPushButton:focus, QLineEdit:focus, QPlainTextEdit:focus {{ border: 2px solid #2478bd; }}
        QPushButton:disabled {{ color: {muted}; background: {bg}; }}
        QPushButton#primary {{ background: #2468ab; color: white; border-color: #2468ab; }}
        QPushButton:checked {{ background: #2468ab; color: white; }}
        QPushButton#engineeringCard {{ min-height: 62px; border-radius: 9px;
            text-align: left; padding-left: 12px; font-weight: 600; }}
        QTextBrowser {{ background: {surface}; border: 1px solid {border};
            border-radius: 8px; padding: 10px; }}
        QGroupBox {{ border: 1px solid {border}; border-radius: 6px; margin-top: 12px;
            padding: 12px 4px 4px; font-weight: 600; }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 8px; padding: 0 4px; }}
        QTabWidget::pane {{ border: 1px solid {border}; border-radius: 5px; background: {bg}; }}
        QTabBar::tab {{ padding: 9px 14px; background: {bg}; color: {muted}; }}
        QTabBar::tab:selected {{ background: {surface}; color: {text}; border-bottom: 2px solid #2478bd; }}
        QHeaderView::section {{ background: {bg}; padding: 6px; border: none; }}
        QTableCornerButton::section {{ background: {bg}; border: none; }}
        QSplitter::handle {{ background: {border}; }}
        QStatusBar {{ background: {surface}; color: {muted}; }}
    """)
