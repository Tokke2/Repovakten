"""Ikoner för Repovakten – skarpa, utan bildfiler.

Två lager:

- **Varumärkesikoner** (synka, uppdatera, installera, spärr, konto_nytt,
  konto_bort) målas i kod i logotypens formspråk – vit glyf på rundad
  accentfärgad ruta. De målas om i varje upplösning (16–128 px) så de är
  skarpa överallt.
- **Qt:s standardikoner** används för övriga semantiska namn och följer
  tema och plattform automatiskt.

Appens fönsterikon (``app_icon``) är logotypen: rundad ruta i accentfärg
med vit sköld och bock – samma former som ``assets/logo.svg`` (vektorn
för tryck), målad i sju upplösningar för maximal skärpa.
"""
from __future__ import annotations

from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtWidgets import QStyle

_STANDARD = {
    "github": QStyle.StandardPixmap.SP_DialogOpenButton,
    "mapp": QStyle.StandardPixmap.SP_DirOpenIcon,
    "sok": QStyle.StandardPixmap.SP_FileDialogContentsView,
    "dator": QStyle.StandardPixmap.SP_ComputerIcon,
    "avsluta": QStyle.StandardPixmap.SP_DialogCloseButton,
    "hjalp": QStyle.StandardPixmap.SP_DialogHelpButton,
    "info": QStyle.StandardPixmap.SP_MessageBoxInformation,
}

#: Namn som målas i logotypens formspråk i stället för Qt-standard.
BRAND_ICONS = ("synka", "uppdatera", "installera", "sparra", "konto_nytt", "konto_bort")

_icon_cache: dict[str, QIcon] = {}

_SIZES = (16, 24, 32, 48, 64, 128)

_WHITE = QColor("#ffffff")
_ACCENT = QColor("#4c8dff")
_EDGE = QColor("#2c5fcc")


def icon(widget, name: str) -> QIcon:
    """Ikon för det semantiska namnet – varumärkesikon eller Qt-standardikon."""
    if name in BRAND_ICONS:
        cached = _icon_cache.get(name)
        if cached is None:
            cached = QIcon()
            for size in _SIZES:
                cached.addPixmap(_paint_brand(name, size))
            _icon_cache[name] = cached
        return cached
    pixmap = _STANDARD.get(name)
    if pixmap is None:
        return QIcon()
    return widget.style().standardIcon(pixmap)


# ------------------------------------------------------------- logotypen

def _paint_icon(size: int) -> QPixmap:
    """Mala fönsterikonen i given storlek (64-pixelsgrid som skalas)."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 64.0, size / 64.0)

    # Bakgrund: rundad ruta i accentfärg med tunnare kant för extra skärpa.
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(_ACCENT)
    painter.drawRoundedRect(QRectF(2, 2, 60, 60), 14, 14)
    painter.setPen(QPen(_EDGE, 1))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QRectF(2, 2, 60, 60), 14, 14)

    # Sköld: vit kontur med avrundad botten.
    shield = QPainterPath()
    shield.moveTo(32, 12)
    shield.lineTo(50, 19)
    shield.lineTo(50, 33)
    shield.cubicTo(50, 44, 42, 51, 32, 55)
    shield.cubicTo(22, 51, 14, 44, 14, 33)
    shield.lineTo(14, 19)
    shield.closeSubpath()
    painter.setPen(QPen(_WHITE, 3))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(shield)

    # Check-mark i skölden.
    pen = QPen(
        _WHITE,
        4.5,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
    painter.setPen(pen)
    painter.drawLine(QPointF(23, 33), QPointF(30, 40))
    painter.drawLine(QPointF(30, 40), QPointF(42, 25))

    painter.end()
    return pixmap


def app_icon() -> QIcon:
    """Fönsterikonen i flera upplösningar – skarp på alla skärmar och DPI-lägen."""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(_paint_icon(size))
    return icon


# --------------------------------------------------- varumärkesikoner

def _paint_brand(kind: str, size: int) -> QPixmap:
    """Mala en varumärkesikon (vit glyf på accentfärgad ruta) i given storlek."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 64.0, size / 64.0)

    # Samma bakgrund som logotypen.
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(_ACCENT)
    painter.drawRoundedRect(QRectF(2, 2, 60, 60), 14, 14)
    painter.setPen(QPen(_EDGE, 1))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QRectF(2, 2, 60, 60), 14, 14)

    pen = QPen(_WHITE, 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if kind == "synka":
        # Två pilar som cirkulerar.
        painter.drawLine(QPointF(17, 25), QPointF(41, 25))
        painter.setBrush(_WHITE)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(
            QPolygonF([QPointF(48, 25), QPointF(37, 19), QPointF(37, 31)])
        )
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(QPointF(47, 39), QPointF(23, 39))
        painter.setBrush(_WHITE)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(
            QPolygonF([QPointF(16, 39), QPointF(27, 33), QPointF(27, 45)])
        )
    elif kind == "uppdatera":
        # Cirkelpil med uppåtpil i mitten.
        painter.drawArc(QRectF(15, 15, 34, 34), 45 * 16, 270 * 16)
        painter.drawLine(QPointF(32, 44), QPointF(32, 22))
        painter.setBrush(_WHITE)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(
            QPolygonF([QPointF(32, 14), QPointF(24, 24), QPointF(40, 24)])
        )
    elif kind == "installera":
        # Pil ned i en låda.
        painter.drawLine(QPointF(32, 13), QPointF(32, 37))
        painter.setBrush(_WHITE)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(
            QPolygonF([QPointF(32, 45), QPointF(23, 34), QPointF(41, 34)])
        )
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(QPointF(18, 52), QPointF(46, 52))
    elif kind == "sparra":
        # Åttkant med snedstreck.
        import math

        points = QPolygonF()
        for i in range(8):
            angle = math.pi / 8 + i * math.pi / 4
            points.append(
                QPointF(32 + 22 * math.cos(angle), 32 + 22 * math.sin(angle))
            )
        painter.drawPolygon(points)
        painter.drawLine(QPointF(20, 44), QPointF(44, 20))
    elif kind in ("konto_nytt", "konto_bort"):
        # Person med plus/minus.
        painter.drawEllipse(QRectF(16, 13, 17, 17))
        painter.drawArc(QRectF(10, 32, 29, 22), 0, 180 * 16)
        if kind == "konto_nytt":
            painter.drawLine(QPointF(48, 38), QPointF(48, 52))
        painter.drawLine(QPointF(41, 45), QPointF(55, 45))

    painter.end()
    return pixmap
