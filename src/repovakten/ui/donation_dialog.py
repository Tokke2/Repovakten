"""Donator-dialogen – öppnas via menyn Hjälp → Stöd projektet.

Anpassad från stod.html (Mitt Maskinkök) till Repovakten:

* (1) Välj belopp – förinställda knappar eller egen summa.
* (2) Välj sätt – Swish-QR enligt Swish C-standard, samt knappar för
  PayPal och Ko-fi. INGEN QR för PayPal/Ko-fi – bara Swish-QR.
* Varför gåvan gör skillnad + trygghetsrader + kort FAQ, med äkta
  uppgifter (inga påhittade siffror).
* Ingen egen webbsida – donationsflödet finns bara i appen.

Swish-numret visas aldrig i klartext; QR-koden innehåller det.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
)

from .. import donation
from ..errors import RepovaktenError
from . import icons
from .theme import fit_to_screen

# Tyst zon runt QR-koden (QR-standarden kräver minst 4 moduler).
_QR_QUIET = 4
_QR_SCALE = 6  # pixlar per modul


def _qr_pixmap(matrix: list[list[int]], dpr: float = 1.0) -> QPixmap:
    """Rita QR-matrisen till en QPixmap med vit tyst zon.

    Renderas med skärmens pixeltäthet (``dpr``) och skalas ned logiskt –
    då blir QR-koden skarp även på högupplösta/skalade skärmar.
    """
    n = len(matrix)
    scale = max(1, int(round(_QR_SCALE * dpr)))
    side = (n + 2 * _QR_QUIET) * scale
    image = QImage(side, side, QImage.Format_RGB32)
    image.fill(QColor("white"))
    painter = QPainter(image)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("black"))
    for y, row in enumerate(matrix):
        for x, dark in enumerate(row):
            if dark:
                painter.drawRect(
                    (x + _QR_QUIET) * scale,
                    (y + _QR_QUIET) * scale,
                    scale,
                    scale,
                )
    painter.end()
    pixmap = QPixmap.fromImage(image)
    pixmap.setDevicePixelRatio(scale / _QR_SCALE)  # samma logiska storlek, fler pixlar
    return pixmap


_CHIP_STYLE = """
QPushButton {
    border: 2px solid #d0d7de; border-radius: 14px;
    padding: 8px 18px; font-weight: 700; background: white;
}
QPushButton:hover { border-color: #bfe8cf; }
QPushButton:checked { background: #27ae60; color: white; border-color: #1e8449; }
"""

_FRAME_STYLE = """
QFrame {
    border: 1px solid #e0e0e0; border-top: 4px solid %s;
    border-radius: 10px; background: white;
}
"""

_PILL_STYLE = """
QLabel {
    background: white; border: 1px solid #e0e0e0; border-radius: 10px;
    padding: 5px 10px; color: #5f6e70; font-size: 11px;
}
"""

_FAQ_Q = "font-weight: 700;"
_FAQ_A = "color: #5f6e70;"


def _bold(point_size: int = 11) -> QFont:
    font = QFont()
    font.setPointSize(point_size)
    font.setBold(True)
    return font


class DonationDialog(QDialog):
    """Valfri gåva: Swish-QR (C-format), PayPal eller Ko-fi – bara i appen."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Stöd Repovakten")
        # Anpassa efter skärmen – QR och knappar ska synas helt även på små skärmar.
        available = self.screen().availableGeometry()
        width, height = fit_to_screen(700, 560, available.width(), available.height())
        self.setMinimumSize(width, height)
        self._amount = donation.DEFAULT_AMOUNT
        self._chip_buttons: list[tuple[QPushButton, int]] = []
        self._build_ui()
        self._apply_amount(donation.DEFAULT_AMOUNT)

    # ------------------------------------------------------------- UI-bygge

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        container = QWidget()
        layout = QVBoxLayout(container)

        title_row = QHBoxLayout()
        logo = QLabel(self)
        logo_pixmap = icons.app_icon().pixmap(48, 48)
        logo_pixmap.setDevicePixelRatio(self.devicePixelRatioF())
        logo.setPixmap(logo_pixmap)
        title = QLabel("💚 Stöd Repovakten")
        title.setFont(_bold(16))
        title_row.addWidget(logo)
        title_row.addWidget(title)
        title_row.addStretch(1)
        layout.addLayout(title_row)

        intro = QLabel(
            "<b>Repovakten</b> är en installationshanterare för GitHub-appar – gratis, "
            "utan reklam och öppen källkod. Din gåva är helt frivillig, låser upp "
            "ingenting och ändrar ingenting i appen – men hjälper till med utveckling, "
            "test och nya funktioner. Tack! 💚"
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        # 1. Belopp
        step1 = QLabel("1. Välj belopp – eller skriv ett eget")
        step1.setFont(_bold())
        layout.addWidget(step1)

        amount_row = QHBoxLayout()
        for kr in donation.PRESET_AMOUNTS:
            chip = QPushButton(f"{kr} kr")
            chip.setCheckable(True)
            chip.setStyleSheet(_CHIP_STYLE)
            chip.clicked.connect(lambda _checked=False, v=kr: self._apply_amount(v))
            self._chip_buttons.append((chip, kr))
            amount_row.addWidget(chip)
        amount_row.addWidget(QLabel("Eget:"))
        self._amount_spin = QSpinBox(self)
        self._amount_spin.setRange(1, donation.MAX_AMOUNT)
        self._amount_spin.setSuffix(" kr")
        self._amount_spin.setAccelerated(True)
        self._amount_spin.valueChanged.connect(self._apply_amount)
        amount_row.addWidget(self._amount_spin)
        amount_row.addStretch(1)
        layout.addLayout(amount_row)

        self._info_label = QLabel()
        layout.addWidget(self._info_label)

        # 2. Sätt – Swish med QR, PayPal och Ko-fi som rena knappar (ingen QR)
        step2 = QLabel("2. Välj sätt – skanna QR-koden eller klicka på knappen")
        step2.setFont(_bold())
        layout.addWidget(step2)

        methods = QHBoxLayout()

        swish_frame = QFrame()
        swish_frame.setStyleSheet(_FRAME_STYLE % "#00b06c")
        swish_layout = QVBoxLayout(swish_frame)
        swish_title = QLabel("💚 Swish")
        swish_title.setFont(_bold())
        swish_layout.addWidget(swish_title, alignment=Qt.AlignHCenter)
        self._qr_label = QLabel()
        self._qr_label.setAlignment(Qt.AlignHCenter)
        self._qr_label.setMinimumHeight(200)
        swish_layout.addWidget(self._qr_label)
        swish_note = QLabel(
            "Skanna med Swish-appen – beloppet är\n"
            "förifyllt men kan ändras.\n"
            "Numret visas aldrig i klartext."
        )
        swish_note.setAlignment(Qt.AlignHCenter)
        swish_note.setWordWrap(True)
        swish_layout.addWidget(swish_note)
        methods.addWidget(swish_frame, stretch=1)

        paypal_frame = QFrame()
        paypal_frame.setStyleSheet(_FRAME_STYLE % "#0070BA")
        paypal_layout = QVBoxLayout(paypal_frame)
        paypal_title = QLabel("💙 PayPal")
        paypal_title.setFont(_bold())
        paypal_layout.addWidget(paypal_title, alignment=Qt.AlignHCenter)
        paypal_note = QLabel(
            "Öppnar paypal.me i webbläsaren\n"
            "med valt belopp.\n"
            "Ingen QR – bara knappen."
        )
        paypal_note.setAlignment(Qt.AlignHCenter)
        paypal_note.setWordWrap(True)
        paypal_layout.addWidget(paypal_note)
        paypal_layout.addStretch(1)
        self._paypal_button = QPushButton()
        self._paypal_button.setStyleSheet(
            "QPushButton { background: #0070BA; color: white; font-weight: 700;"
            " border: none; border-radius: 10px; padding: 10px 16px; }"
            "QPushButton:hover { background: #1a8ad6; }"
        )
        self._paypal_button.clicked.connect(self._open_paypal)
        paypal_layout.addWidget(self._paypal_button)
        methods.addWidget(paypal_frame, stretch=1)

        kofi_frame = QFrame()
        kofi_frame.setStyleSheet(_FRAME_STYLE % "#FF5E5B")
        kofi_layout = QVBoxLayout(kofi_frame)
        kofi_title = QLabel("☕ Ko-fi")
        kofi_title.setFont(_bold())
        kofi_layout.addWidget(kofi_title, alignment=Qt.AlignHCenter)
        kofi_note = QLabel(
            "Engångs- eller månadsstöd –\n"
            "välj belopp på Ko-fi.\n"
            "Ingen QR – bara knappen."
        )
        kofi_note.setAlignment(Qt.AlignHCenter)
        kofi_note.setWordWrap(True)
        kofi_layout.addWidget(kofi_note)
        kofi_layout.addStretch(1)
        kofi_button = QPushButton("Öppna Ko-fi")
        kofi_button.setStyleSheet(
            "QPushButton { background: #FF5E5B; color: white; font-weight: 700;"
            " border: none; border-radius: 10px; padding: 10px 16px; }"
            "QPushButton:hover { background: #ff7572; }"
        )
        kofi_button.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(donation.KOFI_URL))
        )
        kofi_layout.addWidget(kofi_button)
        methods.addWidget(kofi_frame, stretch=1)

        layout.addLayout(methods)

        # Varför gåvan gör skillnad – äkta uppgifter, inga påhittade siffror
        why_frame = QFrame()
        why_frame.setStyleSheet(_FRAME_STYLE % "#27ae60")
        why_layout = QVBoxLayout(why_frame)
        why_title = QLabel("Varför din hjälp gör skillnad")
        why_title.setFont(_bold())
        why_layout.addWidget(why_title)
        why_text = QLabel(
            "Du stödjer en enskild utvecklare – inte ett bolag. Gåvan går till "
            "utveckling, test och nya funktioner. Allt i appen är gratis oavsett."
        )
        why_text.setWordWrap(True)
        why_layout.addWidget(why_text)

        impact_row = QHBoxLayout()
        for icon, heading, text in (
            ("🔓", "Öppen källkod", "All kod ligger öppen på GitHub – gåvan ändrar inget i det."),
            ("💡", "25 önskemål", "IDEER.md listar 25 konkreta förbättringar – gåvor gör att fler blir verklighet."),
            ("✅", "Genomtestad kod", "Automatiserade tester kör innan varje release uppdateras."),
        ):
            item = QLabel(f"<b>{icon} {heading}</b><br>{text}")
            item.setWordWrap(True)
            item.setStyleSheet(
                "QLabel { background: #fafafa; border: 1px solid #eee;"
                " border-radius: 8px; padding: 8px; }"
            )
            impact_row.addWidget(item, stretch=1)
        why_layout.addLayout(impact_row)

        trust_row = QHBoxLayout()
        for badge in (
            "🔒 Swish, PayPal & Ko-fi – krypterat",
            "🧾 Kvitto direkt från betaltjänsten",
            "🕊️ Ingen spårning – bara tacksamhet",
            "🇸🇪 Svensk utvecklare",
        ):
            pill = QLabel(badge)
            pill.setStyleSheet(_PILL_STYLE)
            trust_row.addWidget(pill)
        trust_row.addStretch(1)
        why_layout.addLayout(trust_row)
        layout.addWidget(why_frame)

        # Kort FAQ
        faq_frame = QFrame()
        faq_frame.setStyleSheet(_FRAME_STYLE % "#8e44ad")
        faq_layout = QVBoxLayout(faq_frame)
        faq_title = QLabel("Vanliga frågor – lugnt & tryggt")
        faq_title.setFont(_bold())
        faq_layout.addWidget(faq_title)
        for question, answer in (
            (
                "💳 Hur betalar jag säkert?",
                "Allt går direkt till Swish, PayPal och Ko-fi (HTTPS). Appen ser aldrig "
                "dina betaluppgifter och kvittot kommer från betaltjänsten.",
            ),
            (
                "🔁 Kan jag ge månadsvis?",
                "Ja! På Ko-fi väljer du månadsstöd med valfritt belopp – avsluta när du "
                "vill, ingen bindning.",
            ),
            (
                "🎁 Vad får jag som tack?",
                "Inget låses upp – allt i appen är gratis för alla, alltid. Bara evig "
                "tacksamhet. 💚",
            ),
        ):
            q = QLabel(question)
            q.setStyleSheet(_FAQ_Q)
            a = QLabel(answer)
            a.setWordWrap(True)
            a.setStyleSheet(_FAQ_A)
            faq_layout.addWidget(q)
            faq_layout.addWidget(a)
        layout.addWidget(faq_frame)

        layout.addStretch(1)
        scroll.setWidget(container)
        outer.addWidget(scroll)

        bottom = QHBoxLayout()
        bottom.addStretch(1)
        close_button = QPushButton("Stäng")
        close_button.setDefault(True)
        close_button.clicked.connect(self.accept)
        bottom.addWidget(close_button)
        outer.addLayout(bottom)

    # ------------------------------------------------------------- logik

    def _apply_amount(self, value: int) -> None:
        """Uppdatera valt belopp, QR-kod och knapptexter."""
        self._amount = donation.normalize_amount(value)
        if self._amount_spin.value() != self._amount:
            self._amount_spin.blockSignals(True)
            self._amount_spin.setValue(self._amount)
            self._amount_spin.blockSignals(False)
        for chip, kr in self._chip_buttons:
            chip.setChecked(kr == self._amount)
        self._info_label.setText(f"Valt: {self._amount} kr – tack! 💚")
        self._paypal_button.setText(f"PayPal – {self._amount} kr")
        self._refresh_qr()

    def _refresh_qr(self) -> None:
        try:
            matrix = donation.qr_matrix(self._amount)
        except RepovaktenError as exc:
            self._qr_label.setPixmap(QPixmap())
            self._qr_label.setText(f"QR-koden kunde inte ritas.\n{exc}")
            return
        self._qr_label.setText("")
        self._qr_label.setPixmap(_qr_pixmap(matrix, self.devicePixelRatioF()))

    def _open_paypal(self) -> None:
        QDesktopServices.openUrl(QUrl(donation.paypal_url(self._amount)))
