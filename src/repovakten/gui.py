"""Startpunkt för Repovakten GUI: ``python -m repovakten.gui`` eller ``repovakten-gui``."""
from __future__ import annotations

import sys

from . import __version__


def _enable_crisp_dpi() -> None:
    """Skarp rendering på skalade och högupplösta skärmar (Windows).

    Utan per-monitor-DPI-medvetenhet kan Windows bitmapsträcka fönstret,
    vilket ger grumlig text och kanter. Qt ordnar detta själv – men bara om
    ingen annan hunnit först, så vi gör det uttryckligen innan fönstret
    skapas.
    """
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes

        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PER_MONITOR_AWARE
        except Exception:
            pass  # äldre Windows – systemets DPI-användning duger


def _install_qt_log_handler() -> None:
    """Skicka Qt:s egna meddelanden (varningar/fel) till apploggen med felkod."""
    from PySide6.QtCore import QtMsgType, qInstallMessageHandler

    from . import applog

    def handler(mode, _context, message) -> None:
        text = str(message).strip()
        if mode == QtMsgType.QtWarningMsg:
            applog.warning(applog.QT_VARNING, f"Qt-varning: {text}")
        elif mode in (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
            applog.error(applog.QT_KRITISK, f"Qt-fel: {text}")
        else:
            applog.info(f"Qt: {text}")

    qInstallMessageHandler(handler)


def main(argv: list[str] | None = None, *, start_minimized: bool = False) -> int:
    from . import applog

    applog.setup()  # egen loggmapp i appmappen – se applog.py

    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print(
            "Repovakten GUI kräver PySide6. Installera med:\n"
            '  pip install "repovakten[gui]"',
            file=sys.stderr,
        )
        return 2

    _install_qt_log_handler()
    _enable_crisp_dpi()
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont, QGuiApplication

    from .platforminfo import current_os
    from .store import Store
    from .ui import MainWindow, icons
    from .ui.theme import build_stylesheet, font_families

    # Bråkdelsskalning (125 %, 150 %) ska inte rundas och sträckas ut.
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("Repovakten")
    app.setApplicationVersion(__version__)

    # Design: typsnittskedja per OS, tema (sparat val) och appikon.
    platform = current_os()
    font = QFont()
    font.setFamilies(font_families(platform))
    font.setPointSize(10)
    if platform == "windows":
        # Skarpare text: hinta glyferna mot pixelnätet i stället för att
        # rendera mjukt (som blir grumligt på skalade skärmar).
        font.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
    app.setFont(font)
    store = Store()
    app.setStyleSheet(build_stylesheet(store.get_theme()))
    app.setWindowIcon(icons.app_icon())

    window = MainWindow()
    if start_minimized:
        window.showMinimized()  # autostartläge: fönstret startar minimerat
    else:
        window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
