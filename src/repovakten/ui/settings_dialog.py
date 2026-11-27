"""Inställningar – underflikar för Allmänt, Profiler och Loggar (svenska)."""
from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import applog
from ..catalog import CatalogRow
from ..store import Store
from . import icons
from .theme import fit_to_screen


class SettingsDialog(QDialog):
    """Inställningar med underflikar: Allmänt, Profiler och Loggar.

    **Profiler** gäller *endast appar som använder profiler* – apparna
    markeras i fliken. Valet **Ruta** (från projektskaparen i
    ttk-versionen) visas endast för appar som hade det.
    """

    def __init__(
        self,
        parent,
        store: Store,
        rows: list[CatalogRow] | None = None,
        *,
        on_theme_change=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Inställningar")
        self._store = store
        self._rows = list(rows or [])
        self._on_theme_change = on_theme_change
        self._app_widgets: dict[str, tuple[QCheckBox, QCheckBox]] = {}

        layout = QVBoxLayout(self)
        tabs = QTabWidget(self)
        layout.addWidget(tabs)
        tabs.addTab(self._build_general(), "Allmänt")
        tabs.addTab(self._build_profiles(), "Profiler")
        tabs.addTab(self._build_logs(), "Loggar")

        buttons = QDialogButtonBox(QDialogButtonBox.Close, self)
        buttons.button(QDialogButtonBox.Close).setIcon(icons.icon(self, "avsluta"))
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        available = self.screen().availableGeometry()
        self.resize(*fit_to_screen(680, 520, available.width(), available.height()))

    # ---------------------------------------------------------- Allmänt
    def _build_general(self) -> QWidget:
        page = QWidget(self)
        layout = QVBoxLayout(page)

        layout.addWidget(QLabel("<b>Tema</b>"))
        theme = self._store.get_theme()
        self._dark_radio = QRadioButton("Mörkt tema", page)
        self._light_radio = QRadioButton("Ljust tema", page)
        self._dark_radio.setChecked(theme == "dark")
        self._light_radio.setChecked(theme == "light")
        self._dark_radio.toggled.connect(self._apply_theme)
        self._light_radio.toggled.connect(self._apply_theme)
        layout.addWidget(self._dark_radio)
        layout.addWidget(self._light_radio)

        note = QLabel(
            "Temat sparas direkt och gäller vid nästa start.<br>"
            "Övriga regler för appen finns i <code>AGENTS.md</code> i projektet."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch(1)
        return page

    def _apply_theme(self) -> None:
        name = "dark" if self._dark_radio.isChecked() else "light"
        self._store.set_theme(name)
        if self._on_theme_change is not None:
            self._on_theme_change(name)

    # ---------------------------------------------------------- Profiler
    def _build_profiles(self) -> QWidget:
        page = QWidget(self)
        layout = QVBoxLayout(page)

        info = QLabel(
            "<b>Profiler</b> – skapa profiler för appar som använder profiler. "
            "Valet <b>Ruta</b> (från projektskaparen i ttk-versionen) visas "
            "endast för appar som hade det."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        self._profile_list = QListWidget(page)
        layout.addWidget(self._profile_list, 1)

        row = QHBoxLayout()
        new_button = QPushButton("Ny profil…", page)
        new_button.setIcon(icons.icon(page, "konto_nytt"))
        new_button.clicked.connect(self._new_profile)
        remove_button = QPushButton("Ta bort", page)
        remove_button.setIcon(icons.icon(page, "konto_bort"))
        remove_button.clicked.connect(self._remove_profile)
        row.addWidget(new_button)
        row.addWidget(remove_button)
        row.addStretch(1)
        layout.addLayout(row)

        layout.addWidget(QLabel("<b>Appar som använder profiler</b>"))
        self._apps_list = QListWidget(page)
        self._apps_list.setMinimumHeight(120)
        layout.addWidget(self._apps_list, 1)

        self._fill_profiles()
        self._fill_apps()
        return page

    def _fill_profiles(self) -> None:
        self._profile_list.clear()
        for profile in self._store.get_profiles():
            suffix = " · innehåller Ruta" if profile.get("ruta") else ""
            item = QListWidgetItem(f"{profile['namn']}{suffix}")
            item.setData(0x0100, profile)  # Qt.UserRole
            self._profile_list.addItem(item)

    def _profile_app_choices(self) -> list[tuple[str, str]]:
        """Appar markerade som profil-appar: (repo_id, namn)."""
        flags = self._store.get_app_profiles()
        choices: list[tuple[str, str]] = []
        for row in self._rows:
            key = str(row.repo.id)
            if flags.get(key, {}).get("uses_profiles"):
                choices.append((key, row.repo.full_name))
        return choices

    def _new_profile(self) -> None:
        choices = self._profile_app_choices()
        if not choices:
            QMessageBox.information(
                self,
                "Profiler",
                "Inga appar är markerade som profil-appar ännu.\n"
                "Kryssa i apparna i listan nedanför först.",
            )
            return
        name, ok = QInputDialog.getText(self, "Ny profil", "Profilnamn:")
        if not ok or not name.strip():
            return

        editor = QDialog(self)
        editor.setWindowTitle(f"Profil: {name.strip()}")
        editor_layout = QVBoxLayout(editor)
        editor_layout.addWidget(QLabel("Välj vilka profiler-appar profilen gäller:"))
        checks: list[tuple[str, QCheckBox]] = []
        for key, full_name in choices:
            box = QCheckBox(full_name, editor)
            box.setChecked(True)
            editor_layout.addWidget(box)
            checks.append((key, box))
        # Ruta fanns bara i vissa appar – erbjud valet endast när någon hade det.
        any_ruta = any(
            self._store.get_app_profiles().get(key, {}).get("har_ruta")
            for key, _ in choices
        )
        ruta_box = QCheckBox("Ruta ingår (endast appar som hade det)", editor)
        ruta_box.setEnabled(any_ruta)
        if not any_ruta:
            ruta_box.setToolTip("Ingen av de valda apparna hade 'rutan' i ttk-versionen.")
        editor_layout.addWidget(ruta_box)
        editor_buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, editor
        )
        editor_buttons.accepted.connect(editor.accept)
        editor_buttons.rejected.connect(editor.reject)
        editor_layout.addWidget(editor_buttons)
        if editor.exec() != QDialog.Accepted:
            return

        profiles = self._store.get_profiles()
        profiles.append(
            {
                "namn": name.strip(),
                "beskrivning": "",
                "app_ids": [int(key) for key, box in checks if box.isChecked()],
                "ruta": ruta_box.isChecked(),
            }
        )
        self._store.set_profiles(profiles)
        self._fill_profiles()

    def _remove_profile(self) -> None:
        item = self._profile_list.currentItem()
        if item is None:
            return
        profile = item.data(0x0100)
        profiles = [p for p in self._store.get_profiles() if p["namn"] != profile["namn"]]
        self._store.set_profiles(profiles)
        self._fill_profiles()

    def _fill_apps(self) -> None:
        self._apps_list.clear()
        self._app_widgets.clear()
        flags = self._store.get_app_profiles()
        for row in self._rows:
            key = str(row.repo.id)
            current = flags.get(key, {})

            box = QWidget(self._apps_list)
            box_layout = QHBoxLayout(box)
            box_layout.setContentsMargins(4, 2, 4, 2)
            label = QLabel(row.repo.full_name, box)
            label.setMinimumWidth(180)
            uses = QCheckBox("Använder profiler", box)
            uses.setChecked(bool(current.get("uses_profiles")))
            ruta = QCheckBox("Rutan", box)
            ruta.setToolTip(
                "Valet 'ruta' från projektskaparen i ttk-versionen – "
                "gäller endast appar som hade det."
            )
            ruta.setChecked(bool(current.get("har_ruta")))
            ruta.setEnabled(uses.isChecked())
            uses.toggled.connect(ruta.setEnabled)
            uses.toggled.connect(self._save_app_flags)
            ruta.toggled.connect(self._save_app_flags)

            box_layout.addWidget(label)
            box_layout.addWidget(uses)
            box_layout.addWidget(ruta)
            box_layout.addStretch(1)

            item = QListWidgetItem(self._apps_list)
            item.setSizeHint(box.sizeHint())
            self._apps_list.setItemWidget(item, box)
            self._app_widgets[key] = (uses, ruta)

    def _save_app_flags(self) -> None:
        flags = {
            key: {"uses_profiles": uses.isChecked(), "har_ruta": ruta.isChecked()}
            for key, (uses, ruta) in self._app_widgets.items()
        }
        self._store.set_app_profiles(flags)

    # ----------------------------------------------------------- Loggar
    def _build_logs(self) -> QWidget:
        page = QWidget(self)
        layout = QVBoxLayout(page)

        layout.addWidget(
            QLabel(
                "<b>Aktiva fel</b> – felet ligger kvar tills det är åtgärdat. "
                "När du rensar tas det bort ur <code>fel.log</code>; "
                "app-loggen (<code>repovakten.log</code>) är alltid komplett."
            )
        )
        self._error_list = QListWidget(page)
        layout.addWidget(self._error_list, 1)

        row = QHBoxLayout()
        clear_button = QPushButton("Rensa alla fel", page)
        clear_button.setIcon(icons.icon(page, "avsluta"))
        clear_button.clicked.connect(self._clear_errors)
        open_button = QPushButton("Öppna loggmapp", page)
        open_button.setIcon(icons.icon(page, "mapp"))
        open_button.clicked.connect(self._open_log_dir)
        row.addWidget(clear_button)
        row.addWidget(open_button)
        row.addStretch(1)
        layout.addLayout(row)

        self._fill_errors()
        return page

    def _fill_errors(self) -> None:
        self._error_list.clear()
        errors = applog.active_errors()
        if not errors:
            self._error_list.addItem("Inga aktiva fel – allt är friskt. ✓")
            return
        for entry in errors:
            self._error_list.addItem(
                f"{entry['time']}  [{entry['code']}]  {entry['message']}"
            )

    def _clear_errors(self) -> None:
        count = applog.clear_errors()
        self._fill_errors()
        QMessageBox.information(
            self,
            "Loggar",
            f"{count} fel rensades ur fel-loggen.\nApp-loggen är oförändrad (komplett).",
        )

    def _open_log_dir(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(applog.log_dir())))
