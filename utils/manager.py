class ThemeManager:
    IS_DARK = True

    DARK_THEME = """
        QWidget {
            background-color: #090E1A;
            color: #F1F5F9;
            font-family: 'Segoe UI', -apple-system, Arial, sans-serif;
            font-size: 13px;
        }
        QFrame {
            background-color: #111827;
            border-radius: 14px;
            border: 1px solid #1E293B;
        }
        QLabel {
            color: #F1F5F9;
            background: transparent;
            border: none;
        }
        QPushButton {
            background-color: #1E293B;
            color: #F1F5F9;
            border: 1px solid #334155;
            border-radius: 8px;
            padding: 6px 14px;
            font-weight: 600;
        }
        QPushButton:hover {
            background-color: #26354D;
            border-color: #475569;
        }
        QTableWidget {
            background-color: #0F172A;
            alternate-background-color: #131C31;
            color: #E2E8F0;
            gridline-color: #1E293B;
            border: 1px solid #1E293B;
            border-radius: 10px;
            outline: none;
        }
        QTableWidget::item {
            color: #E2E8F0;
            padding: 8px 12px;
            border-bottom: 1px solid #1A2438;
        }
        QTableWidget::item:selected {
            background-color: rgba(56, 189, 248, 0.16);
            color: #F8FAFC;
        }
        QHeaderView::section {
            background-color: #0B1222;
            color: #94A3B8;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.4px;
            border: none;
            border-bottom: 1px solid #1E293B;
            padding: 10px 12px;
        }
        QLineEdit, QComboBox, QDateEdit {
            background-color: #0B1222;
            color: #F1F5F9;
            border: 1px solid #334155;
            border-radius: 8px;
            padding: 7px 10px;
        }
        QLineEdit:focus, QComboBox:focus, QDateEdit:focus {
            border: 1px solid #38BDF8;
        }
        QComboBox::drop-down {
            border: none;
            width: 24px;
        }
        QComboBox QAbstractItemView {
            background-color: #111827;
            color: #F1F5F9;
            border: 1px solid #334155;
            selection-background-color: #1D4ED8;
            outline: none;
        }
        QScrollBar:vertical {
            background: transparent;
            width: 8px;
            margin: 0px;
        }
        QScrollBar::handle:vertical {
            background: #334155;
            border-radius: 4px;
            min-height: 24px;
        }
        QScrollBar::handle:vertical:hover {
            background: #475569;
        }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0px;
        }
        QCalendarWidget QWidget {
            background-color: #111827;
            color: #F1F5F9;
        }
        QCalendarWidget QAbstractItemView:enabled {
            background-color: #090E1A;
            color: #F1F5F9;
            selection-background-color: #10B981;
            selection-color: #FFFFFF;
        }
    """

    @classmethod
    def apply_dark_theme(cls, widget):
        widget.setStyleSheet(cls.DARK_THEME)
