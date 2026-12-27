"""Theme: Nothing / Teenage Engineering inspired.

Black panels, pure white type, CMF orange accents, dot-matrix numerals,
uppercase tracked labels.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase

# -- palette -----------------------------------------------------------------

BG = "#050505"
CARD = "#1B1D1F"
CARD_HOVER = "#232527"
LINE = "#2A2C2E"
TEXT = "#FFFFFF"
TEXT_DIM = "#C7C9CB"
MUTED = "#9CA3AF"
FAINT = "#6B7280"
ACCENT = "#FF6D00"  # CMF orange
ACCENT_DIM = "#B34D00"
GOOD = "#4ADE80"

FONT_DOT = "Consolas"  # replaced by Doto if the bundled font loads
FONT_BODY = "Segoe UI"  # replaced by Space Grotesk if bundled font loads

_ASSETS = Path(__file__).resolve().parents[2] / "assets"  # project-root assets/


def load_fonts() -> dict[str, str]:
    """Load bundled TTFs from assets/fonts; return {slot: family}."""
    global FONT_DOT, FONT_BODY
    loaded: list[str] = []
    fonts_dir = _ASSETS / "fonts"
    if fonts_dir.is_dir():
        for ttf in sorted(fonts_dir.glob("*.ttf")):
            fid = QFontDatabase.addApplicationFont(str(ttf))
            if fid >= 0:
                loaded += QFontDatabase.applicationFontFamilies(fid)
    for family in loaded:
        if family.lower().startswith("doto"):
            FONT_DOT = family
        elif "space grotesk" in family.lower():
            FONT_BODY = family
    return {"dot": FONT_DOT, "body": FONT_BODY}


def _weight(weight: int | QFont.Weight) -> QFont.Weight:
    """Coerce numeric weights (100..900) to the QFont.Weight enum."""
    try:
        return weight if isinstance(weight, QFont.Weight) else QFont.Weight(int(weight))
    except ValueError:
        return QFont.Weight.Normal


def dot_font(size: int, weight: int = QFont.Weight.Bold, spacing: int = 0) -> QFont:
    font = QFont(FONT_DOT, size)
    font.setWeight(_weight(weight))
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return font


def body_font(size: int, weight: int = QFont.Weight.DemiBold, spacing: float = 0.8) -> QFont:
    font = QFont(FONT_BODY, size)
    font.setWeight(_weight(weight))
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return font


def stylesheet() -> str:
    return f"""
    QWidget#root {{ background: {BG}; }}
    QWidget#titleBar {{ background: {BG}; }}
    QWidget#scrollContent {{ background: transparent; }}
    QFrame#card {{ background: {CARD}; border-radius: 14px; }}
    QFrame#sheet {{ background: {BG}; border-top: 1px solid {LINE}; }}
    QLabel {{ color: {TEXT}; background: transparent; }}
    QLabel#cardTitle {{ color: {FAINT}; }}
    QLabel#dim {{ color: {TEXT_DIM}; }}
    QLabel#muted {{ color: {MUTED}; }}
    QLabel#faint {{ color: {FAINT}; }}

    QPushButton {{
        background: {CARD_HOVER}; color: {TEXT}; border: none;
        border-radius: 16px; padding: 7px 14px; font-weight: 600;
    }}
    QPushButton:hover {{ background: #2E3134; }}
    QPushButton:disabled {{ color: {FAINT}; background: #17181A; }}
    QPushButton[class="pill"][checkable="true"]:checked {{ background: {TEXT}; color: #000000; }}
    QPushButton[class="pill"] {{ border-radius: 15px; }}

    QPushButton#ghost {{
        background: transparent; color: {MUTED}; border: 1px solid {LINE};
        border-radius: 14px; padding: 5px 12px;
    }}
    QPushButton#ghost:hover {{ color: {TEXT}; border-color: {MUTED}; }}

    QComboBox {{
        background: {CARD_HOVER}; color: {TEXT}; border: none; border-radius: 12px;
        padding: 4px 10px; min-height: 22px; font-weight: 500;
    }}
    QComboBox:hover {{ background: #2E3134; }}
    QComboBox::drop-down {{ border: none; width: 18px; }}
    QComboBox QAbstractItemView {{
        background: {CARD}; color: {TEXT}; selection-background-color: {ACCENT_DIM};
        border: 1px solid {LINE}; outline: none;
    }}

    QScrollArea {{ border: none; background: transparent; }}
    QScrollBar:vertical {{
        background: transparent; width: 6px; margin: 0;
    }}
    QScrollBar::handle:vertical {{ background: {LINE}; border-radius: 3px; min-height: 30px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

    QToolTip {{
        background: {CARD_HOVER}; color: {TEXT}; border: 1px solid {LINE};
        padding: 4px 6px; font-size: 11px;
    }}
    """
