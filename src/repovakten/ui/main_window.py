"""Huvudfönstret för Repovakten (svenska).

Katalogen visar alla bevakade repon – även de utan release. Installation
kräver alltid: (1) att appen inte är spärrad, (2) att användaren väljer
paket om releasen har flera, och (3) att användaren godkänner filrapporten
innan något ändras på datorn. Nätverk och installation körs i bakgrunds-
trådar så gränssnittet aldrig fryser.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from datetime import datetime, time as clock_time, timedelta
from pathlib import Path

from PySide6.QtCore import QThread, QTimer, Qt, QUrl
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import applog, autostart
from . import icons
from .theme import build_stylesheet, default_window_size
from ..blocking import block_app, is_blocked, unblock_app
from ..catalog import InstallStatus, build_catalog_rows, updates_for_installed_apps
from ..errors import InstallationBlockedError, RepovaktenError
from ..installer import default_install_root, install_root_for
from ..models import validate_github_username
from ..releases import installable_assets, rank_assets_for_platform, select_latest_stable
from ..store import Store, default_state_path
from ..sync import SYNC_INTERVAL_SECONDS
from .dialogs import AppUpdatesDialog, AssetPickerDialog, FileReportDialog
from .donation_dialog import DonationDialog
from .settings_dialog import SettingsDialog
from .status import install_allowed_text, row_color, status_text
from .workers import (
    InstallWorker,
    PrepareInstallWorker,
    PreparedInstall,
    ScanWorker,
    SelfCheckWorker,
    SelfInstallWorker,
    SyncWorker,
)

_COLUMNS = ["App", "Språk", "Installerad version", "Senaste stabila", "Status", "Tillåtet"]


class MainWindow(QMainWindow):
    def __init__(
        self,
        store: Store | None = None,
        *,
        client_factory=None,
        state_path: Path | None = None,
    ) -> None:
        super().__init__()
        self._store = store or Store(state_path or default_state_path())
        self._client_factory = client_factory
        self._state_path = Path(state_path or self._store.path)
        self._rows = []  # CatalogRow-lista, speglar tabellens rader
        self._thread: QThread | None = None
        self._worker: object | None = None
        self._busy = False
        # Självuppdatering körs i egen tråd så den aldrig blockerar appen.
        self._self_thread: QThread | None = None
        self._self_worker: object | None = None
        self._self_plan: object | None = None
        self._prepared_temp: Path | None = None  # nedladdat paket – städas klart

        self.setWindowTitle("Repovakten")
        self._set_initial_geometry()  # fyll skärmbredden – sparat läge återställs
        self._build_ui()

        self._sync_timer = QTimer(self)
        self._sync_timer.setInterval(SYNC_INTERVAL_SECONDS * 1000)
        self._sync_timer.setTimerType(Qt.CoarseTimer)  # energisnåla uppvaknanden
        self._sync_timer.timeout.connect(self.sync_now)
        self._sync_timer.start()

        # Auto-uppdatering 00:00 varje dag – om det finns något att uppdatera.
        self._auto_mode = False
        self._auto_queue: list = []
        self._midnight_timer = QTimer(self)
        self._midnight_timer.setTimerType(Qt.CoarseTimer)
        self._midnight_timer.timeout.connect(self._auto_update_tick)
        self._schedule_midnight()

        self.refresh()
        self._pending_startup_check = True  # uppdateringskontroll efter första synken
        self.sync_now()  # synk vid appstart

    # ------------------------------------------------------------- UI-bygge

    def _build_ui(self) -> None:
        self._build_menu()
        central = QWidget(self)
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(12, 10, 12, 8)  # kompakt – allt syns, minst scroll
        layout.setSpacing(8)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        toolbar.addWidget(QLabel("Bevakade konton:"))
        self._account_combo = QComboBox(self)
        self._account_combo.currentTextChanged.connect(self._on_account_changed)
        toolbar.addWidget(self._account_combo)

        add_account = QPushButton("Lägg till konto…")
        add_account.setIcon(icons.icon(self, "konto_nytt"))
        add_account.clicked.connect(self.add_account)
        toolbar.addWidget(add_account)

        remove_account = QPushButton("Ta bort konto")
        remove_account.setIcon(icons.icon(self, "konto_bort"))
        remove_account.clicked.connect(self.remove_account)
        toolbar.addWidget(remove_account)

        toolbar.addStretch(1)
        self._sync_button = QPushButton("Synka nu")
        self._sync_button.setIcon(icons.icon(self, "synka"))
        self._sync_button.clicked.connect(self.sync_now)
        toolbar.addWidget(self._sync_button)
        layout.addLayout(toolbar)

        self._table = QTableWidget(0, len(_COLUMNS), self)
        self._table.setHorizontalHeaderLabels(_COLUMNS)
        self._table.setSelectionBehavior(QTableWidget.SelectRows)
        self._table.setSelectionMode(QTableWidget.SingleSelection)
        self._table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        # Tydliga kolumner: text klipps aldrig, appnamnet får resterande plats.
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setStretchLastSection(False)
        header.setSectionsMovable(True)  # flytta kolumner – klicka och dra
        self._table.setSortingEnabled(True)  # sortera genom att klicka på rubriken
        self._table.verticalHeader().setDefaultSectionSize(28)  # luftigare rader
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.itemSelectionChanged.connect(self._update_action_buttons)
        layout.addWidget(self._table, 1)  # tabellen får allt extra utrymme

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self._install_button = QPushButton("Installera / Uppdatera…")
        self._install_button.setObjectName("primary")  # accentfärgad huvudknapp
        self._install_button.setIcon(icons.icon(self, "installera"))
        self._install_button.clicked.connect(self.install_selected)
        actions.addWidget(self._install_button)

        self._block_button = QPushButton("Spärra installation")
        self._block_button.setIcon(icons.icon(self, "sparra"))
        self._block_button.clicked.connect(self.toggle_block_selected)
        actions.addWidget(self._block_button)

        github_button = QPushButton("Öppna på GitHub")
        github_button.setIcon(icons.icon(self, "github"))
        github_button.clicked.connect(self.open_selected_on_github)
        actions.addWidget(github_button)
        actions.addStretch(1)
        layout.addLayout(actions)

        self._status_label = QLabel("Redo.")
        self._status_label.setObjectName("statusLabel")
        self._status_label.setWordWrap(True)
        layout.addWidget(self._status_label)

        open_action = QAction("Synka nu", self)
        open_action.setIcon(icons.icon(self, "synka"))
        open_action.triggered.connect(self.sync_now)
        self.addAction(open_action)

    def _build_menu(self) -> None:
        """Menyrad – inställningar, tema, donation och uppdateringar."""
        menubar = self.menuBar()

        file_menu = menubar.addMenu("&Arkiv")
        dir_action = QAction("Installationsmapp…", self)
        dir_action.setIcon(icons.icon(self, "mapp"))
        dir_action.triggered.connect(self.choose_install_dir)
        file_menu.addAction(dir_action)
        scan_action = QAction("Sök installerade appar…", self)
        scan_action.setIcon(icons.icon(self, "sok"))
        scan_action.triggered.connect(self.scan_for_installs)
        file_menu.addAction(scan_action)
        file_menu.addSeparator()
        self._autostart_action = QAction("Starta med datorn", self)
        self._autostart_action.setIcon(icons.icon(self, "dator"))
        self._autostart_action.setCheckable(True)
        self._autostart_action.setChecked(autostart.is_enabled())
        self._autostart_action.triggered.connect(self._toggle_autostart)
        file_menu.addAction(self._autostart_action)
        file_menu.addSeparator()
        quit_action = QAction("&Avsluta", self)
        quit_action.setIcon(icons.icon(self, "avsluta"))
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        view_menu = menubar.addMenu("&Visa")
        self._theme_action = QAction("Mörkt tema", self)
        self._theme_action.setCheckable(True)
        self._theme_action.setChecked(self._store.get_theme() == "dark")
        self._theme_action.triggered.connect(self._toggle_theme)
        view_menu.addAction(self._theme_action)

        settings_menu = menubar.addMenu("&Inställningar")
        settings_action = QAction("Inställningar…", self)
        settings_action.setIcon(icons.icon(self, "info"))
        settings_action.triggered.connect(self.open_settings)
        settings_menu.addAction(settings_action)

        help_menu = menubar.addMenu("&Hjälp")
        donate_action = QAction("&Stöd projektet… 💚", self)
        donate_action.triggered.connect(self.show_donation_dialog)
        help_menu.addAction(donate_action)
        help_menu.addSeparator()
        update_action = QAction("&Sök uppdateringar…", self)
        update_action.setIcon(icons.icon(self, "uppdatera"))
        update_action.triggered.connect(lambda: self.check_self_update())
        help_menu.addAction(update_action)
        help_menu.addSeparator()
        about_action = QAction("&Om Repovakten", self)
        about_action.setIcon(icons.icon(self, "info"))
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def _toggle_autostart(self, checked: bool = False) -> None:
        """Starta med datorn: registrera/avregistrera autostart (alla OS)."""
        try:
            if checked:
                message = autostart.enable()
            else:
                autostart.disable()
                message = "Autostart av – Repovakten startas inte längre med datorn."
        except RepovaktenError as exc:
            self._fail("Autostart", str(exc), applog.AUTOSTART_FEL, exc=exc)
            self._autostart_action.setChecked(autostart.is_enabled())
            return
        self._status_label.setText(message)
        self._autostart_action.setChecked(autostart.is_enabled())

    # -------------------------------------------------- tema & fönster

    def _toggle_theme(self, checked: bool = False) -> None:
        """Växla mellan mörkt och ljust tema – valet sparas."""
        self._apply_theme("dark" if checked else "light")

    def _apply_theme(self, name: str) -> None:
        """Byt tema direkt – används av menyn och inställningarna."""
        QApplication.instance().setStyleSheet(build_stylesheet(name))
        try:
            self._store.set_theme(name)
        except RepovaktenError as exc:
            self._fail("Tema", str(exc), applog.LAGRING_FEL, exc=exc)
            return
        self._theme_action.setChecked(name == "dark")
        self._status_label.setText("Mörkt tema." if name == "dark" else "Ljust tema.")

    def _set_initial_geometry(self) -> None:
        """Sparat läge återställs – annars fylls skärmbredden med passande storlek."""
        available = self.screen().availableGeometry()
        # Går alltid att använda – men aldrig större än en liten skärm tillåter.
        self.setMinimumSize(min(760, available.width()), min(500, available.height()))
        geometry = self._store.get_window_geometry()
        if geometry is not None:
            x, y, width, height = geometry
            # Aldrig utanför skärmen – t.ex. om en extern skärm försvunnit.
            width = min(width, available.width())
            height = min(height, available.height())
            x = min(max(x, available.x()), available.x() + available.width() - width)
            y = min(max(y, available.y()), available.y() + available.height() - height)
            self.setGeometry(x, y, width, height)
            return
        width, height = default_window_size(available.width(), available.height())
        self.resize(width, height)
        # Maxhöjd: kompensera för titelraden så hela skärmens höjd används.
        try:
            margins = self.frameMargins()
            extra = margins.top() + margins.bottom()
        except Exception:
            extra = 0
        if extra:
            self.resize(width, max(240, height - extra))
        # Centrera på skärmen när inget sparat läge finns.
        frame = self.frameGeometry()
        frame.moveCenter(available.center())
        self.move(frame.topLeft())

    def closeEvent(self, event) -> None:
        """Kom ihåg fönstrets läge och storlek till nästa start."""
        try:
            geometry = self.geometry()
            self._store.set_window_geometry(
                [geometry.x(), geometry.y(), geometry.width(), geometry.height()]
            )
        except RepovaktenError:
            pass  # sparningen får aldrig stoppa avslutet
        super().closeEvent(event)

    # ------------------------------------------------- installationsmapp

    def choose_install_dir(self) -> None:
        """Välj mapp dit installerade program läggs (alla OS)."""
        current = str(install_root_for(self._store))
        chosen = QFileDialog.getExistingDirectory(
            self, "Mapp för installerade program", current
        )
        if not chosen:
            return
        try:
            if Path(chosen).resolve() == default_install_root().resolve():
                self._store.set_install_root(None)
                text = f"Installationer läggs i standardmappen: {default_install_root()}"
            else:
                self._store.set_install_root(chosen)
                text = f"Installationer läggs nu i: {chosen}"
        except RepovaktenError as exc:
            self._fail("Installationsmapp", str(exc), applog.LAGRING_FEL, exc=exc)
            return
        applog.info(text)
        self._status_label.setText(text)

    def scan_for_installs(self) -> None:
        """Sök igenom en mapp efter appar som redan är installerade."""
        if self._busy:
            return
        folder = QFileDialog.getExistingDirectory(
            self, "Mapp att söka igenom", str(install_root_for(self._store))
        )
        if not folder:
            return
        self._set_busy(True, f"Söker installerade appar i {folder}…")
        worker = ScanWorker(self._state_path, folder=Path(folder))
        self._start_worker(worker, self._on_scan_finished)

    def _on_scan_finished(self, result) -> None:
        self._set_busy(False)
        if isinstance(result, Exception):
            self._fail(
                "Sökningen misslyckades",
                str(result),
                applog.SKANNING_FEL,
                exc=result,
            )
            return
        applog.info(f"Skanning av {result.folder}: {result.summary_swedish()}")
        applog.resolve_error(applog.SKANNING_FEL)  # felet är åtgärdat
        self.refresh()
        QMessageBox.information(self, "Sökning klar", result.summary_swedish())
        self._status_label.setText(f"Sökning klar i {result.folder}.")

    def _fail(
        self,
        title: str,
        message: str,
        code: str,
        *,
        critical: bool = False,
        exc: BaseException | None = None,
    ) -> None:
        """Logga felet med felkod och visa det – användaren kan citera koden."""
        applog.error(code, f"{title}: {message}", exc=exc)
        text = f"{message}\n\nFelkod: {code} (finns även i loggen)"
        if critical:
            QMessageBox.critical(self, title, text)
        else:
            QMessageBox.warning(self, title, text)

    def show_donation_dialog(self) -> None:
        """Öppna donator-dialogen (Swish-QR, PayPal, Ko-fi)."""
        DonationDialog(self).exec()

    def show_about(self) -> None:
        from .. import __version__

        QMessageBox.about(
            self,
            "Om Repovakten",
            f"<b>Repovakten {__version__}</b><br><br>"
            "Installations- och uppdateringshanterare för GitHub-appar.<br>"
            "Gratis, utan reklam – öppen källkod på "
            '<a href="https://github.com/Tokke2/Repovakten">GitHub</a>.<br><br>'
            "Vill du stödja utvecklingen? Menyn Hjälp → Stöd projektet 💚",
        )

    # ------------------------------------------------------- självuppdatering

    def check_self_update(self, auto: bool = False) -> None:
        """Sök nyare kod i den rullande releasen och föreslå uppdatering.

        Filrapporten visas alltid INNAN något ändras; avslutas dialogen
        sker ingenting. ``auto=True`` används vid appstart och visar
        tystare statusmeddelanden vid fel.
        """
        if self._self_thread is not None:
            return  # en sökning pågår redan
        if not auto:
            self._status_label.setText("Söker uppdatering av Repovakten…")
        worker = SelfCheckWorker(self._state_path, client_factory=self._client_factory)
        self._start_worker(
            worker,
            lambda result: self._on_self_check_finished(result, auto),
            self_update=True,
        )

    def _clear_self_check_thread(self) -> None:
        self._self_thread = None
        self._self_worker = None

    def _on_self_check_finished(self, result, auto: bool) -> None:
        if isinstance(result, Exception):
            message = f"Kunde inte söka uppdatering av Repovakten: {result}"
            if auto:
                applog.error(applog.UPPDATERA_SOK_FEL, message, exc=result)
                self._status_label.setText(message)
            else:
                self._fail("Sök uppdatering", message, applog.UPPDATERA_SOK_FEL, exc=result)
            self._show_app_updates(quiet=auto)
            return
        plan = result
        self._self_plan = plan
        if not plan.has_changes:
            text = f"Repovakten kör redan koden från {plan.tag} – inga filer skiljer sig."
            if auto:
                self._status_label.setText(text)
            else:
                QMessageBox.information(self, "Sök uppdatering", text)
            self._discard_self_plan()
            self._show_app_updates(quiet=auto)
            return
        # Föreslå uppdateringen – inget ändras utan godkännande.
        dialog = FileReportDialog(
            self,
            title=f"Självuppdatering – Repovakten {plan.tag}",
            tag=plan.tag,
            report=plan.report,
            is_update=True,
        )
        dialog.setWindowTitle("Uppdatera Repovakten")
        if dialog.exec() and dialog.install_requested():
            self._status_label.setText(f"Uppdaterar Repovakten till {plan.tag}…")
            worker = SelfInstallWorker(self._state_path, zip_path=plan.zip_path, tag=plan.tag)
            self._start_worker(worker, self._on_self_install_finished)
            # Appkontrollen körs när självuppdateringen är klar.
        else:
            self._status_label.setText("Ingen ändring gjord – du kör samma kod som förut.")
            self._discard_self_plan()
            self._show_app_updates(quiet=auto)

    def _on_self_install_finished(self, result) -> None:
        if isinstance(result, Exception):
            self._fail(
                "Självuppdatering",
                f"Uppdateringen misslyckades: {result}\n\nDen gamla kopian är återställd.",
                applog.UPPDATERA_FEL,
                exc=result,
            )
            self._status_label.setText("Självuppdateringen misslyckades – gamla kopian kvar.")
            self._discard_self_plan()
            return
        applog.info(f"Självuppdaterad till {result.tag}")
        applog.resolve_error(applog.UPPDATERA_FEL)  # fel är åtgärdat
        applog.resolve_error(applog.UPPDATERA_SOK_FEL)
        self._discard_self_plan()
        # Automatisk omstart och start efter uppdateringen (hård regel).
        self._status_label.setText(f"Repovakten {result.tag} uppdaterad – startar om…")
        QTimer.singleShot(1500, self._restart_app)

    def _discard_self_plan(self) -> None:
        plan, self._self_plan = self._self_plan, None
        if plan is not None:
            shutil.rmtree(plan.temp_dir, ignore_errors=True)

    def _show_app_updates(self, quiet: bool = False) -> None:
        """Kolla installerade appar efter uppdateringar och erbjud dem."""
        self._store.reload()  # färsk data från senaste synken
        updates = updates_for_installed_apps(self._store)
        if not updates:
            if not quiet:
                self._status_label.setText("Inga installerade appar har uppdateringar.")
            return
        names = ", ".join(row.repo.full_name for row in updates)
        self._status_label.setText(f"Uppdateringar finns för: {names}")
        chosen = AppUpdatesDialog.choose(self, updates)
        if chosen is not None:
            self._install_row(chosen)

    # ----------------------------------------------- 00:00 auto-uppdatering

    def open_settings(self) -> None:
        """Inställningar: Allmänt (tema), Profiler (endast profil-appar) och Loggar."""
        dialog = SettingsDialog(
            self,
            self._store,
            self._rows,
            on_theme_change=self._apply_theme,
        )
        dialog.exec()

    def _schedule_midnight(self) -> None:
        """Tidpunkt för nästa 00:00 – energisnål grov timer."""
        now = datetime.now()
        midnight = datetime.combine(now.date() + timedelta(days=1), clock_time.min)
        ms = max(60_000, int((midnight - now).total_seconds() * 1000))
        self._midnight_timer.start(ms)

    def _auto_update_tick(self) -> None:
        """00:00: sök och installera uppdateringar automatiskt, starta sedan om."""
        self._schedule_midnight()
        if self._busy or self._auto_mode:
            return  # försök igen nästa dygn
        self._auto_mode = True
        self._auto_queue = []
        self._status_label.setText("Auto-uppdatering 00:00 – söker uppdateringar…")
        self.sync_now()  # vid klart → _on_sync_finished → _auto_next

    def _auto_next(self) -> None:
        """Nästa steg: appuppdateringar i kön, sedan självuppdatering + omstart."""
        if self._auto_queue:
            self._auto_install_row(self._auto_queue.pop(0))
            return
        if self._self_thread is None:
            worker = SelfCheckWorker(self._state_path, client_factory=self._client_factory)
            self._start_worker(worker, self._on_auto_self_check, self_update=True)
        else:
            self._finish_auto("Auto-uppdatering klar – inga nya uppdateringar.")

    def _auto_install_row(self, row) -> None:
        """Installera en uppdatering utan dialog (00:00) – samma säkra flöde."""
        entry = self._store.get_entry(row.repo.id)
        stable = select_latest_stable(entry.releases) if entry else None
        assets = installable_assets(stable) if stable else []
        if not stable or not assets:
            self._auto_next()
            return
        asset = rank_assets_for_platform(assets)[0].asset
        self._set_busy(True, f"Auto-uppdaterar {row.repo.full_name}…")
        worker = PrepareInstallWorker(
            self._state_path,
            repo_id=row.repo.id,
            tag=stable.tag_name,
            asset=asset,
        )
        self._start_worker(worker, lambda result: self._on_auto_prepare(result, row.repo.id))

    def _on_auto_prepare(self, result, repo_id: int) -> None:
        self._set_busy(False)
        if isinstance(result, Exception):
            applog.error(
                applog.INSTALL_FORBEREDELSE_FEL,
                f"Auto-uppdatering av repo {repo_id} misslyckades: {result}",
                exc=result,
            )
            self._auto_next()
            return
        prepared: PreparedInstall = result
        self._prepared_temp = prepared.temp_dir
        self._set_busy(True, f"Installerar {prepared.tag}…")
        worker = InstallWorker(
            self._state_path,
            zip_path=prepared.zip_path,
            repo_id=prepared.repo_id,
            tag=prepared.tag,
            full_name=prepared.full_name,
            install_dir=prepared.install_dir,
        )
        self._start_worker(worker, self._on_install_finished)

    def _on_auto_self_check(self, result) -> None:
        if isinstance(result, Exception):
            applog.error(
                applog.UPPDATERA_SOK_FEL,
                f"Auto-uppdatering: kunde inte söka uppdatering: {result}",
                exc=result,
            )
            self._finish_auto(f"Auto-uppdatering klar med fel: {result}")
            return
        plan = result
        self._self_plan = plan
        if not plan.has_changes:
            self._discard_self_plan()
            self._finish_auto("Auto-uppdatering klar – inga nya uppdateringar.")
            return
        self._status_label.setText(f"Auto-uppdaterar Repovakten till {plan.tag}…")
        worker = SelfInstallWorker(self._state_path, zip_path=plan.zip_path, tag=plan.tag)
        self._start_worker(worker, self._on_auto_self_install)

    def _on_auto_self_install(self, result) -> None:
        if isinstance(result, Exception):
            applog.error(
                applog.UPPDATERA_FEL,
                f"Auto-uppdatering av Repovakten misslyckades: {result}",
                exc=result,
            )
            self._discard_self_plan()
            self._finish_auto(f"Auto-uppdateringen misslyckades: {result}")
            return
        applog.info(f"Självuppdaterad till {result.tag} (auto 00:00)")
        self._discard_self_plan()
        self._finish_auto(
            f"Repovakten {result.tag} uppdaterad – startar om…", restart=True
        )

    def _finish_auto(self, message: str, *, restart: bool = False) -> None:
        self._auto_mode = False
        self._auto_queue = []
        self._status_label.setText(message)
        if restart:
            QTimer.singleShot(1500, self._restart_app)

    def _restart_app(self) -> None:
        """Starta om Repovakten – ny process startas dold (inget terminalfönster)."""
        command = [sys.executable, "-m", "repovakten"]
        try:
            if sys.platform.startswith("win"):
                subprocess.Popen(
                    command,
                    creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW,
                    close_fds=True,
                )
            else:
                subprocess.Popen(
                    command,
                    start_new_session=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        except OSError as exc:
            applog.warning(applog.ALLMANT_FEL, f"Kunde inte starta om automatiskt: {exc}")
            self._status_label.setText(
                "Starta om Repovakten manuellt för att använda den nya koden."
            )
            return
        app = QApplication.instance()
        if app is not None:
            app.quit()

    # ------------------------------------------------------------- data

    def refresh(self) -> None:
        """Ladda om katalogen från lagret och rita om tabellen."""
        self._rows = build_catalog_rows(self._store)
        # En ommålning i stället för en per cell – snabbare och energisnålare.
        self._table.setUpdatesEnabled(False)
        self._table.setSortingEnabled(False)
        try:
            self._table.setRowCount(len(self._rows))
            for index, row in enumerate(self._rows):
                values = [
                    row.repo.full_name,
                    row.repo.language or "–",
                    row.installed_version or "–",
                    row.latest_stable_tag or "–",
                    status_text(row.status),
                    install_allowed_text(row.install_allowed),
                ]
                for column, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    if column == 4:  # statuscellen färgas
                        color = row_color(row.status)
                        if color:
                            item.setBackground(color)
                    self._table.setItem(index, column, item)
        finally:
            self._table.setSortingEnabled(True)
            self._table.setUpdatesEnabled(True)

        accounts = self._store.accounts()
        current = self._account_combo.currentText()
        self._account_combo.blockSignals(True)
        self._account_combo.clear()
        self._account_combo.addItems(accounts)
        if current in accounts:
            self._account_combo.setCurrentText(current)
        self._account_combo.blockSignals(False)
        self._update_action_buttons()

    def _selected_row(self):
        row = self._table.currentRow()
        if 0 <= row < len(self._rows):
            return self._rows[row]
        return None

    def _update_action_buttons(self) -> None:
        row = self._selected_row()
        if row is None:
            self._install_button.setEnabled(False)
            self._block_button.setEnabled(False)
            return
        self._install_button.setEnabled(row.can_install and not self._busy)
        self._block_button.setEnabled(not self._busy)
        blocked = is_blocked(self._store, row.repo.id)
        self._block_button.setText("Tillåt igen" if blocked else "Spärra installation")

    def _on_account_changed(self, _text: str) -> None:
        # Att byta konto ändrar ingenting i katalogen – alla bevakade konton
        # visas samtidigt. (Kombon är bara en snabbvy/förval.)
        pass

    # ------------------------------------------------------------- konton

    def add_account(self) -> None:
        name, ok = QInputDialog.getText(self, "Lägg till konto", "GitHub-användarnamn:")
        if not ok:
            return
        name = name.strip()
        if not name:
            return
        try:
            normalized = validate_github_username(name)
        except RepovaktenError as exc:
            QMessageBox.warning(self, "Ogiltigt användarnamn", str(exc))
            return
        self._store.add_account(normalized)
        self.refresh()
        self._status_label.setText(f"Konto {normalized} bevakas. Synkar…")
        self.sync_now()

    def remove_account(self) -> None:
        account = self._account_combo.currentText()
        if not account:
            return
        answer = QMessageBox.question(
            self,
            "Ta bort konto",
            f"Sluta bevaka {account}?\n\n"
            "Katalogen behålls, men kontot synkas inte längre. "
            "Spärrar och installationer påverkas inte.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self._store.remove_account(account)
        self.refresh()
        self._status_label.setText(f"Konto {account} borttaget.")

    # ------------------------------------------------------------- synk

    def sync_now(self) -> None:
        if self._busy:
            return
        self._set_busy(True, "Synkar mot GitHub…")
        worker = SyncWorker(self._state_path, client_factory=self._client_factory)
        self._start_worker(worker, self._on_sync_finished)

    def _on_sync_finished(self, result) -> None:
        self._set_busy(False)
        if isinstance(result, Exception):
            self._fail("Synk misslyckades", str(result), applog.SYNK_FEL, exc=result)
            self._status_label.setText(f"Synk misslyckades: {result}")
        else:
            applog.info(f"Synk klar: {result.summary_swedish()}")
            applog.resolve_error(applog.SYNK_FEL)  # felet är åtgärdat
            self.refresh()
            self._status_label.setText(result.summary_swedish())
        if self._auto_mode:
            self._auto_next()
            return
        if getattr(self, "_pending_startup_check", False):
            self._pending_startup_check = False
            self.check_self_update(auto=True)  # själv + installerade appar

    # ------------------------------------------------------------- installation

    def install_selected(self) -> None:
        row = self._selected_row()
        if row is not None:
            self._install_row(row)

    def _install_row(self, row) -> None:
        """Installera/uppdatera en katalograd (samma flöde som tabellknappen)."""
        if row is None or self._busy:
            return
        if not row.can_install:
            if row.status is InstallStatus.BLOCKED:
                QMessageBox.information(
                    self,
                    "Spärrad",
                    "Denna app är spärrad av admin och kan inte installeras eller uppdateras.",
                )
            else:
                QMessageBox.information(
                    self,
                    "Kan inte installeras",
                    f"Status: {status_text(row.status)}. "
                    "Det finns inget installerbart ZIP-paket i den senaste stabila releasen.",
                )
            return

        entry = self._store.get_entry(row.repo.id)
        stable = select_latest_stable(entry.releases) if entry else None
        assets = installable_assets(stable) if stable else []
        if not assets:
            QMessageBox.information(
                self,
                "Inget paket",
                "Den senaste stabila releasen innehåller inget ZIP-paket att installera.",
            )
            return

        if len(assets) == 1:
            asset = assets[0]
        else:
            suggestions = rank_assets_for_platform(assets)
            chosen = AssetPickerDialog.choose(self, suggestions, stable.tag_name)
            if chosen is None:
                return
            asset = chosen.asset

        self._set_busy(True, f"Laddar ner {asset.name}…")
        worker = PrepareInstallWorker(
            self._state_path,
            repo_id=row.repo.id,
            tag=stable.tag_name,
            asset=asset,
        )
        self._start_worker(worker, lambda result: self._on_prepare_finished(result, row.repo.id))

    def _on_prepare_finished(self, result, repo_id: int) -> None:
        self._set_busy(False)
        if isinstance(result, Exception):
            self._fail(
                "Kunde inte förbereda installation",
                str(result),
                applog.INSTALL_FORBEREDELSE_FEL,
                exc=result,
            )
            self._status_label.setText(f"Förberedelse misslyckades: {result}")
            return
        prepared: PreparedInstall = result
        is_update = self._store.get_install(repo_id) is not None
        dialog = FileReportDialog(
            self,
            title=prepared.full_name,
            tag=prepared.tag,
            report=prepared.report,
            is_update=is_update,
        )
        accepted = dialog.exec() == dialog.Accepted
        if not accepted or not dialog.install_requested():
            shutil.rmtree(prepared.temp_dir, ignore_errors=True)  # minne: städa nedladdningen
            self._status_label.setText("Avbrutet – inget ändrat.")
            return

        self._prepared_temp = prepared.temp_dir
        self._set_busy(True, f"Installerar {prepared.tag}…")
        worker = InstallWorker(
            self._state_path,
            zip_path=prepared.zip_path,
            repo_id=prepared.repo_id,
            tag=prepared.tag,
            full_name=prepared.full_name,
            install_dir=prepared.install_dir,
        )
        self._start_worker(worker, self._on_install_finished)

    def _on_install_finished(self, result) -> None:
        self._set_busy(False)
        if self._prepared_temp is not None:
            shutil.rmtree(self._prepared_temp, ignore_errors=True)  # paketet är använt
            self._prepared_temp = None
        if isinstance(result, InstallationBlockedError):
            self._fail("Spärrad", str(result), applog.INSTALL_SPARRAD)
            self._status_label.setText("Installation avbruten – appen är spärrad.")
            self.refresh()
            if self._auto_mode:
                self._auto_next()
            return
        if isinstance(result, Exception):
            self._fail(
                "Installation misslyckades",
                str(result),
                applog.INSTALL_FEL,
                critical=True,
                exc=result,
            )
            self._status_label.setText(f"Installation misslyckades: {result}")
            if self._auto_mode:
                self._auto_next()
            return
        applog.info(
            f"Installerad: {result.record.repo_full_name} {result.record.installed_tag}"
        )
        applog.resolve_error(applog.INSTALL_FEL)  # fel är åtgärdat
        applog.resolve_error(applog.INSTALL_FORBEREDELSE_FEL)
        self.refresh()
        if self._auto_mode:
            self._status_label.setText(
                f"{result.record.repo_full_name} {result.record.installed_tag} uppdaterad (auto)."
            )
            self._auto_next()
            return
        backup_text = f"\nTidigare kopia sparad i:\n{result.backup_dir}" if result.backup_dir else ""
        QMessageBox.information(
            self,
            "Klart",
            f"{result.record.repo_full_name} {result.record.installed_tag} är installerad.{backup_text}",
        )
        self._status_label.setText(
            f"{result.record.repo_full_name} {result.record.installed_tag} installerad."
        )

    # ------------------------------------------------------------- spärr

    def toggle_block_selected(self) -> None:
        row = self._selected_row()
        if row is None:
            return
        repo_id = row.repo.id
        if is_blocked(self._store, repo_id):
            unblock_app(self._store, repo_id)
            self._status_label.setText(f"{row.repo.full_name} är tillåten igen.")
        else:
            reason, ok = QInputDialog.getText(
                self,
                "Spärra installation",
                f"Spärra {row.repo.full_name}?\n\n"
                "En spärrad app kan visas men inte installeras eller uppdateras. "
                "En redan installerad kopia raderas INTE.\n\nOrsak (valfritt):",
            )
            if not ok:
                return
            block_app(self._store, repo_id, reason=reason.strip())
            self._status_label.setText(f"{row.repo.full_name} är spärrad.")
        self.refresh()

    # ------------------------------------------------------------- övrigt

    def open_selected_on_github(self) -> None:
        row = self._selected_row()
        if row is None or not row.repo.html_url:
            return
        QDesktopServices.openUrl(QUrl(row.repo.html_url))

    # ------------------------------------------------------------- trådar

    def _start_worker(self, worker, on_finished, *, self_update: bool = False) -> None:
        """Starta arbetaren i egen tråd – klart-signalen hanteras i huvudtråden.

        Vi kopplar via en QMainWindow-metod med QueuedConnection. En lambda
        eller partial kopplad direkt mot ``finished`` kan annars köras i
        arbetstråden (beror på PySide6-version) – då skapas dialoger och
        widgets i fel tråd, vilket ger Qt-varningar om föräldrar, timrar
        och omritningar.
        """
        worker._ui_callback = on_finished
        thread = QThread(self)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._worker_finished, Qt.QueuedConnection)
        worker.finished.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        if self_update:
            thread.finished.connect(self._clear_self_check_thread)
            self._self_thread = thread
            self._self_worker = worker  # behåll referens tills tråden är klar
        else:
            self._thread = thread
            self._worker = worker
        thread.start()

    def _worker_finished(self, result) -> None:
        """Körs alltid i huvudtråden – anropar det sparade klart-callbacket."""
        worker = self.sender()
        callback = getattr(worker, "_ui_callback", None) if worker is not None else None
        if callback is not None:
            worker._ui_callback = None
            callback(result)
        if worker is self._worker:
            self._worker = None  # släpp Python-referensen (minneshantering)

    def _set_busy(self, busy: bool, message: str | None = None) -> None:
        self._busy = busy
        self._sync_button.setEnabled(not busy)
        if message:
            self._status_label.setText(message)
        self._update_action_buttons()
