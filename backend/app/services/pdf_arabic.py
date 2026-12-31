"""Shared Arabic RTL text shaping and font registration helper for ReportLab PDFs."""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

AR_FONT_NAME = "NotoSansArabic"
_FONT_PATH = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "NotoSansArabic-Regular.ttf"
_font_registered = False


def ensure_arabic_font() -> str:
    """Idempotently registers the bundled open-source Noto Sans Arabic TTF font."""
    global _font_registered
    if not _font_registered:
        if not _FONT_PATH.is_file():
            raise FileNotFoundError(f"Bundled Arabic font not found at {_FONT_PATH}")
        pdfmetrics.registerFont(TTFont(AR_FONT_NAME, str(_FONT_PATH)))
        _font_registered = True
    return AR_FONT_NAME


def shape_ar(text: object | None) -> str:
    """Reshapes Arabic glyphs and applies the Unicode BiDi algorithm for RTL rendering."""
    raw = "" if text is None else str(text)
    if not raw:
        return ""
    # Apply shaping only if the string contains Arabic characters to avoid altering pure LTR tokens unnecessarily.
    if any("\u0600" <= ch <= "\u06FF" or "\u0750" <= ch <= "\u077F" or "\u08A0" <= ch <= "\u08FF" for ch in raw):
        return get_display(arabic_reshaper.reshape(raw))
    return raw


def shape_ar_xml(text: object | None) -> str:
    """Shapes text for RTL rendering and escapes XML entities for ReportLab Paragraphs."""
    return escape(shape_ar(text))
