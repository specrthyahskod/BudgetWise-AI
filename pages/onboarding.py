from PyQt5.QtWidgets import (
    QDialog, QStackedWidget, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QDoubleSpinBox, QSpinBox,
    QProgressBar, QFrame, QGridLayout
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from utils.currency_service import WORLD_COUNTRIES

COUNTRY_METRIC_PRESETS = {
    "Australia 🇦🇺": {"wage": 24.10, "shift_hrs": 6.0, "visa_limit": 48, "currency": "AUD ($)", "rent_bench": 350.0},
    "USA 🇺🇸": {"wage": 15.00, "shift_hrs": 4.0, "visa_limit": 40, "currency": "USD ($)", "rent_bench": 450.0},
    "UK 🇬🇧": {"wage": 11.44, "shift_hrs": 4.0, "visa_limit": 40, "currency": "GBP (£)", "rent_bench": 300.0},
    "Canada 🇨🇦": {"wage": 17.30, "shift_hrs": 5.0, "visa_limit": 48, "currency": "CAD ($)", "rent_bench": 380.0},
    "New Zealand 🇳🇿": {"wage": 23.15, "shift_hrs": 5.0, "visa_limit": 40, "currency": "NZD ($)", "rent_bench": 280.0},
    "Germany 🇩🇪": {"wage": 12.82, "shift_hrs": 4.0, "visa_limit": 40, "currency": "EUR (€)", "rent_bench": 320.0},
    "Ireland 🇮🇪": {"wage": 12.70, "shift_hrs": 4.0, "visa_limit": 40, "currency": "EUR (€)", "rent_bench": 340.0},
}

STEP_TITLES = ("1 · Study", "2 · Work", "3 · Budget", "4 · Launch")


class StudentOnboardingWizard(QDialog):
    """Sleek 4-step student onboarding wizard (replaces the old 16-screen flow)."""

    def __init__(self, username, parent=None):
        super().__init__(parent)
        self.username = username
        self.setWindowTitle("Welcome to BudgetWise AI")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(700, 560)

        self.user_answers = {}
        self.step_pills = []
        self.init_ui()

    def init_ui(self):
        container = QFrame(self)
        container.setGeometry(0, 0, 700, 560)
        container.setStyleSheet("""
            QFrame#RootCard {
                background-color: #0B1222;
                border: 1px solid #293855;
                border-radius: 20px;
            }
            QLabel { color: #F1F5F9; background: transparent; border: none; }
            QLabel.FieldLabel {
                color: #94A3B8;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 0.4px;
            }
            QComboBox, QDoubleSpinBox, QSpinBox {
                background-color: #111827;
                color: #F8FAFC;
                border: 1px solid #293855;
                border-radius: 10px;
                padding: 8px 12px;
                font-size: 13px;
                min-height: 22px;
            }
            QComboBox:hover, QDoubleSpinBox:hover, QSpinBox:hover {
                border-color: #38BDF8;
            }
            QComboBox:focus, QDoubleSpinBox:focus, QSpinBox:focus {
                border-color: #38BDF8;
            }
            QComboBox::drop-down { border: none; width: 24px; }
            QComboBox QAbstractItemView {
                background-color: #111827;
                color: #F8FAFC;
                border: 1px solid #334155;
                selection-background-color: #2563EB;
            }
        """)
        container.setObjectName("RootCard")

        layout = QVBoxLayout(container)
        layout.setContentsMargins(32, 26, 32, 26)
        layout.setSpacing(16)

        # Header
        top_row = QHBoxLayout()
        brand_box = QVBoxLayout()
        brand_box.setSpacing(2)
        welcome = QLabel(f"Welcome, {self.username} 👋")
        welcome.setFont(QFont("Segoe UI", 17, QFont.Bold))
        sub = QLabel("Quick 30-second setup — you can change any of this later.")
        sub.setStyleSheet("color: #94A3B8; font-size: 12px;")
        brand_box.addWidget(welcome)
        brand_box.addWidget(sub)
        top_row.addLayout(brand_box)
        top_row.addStretch()

        self.btn_skip = QPushButton("Use Defaults")
        self.btn_skip.setFixedHeight(32)
        self.btn_skip.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #64748B;
                border: 1px solid #1E293B;
                border-radius: 8px;
                padding: 0 12px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover { color: #38BDF8; border-color: #38BDF8; }
        """)
        self.btn_skip.clicked.connect(self._finish_setup)
        top_row.addWidget(self.btn_skip)
        layout.addLayout(top_row)

        # Step Pills
        pills_row = QHBoxLayout()
        pills_row.setSpacing(8)
        for idx, text in enumerate(STEP_TITLES):
            pill = QLabel(text)
            pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pill.setFixedHeight(30)
            self.step_pills.append(pill)
            pills_row.addWidget(pill, 1)
        layout.addLayout(pills_row)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(1, 4)
        self.progress_bar.setValue(1)
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet("""
            QProgressBar { background-color: #1E293B; border-radius: 3px; border: none; }
            QProgressBar::chunk {
                background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #2563EB,stop:1 #10B981);
                border-radius: 3px;
            }
        """)
        layout.addWidget(self.progress_bar)

        # Stacked content
        self.steps_stack = QStackedWidget()
        self._build_steps()
        layout.addWidget(self.steps_stack, 1)

        # Navigation buttons
        nav = QHBoxLayout()
        self.btn_back = QPushButton("← Back")
        self.btn_back.setFixedHeight(40)
        self.btn_back.setMinimumWidth(110)
        self.btn_back.setStyleSheet("""
            QPushButton {
                background-color: #111827;
                color: #94A3B8;
                font-weight: 700;
                border-radius: 10px;
                border: 1px solid #293855;
            }
            QPushButton:hover:enabled { color: #F8FAFC; border-color: #475569; }
            QPushButton:disabled { opacity: 0.4; }
        """)
        self.btn_back.clicked.connect(self.prev_step)
        self.btn_back.setEnabled(False)

        self.btn_next = QPushButton("Continue →")
        self.btn_next.setFixedHeight(40)
        self.btn_next.setMinimumWidth(170)
        self.btn_next.setStyleSheet("""
            QPushButton {
                background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #2563EB,stop:1 #0EA5E9);
                color: #FFFFFF;
                font-weight: 700;
                border-radius: 10px;
                border: none;
                padding: 0 20px;
            }
            QPushButton:hover {
                background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #3B82F6,stop:1 #38BDF8);
            }
        """)
        self.btn_next.clicked.connect(self.next_step)

        nav.addWidget(self.btn_back)
        nav.addStretch()
        nav.addWidget(self.btn_next)
        layout.addLayout(nav)

        self._update_step_chrome(0)

    def _make_card_page(self, heading: str, subtitle: str):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 6, 0, 0)
        outer.setSpacing(14)

        h = QLabel(heading)
        h.setFont(QFont("Segoe UI", 14, QFont.Bold))
        s = QLabel(subtitle)
        s.setStyleSheet("color: #94A3B8; font-size: 12px;")
        s.setWordWrap(True)

        card = QFrame()
        card.setStyleSheet(
            "QFrame { background-color: #0F172A; border: 1px solid #1E293B; border-radius: 14px; }"
        )
        grid = QGridLayout(card)
        grid.setContentsMargins(20, 18, 20, 18)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(14)

        outer.addWidget(h)
        outer.addWidget(s)
        outer.addWidget(card)
        outer.addStretch()
        return page, grid

    def _field_label(self, text: str) -> QLabel:
        lbl = QLabel(text.upper())
        lbl.setProperty("class", "FieldLabel")
        lbl.setFont(QFont("Segoe UI", 8, QFont.Bold))
        lbl.setStyleSheet("color: #64748B; letter-spacing: 0.5px;")
        return lbl

    def _build_steps(self):
        # Step 1: Study Profile
        p1, g1 = self._make_card_page(
            "🌍  Where & what are you studying?",
            "Picking your destination automatically pre-fills minimum wage, visa hours, and rent presets.",
        )
        self.combo_dest = QComboBox()
        self.combo_dest.addItems(list(COUNTRY_METRIC_PRESETS.keys()) + ["Other International Destination 🌐"])
        self.combo_dest.currentTextChanged.connect(self.on_destination_selected)

        self.combo_origin = QComboBox()
        country_keys = [f"{c} {f}" for c, (f, _, _, _) in WORLD_COUNTRIES.items()]
        self.combo_origin.addItems(country_keys)
        if "India 🇮🇳" in country_keys:
            self.combo_origin.setCurrentText("India 🇮🇳")

        self.combo_degree = QComboBox()
        self.combo_degree.addItems([
            "Undergraduate / Bachelor's",
            "Postgraduate / Master's",
            "Doctorate / PhD",
            "Vocational / TAFE / Diploma",
            "High School / Foundation",
        ])

        self.combo_living = QComboBox()
        self.combo_living.addItems([
            "Shared Student Apartment",
            "Private Studio / Flat",
            "On-Campus Dormitory",
            "Homestay / Family",
            "Sublet / Temporary",
        ])

        g1.addWidget(self._field_label("Study Destination"), 0, 0)
        g1.addWidget(self._field_label("Home / Origin Country"), 0, 1)
        g1.addWidget(self.combo_dest, 1, 0)
        g1.addWidget(self.combo_origin, 1, 1)
        g1.addWidget(self._field_label("Degree Level"), 2, 0)
        g1.addWidget(self._field_label("Living Arrangement"), 2, 1)
        g1.addWidget(self.combo_degree, 3, 0)
        g1.addWidget(self.combo_living, 3, 1)
        self.steps_stack.addWidget(p1)

        # Step 2: Work & Visa Baseline
        p2, g2 = self._make_card_page(
            "💼  Work shifts & visa reference",
            "Used to estimate your accrued fortnightly budget and keep an eye on your work hours.",
        )
        self.spin_wage = QDoubleSpinBox()
        self.spin_wage.setRange(5.0, 150.0)
        self.spin_wage.setValue(24.10)
        self.spin_wage.setPrefix("$ ")
        self.spin_wage.setSuffix(" / hr")

        self.spin_shift = QDoubleSpinBox()
        self.spin_shift.setRange(1.0, 12.0)
        self.spin_shift.setValue(6.0)
        self.spin_shift.setSuffix(" hrs / shift")

        self.spin_visa = QSpinBox()
        self.spin_visa.setRange(0, 80)
        self.spin_visa.setValue(48)
        self.spin_visa.setSuffix(" hrs / fortnight")

        self.combo_transit = QComboBox()
        self.combo_transit.addItems([
            "Public Transit (Concession Bus/Train)",
            "Walking / Cycling",
            "Personal Car / Motorbike",
            "Rideshare / Uber",
        ])

        g2.addWidget(self._field_label("Hourly Wage"), 0, 0)
        g2.addWidget(self._field_label("Typical Shift Length"), 0, 1)
        g2.addWidget(self.spin_wage, 1, 0)
        g2.addWidget(self.spin_shift, 1, 1)
        g2.addWidget(self._field_label("Visa Work-Hour Reference"), 2, 0)
        g2.addWidget(self._field_label("Primary Commute"), 2, 1)
        g2.addWidget(self.spin_visa, 3, 0)
        g2.addWidget(self.combo_transit, 3, 1)
        self.steps_stack.addWidget(p2)

        # Step 3: Budget, Vault & Alerts
        p3, g3 = self._make_card_page(
            "🛡️  Savings vault & spending alerts",
            "Set a starting safety buffer and choose how early BudgetWise AI warns you.",
        )
        self.spin_rent = QDoubleSpinBox()
        self.spin_rent.setRange(0.0, 2000.0)
        self.spin_rent.setValue(300.0)
        self.spin_rent.setPrefix("$ ")
        self.spin_rent.setSuffix(" / wk")

        self.spin_vault_init = QDoubleSpinBox()
        self.spin_vault_init.setRange(0.0, 10000.0)
        self.spin_vault_init.setValue(300.0)
        self.spin_vault_init.setPrefix("$ ")

        self.spin_vault_target = QDoubleSpinBox()
        self.spin_vault_target.setRange(100.0, 20000.0)
        self.spin_vault_target.setValue(500.0)
        self.spin_vault_target.setPrefix("$ ")

        self.spin_burn_alert = QSpinBox()
        self.spin_burn_alert.setRange(50, 95)
        self.spin_burn_alert.setValue(80)
        self.spin_burn_alert.setSuffix("% of budget")

        self.combo_meals = QComboBox()
        self.combo_meals.addItems([
            "Budget Home-Cooking (Aldi / Coles specials)",
            "Balanced Cooking & Weekly Dining Out",
            "Frequent Takeout / Campus Cafes",
            "Meal Plan Provided",
        ])

        self.combo_ai_strict = QComboBox()
        self.combo_ai_strict.addItems([
            "Strict (EWMA Alpha 0.50 - High Vigilance)",
            "Standard (EWMA Alpha 0.35 - Balanced)",
            "Relaxed (EWMA Alpha 0.20 - Flexible)",
        ])
        self.combo_ai_strict.setCurrentIndex(1)

        g3.addWidget(self._field_label("Estimated Weekly Rent"), 0, 0)
        g3.addWidget(self._field_label("Starting Emergency Vault"), 0, 1)
        g3.addWidget(self.spin_rent, 1, 0)
        g3.addWidget(self.spin_vault_init, 1, 1)
        g3.addWidget(self._field_label("Emergency Target"), 2, 0)
        g3.addWidget(self._field_label("Spending Alert Threshold"), 2, 1)
        g3.addWidget(self.spin_vault_target, 3, 0)
        g3.addWidget(self.spin_burn_alert, 3, 1)
        g3.addWidget(self._field_label("Meal Style"), 4, 0)
        g3.addWidget(self._field_label("SafeSpend Sensitivity"), 4, 1)
        g3.addWidget(self.combo_meals, 5, 0)
        g3.addWidget(self.combo_ai_strict, 5, 1)
        self.steps_stack.addWidget(p3)

        # Step 4: Goal & Ready Summary
        p4, g4 = self._make_card_page(
            "🚀  You're all set!",
            "Pick your main goal for this semester and review your starting setup.",
        )
        self.combo_goal = QComboBox()
        self.combo_goal.addItems([
            "Build Emergency Savings Buffer",
            "Pay Upcoming Semester Tuition",
            "Cover Living Expenses Independently",
            "Travel & Holiday Fund",
        ])
        g4.addWidget(self._field_label("Primary Financial Goal"), 0, 0, 1, 2)
        g4.addWidget(self.combo_goal, 1, 0, 1, 2)

        self.lbl_summary = QLabel("")
        self.lbl_summary.setWordWrap(True)
        self.lbl_summary.setStyleSheet(
            "background-color: rgba(16, 185, 129, 0.1); border: 1px solid rgba(16, 185, 129, 0.35);"
            "border-radius: 10px; padding: 14px; color: #D1FAE5; font-size: 13px; line-height: 1.6;"
        )
        g4.addWidget(self.lbl_summary, 2, 0, 1, 2)
        self.steps_stack.addWidget(p4)

    def _update_step_chrome(self, idx: int):
        self.progress_bar.setValue(idx + 1)
        for i, pill in enumerate(self.step_pills):
            if i == idx:
                pill.setStyleSheet(
                    "background-color: rgba(56, 189, 248, 0.16); color: #38BDF8;"
                    "border: 1px solid rgba(56, 189, 248, 0.45); border-radius: 15px;"
                    "font-size: 11px; font-weight: 700;"
                )
            elif i < idx:
                pill.setStyleSheet(
                    "background-color: rgba(16, 185, 129, 0.12); color: #34D399;"
                    "border: 1px solid rgba(16, 185, 129, 0.35); border-radius: 15px;"
                    "font-size: 11px; font-weight: 700;"
                )
            else:
                pill.setStyleSheet(
                    "background-color: #111827; color: #64748B;"
                    "border: 1px solid #1E293B; border-radius: 15px;"
                    "font-size: 11px; font-weight: 600;"
                )

        self.btn_back.setEnabled(idx > 0)
        if idx == 3:
            self.lbl_summary.setText(
                f"✓  Studying in <b>{self.combo_dest.currentText()}</b> (home: {self.combo_origin.currentText()})<br>"
                f"✓  Wage: <b>${self.spin_wage.value():.2f}/hr</b> · {self.spin_shift.value():.1f}h/shift · {self.spin_visa.value()}h/14d ref<br>"
                f"✓  Emergency Vault: <b>${self.spin_vault_init.value():,.2f}</b> (target ${self.spin_vault_target.value():,.2f})<br>"
                f"✓  Budget Alert: <b>{self.spin_burn_alert.value()}%</b>"
            )
            self.btn_next.setText("Launch BudgetWise AI ✨")
            self.btn_next.setStyleSheet("""
                QPushButton {
                    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #059669,stop:1 #10B981);
                    color: #FFFFFF; font-weight: 700; border-radius: 10px; border: none; padding: 0 22px;
                }
                QPushButton:hover {
                    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #10B981,stop:1 #34D399);
                }
            """)
        else:
            self.btn_next.setText("Continue →")
            self.btn_next.setStyleSheet("""
                QPushButton {
                    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #2563EB,stop:1 #0EA5E9);
                    color: #FFFFFF; font-weight: 700; border-radius: 10px; border: none; padding: 0 20px;
                }
                QPushButton:hover {
                    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #3B82F6,stop:1 #38BDF8);
                }
            """)

    def on_destination_selected(self, dest):
        if dest in COUNTRY_METRIC_PRESETS:
            preset = COUNTRY_METRIC_PRESETS[dest]
            self.spin_wage.setValue(preset["wage"])
            self.spin_shift.setValue(preset["shift_hrs"])
            self.spin_visa.setValue(preset["visa_limit"])
            self.spin_rent.setValue(preset["rent_bench"])

    def next_step(self):
        curr = self.steps_stack.currentIndex()
        if curr < 3:
            self.steps_stack.setCurrentIndex(curr + 1)
            self._update_step_chrome(curr + 1)
        else:
            self._finish_setup()

    def prev_step(self):
        curr = self.steps_stack.currentIndex()
        if curr > 0:
            self.steps_stack.setCurrentIndex(curr - 1)
            self._update_step_chrome(curr - 1)

    def _finish_setup(self):
        self.collect_and_save()
        self.accept()

    def collect_and_save(self):
        self.user_answers = {
            "origin_country": self.combo_origin.currentText(),
            "study_destination": self.combo_dest.currentText(),
            "study_level": self.combo_degree.currentText(),
            "hourly_wage": self.spin_wage.value(),
            "hours_per_shift": self.spin_shift.value(),
            "visa_fortnight_limit": self.spin_visa.value(),
            "living_arrangement": self.combo_living.currentText(),
            "weekly_rent": self.spin_rent.value(),
            "transport_mode": self.combo_transit.currentText(),
            "grocery_diet": self.combo_meals.currentText(),
            "emergency_vault": self.spin_vault_init.value(),
            "emergency_target": self.spin_vault_target.value(),
            "ai_safespend_strictness": self.combo_ai_strict.currentText(),
            "budget_alert_threshold": self.spin_burn_alert.value(),
            "primary_financial_goal": self.combo_goal.currentText(),
            "onboarding_completed": True,
        }

    def get_configured_profile(self):
        return self.user_answers
