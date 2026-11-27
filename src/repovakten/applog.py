"""Avancerad loggning med felkoder för Repovakten.

Loggmappen ligger i appmappen: ``<appmapp>/logs/`` och innehåller

- ``repovakten.log`` – den kompletta app-loggen (roteras, 4 × 1 MB),
- ``fel.log`` – **endast aktiva fel** (felkod + meddelande). När ett fel är
  åtgärdat tas det bort ur filen (automatiskt via :func:`resolve_error`
  eller manuellt i Inställningar → Loggar),
- ``arkiv/`` – gårdagens loggar arkiveras hit med datum i filnamnet och
  raderas automatiskt efter **7 dagar**.

Varje fel får en stabil **felkod** (t.ex. ``SYNK-001``) som både skrivs till
loggen och visas för användaren – då går fel att rapportera exakt, utan att
känna till tekniska detaljer.

Modulen är Qt-fri och kraschar aldrig appen: om appmappen inte går att
skriva i används ``~/.repovakten/logs`` i stället. Sessionen börjar med en
rad med version och miljö.
"""
from __future__ import annotations

import logging
import os
import shutil
import sys
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path

# ------------------------------------------------------------ felkoder
# Stabila strängar – citeras i felrapporter och finns kvar mellan versioner.

SYNK_FEL = "SYNK-001"                  # synk mot GitHub misslyckades
INSTALL_FORBEREDELSE_FEL = "INSTALL-001"  # paketet kunde inte hämtas/jämföras
INSTALL_FEL = "INSTALL-002"            # installationen misslyckades (återställd)
INSTALL_SPARRAD = "INSTALL-003"        # appen är spärrad av admin
UPPDATERA_SOK_FEL = "UPPDATERA-001"    # kunde inte söka uppdatering
UPPDATERA_FEL = "UPPDATERA-002"        # självuppdateringen misslyckades
AUTOSTART_FEL = "AUTOSTART-001"        # autostart kunde inte ställas in
SKANNING_FEL = "SKANNING-001"          # mappskanning misslyckades
LAGRING_FEL = "LAGRING-001"            # state.json kunde inte läsas/skrivas
DONATION_FEL = "DONATION-001"          # donationsdialogen kunde inte visas
QT_VARNING = "QT-001"                  # varning från Qt-ramverket
QT_KRITISK = "QT-002"                  # kritiskt Qt-fel
ALLMANT_FEL = "ALLMANT-001"            # övriga fel

#: Alla felkoder – testar att de är unika och finns med i dokumentationen.
CODES = (
    SYNK_FEL,
    INSTALL_FORBEREDELSE_FEL,
    INSTALL_FEL,
    INSTALL_SPARRAD,
    UPPDATERA_SOK_FEL,
    UPPDATERA_FEL,
    AUTOSTART_FEL,
    SKANNING_FEL,
    LAGRING_FEL,
    DONATION_FEL,
    QT_VARNING,
    QT_KRITISK,
    ALLMANT_FEL,
)

# ------------------------------------------------------------ konfiguration

LOG_FILENAME = "repovakten.log"
ERROR_LOG_FILENAME = "fel.log"
ARCHIVE_DIRNAME = "arkiv"
ARCHIVE_MAX_DAYS = 7
_LOGGER_NAME = "repovakten"
_MAX_BYTES = 1_000_000
_BACKUP_COUNT = 3
_configured: Path | None = None


class _CodeFilter(logging.Filter):
    """Se till att varje post har ett ``code``-fält för formatsträngen."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "code"):
            record.code = "-----"
        return True


def app_root() -> Path:
    """Appmappen – katalogen som innehåller ``repovakten``-paketet."""
    import repovakten

    return Path(repovakten.__file__).resolve().parent.parent


def log_dir(root: Path | None = None) -> Path:
    """Loggmappen – en undermapp till appmappen.

    ``REPOVAKTEN_LOGS`` åsidosätter läget (tester och CI skriver aldrig i
    den riktiga appmappen).
    """
    if root is not None:
        return Path(root) / "logs"
    override = os.environ.get("REPOVAKTEN_LOGS")
    if override:
        return Path(override)
    return app_root() / "logs"


def setup(*, root: Path | None = None, level: int = logging.INFO) -> Path:
    """Konfigurera loggningen (idempotent). Returnerar loggmappen."""
    global _configured
    if _configured is not None:
        return _configured

    logger = logging.getLogger(_LOGGER_NAME)
    directory = log_dir(root)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / ".write-test"
        probe.write_text("", encoding="utf-8")
        probe.unlink()
    except OSError:
        # Appmappen skrivskyddad – logga i hemmet i stället, aldrig krascha.
        directory = Path.home() / ".repovakten" / "logs"
        directory.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)-7s [%(code)s] %(name)s: %(message)s"
    )
    code_filter = _CodeFilter()

    file_handler = RotatingFileHandler(
        directory / LOG_FILENAME,
        maxBytes=_MAX_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(code_filter)
    logger.addHandler(file_handler)

    # Varningar och värre syns även i konsolen.
    console = logging.StreamHandler()
    console.setLevel(logging.WARNING)
    console.setFormatter(formatter)
    console.addFilter(code_filter)
    logger.addHandler(console)

    logger.setLevel(level)
    logger.propagate = False
    _configured = directory
    try:
        archive_old_logs(root=root)
    except Exception:  # loggning ska aldrig krascha appen
        pass
    session()
    return directory


def session() -> None:
    """Skriv en sessionsrad med version och miljö i början av varje körning."""
    try:
        from . import __version__
        from .platforminfo import current_arch, current_os

        info(
            f"Session: Repovakten {__version__} "
            f"({current_os()} {current_arch()}, Python {sys.version.split()[0]})"
        )
    except Exception:  # loggning ska aldrig krascha appen
        pass


# ------------------------------------------------------------ skrivning


def _logger() -> logging.Logger:
    if _configured is None:
        setup()
    return logging.getLogger(_LOGGER_NAME)


def error(code: str, message: str, *, exc: BaseException | None = None) -> str:
    """Logga ett fel med felkod och eventuellt undantag. Returnerar koden."""
    _logger().error("%s", message, extra={"code": code}, exc_info=exc)
    try:
        _record_active_error(code, message)
    except Exception:
        pass  # fel-loggen får aldrig krascha appen
    return code


def warning(code: str, message: str) -> str:
    """Logga en varning med felkod. Returnerar koden."""
    _logger().warning("%s", message, extra={"code": code})
    return code


def info(message: str) -> None:
    """Logga en händelse (ingen felkod)."""
    _logger().info("%s", message)


# ---------------------------------------------------------- arkiv & fel-logg

def _current_dir() -> Path:
    """Den katalog som loggningen faktiskt använder (utan att konfigurera om)."""
    if _configured is not None:
        return _configured
    return log_dir()


def archive_old_logs(root: Path | None = None) -> list[Path]:
    """Arkivera gårdagens loggar och radera arkiv äldre än 7 dagar.

    Loggfiler med datum *före idag* (efter filens ändringstid) flyttas till
    ``arkiv/repovakten-YYYY-MM-DD.log``. Arkiv som är äldre än
    ``ARCHIVE_MAX_DAYS`` dagar raderas. Returnerar de flyttade filerna.
    """
    directory = log_dir(root)
    moved: list[Path] = []
    if not directory.is_dir():
        return moved
    archive_dir = directory / ARCHIVE_DIRNAME
    today = datetime.now().date()

    for path in sorted(directory.glob(f"{LOG_FILENAME}*")):
        if not path.is_file() or path.name.startswith(ERROR_LOG_FILENAME):
            continue
        try:
            file_date = datetime.fromtimestamp(path.stat().st_mtime).date()
        except OSError:
            continue
        if file_date >= today:
            continue  # dagens logg – ligger kvar
        try:
            archive_dir.mkdir(parents=True, exist_ok=True)
            dest = archive_dir / f"{LOG_FILENAME.removesuffix('.log')}-{file_date.isoformat()}.log"
            if dest.exists():  # flera rotationer samma dag – slå ihop
                with dest.open("ab") as out, path.open("rb") as src:
                    out.write(src.read())
                path.unlink()
            else:
                shutil.move(str(path), str(dest))
            moved.append(dest)
        except OSError:
            continue

    # Radera arkiv äldre än 7 dagar (namnet bär datumet).
    if archive_dir.is_dir():
        for path in archive_dir.glob("*.log"):
            file_date = None
            stem = path.stem  # t.ex. repovakten-2026-11-17
            if len(stem) >= 10:
                try:
                    file_date = datetime.fromisoformat(stem[-10:]).date()
                except ValueError:
                    file_date = None
            if file_date is None:
                try:
                    file_date = datetime.fromtimestamp(path.stat().st_mtime).date()
                except OSError:
                    continue
            if today - file_date > timedelta(days=ARCHIVE_MAX_DAYS):
                try:
                    path.unlink()
                except OSError:
                    continue
    return moved


def error_log_path(root: Path | None = None) -> Path:
    """Sökvägen till fel-loggen (aktiva fel)."""
    directory = _current_dir() if root is None else log_dir(root)
    return directory / ERROR_LOG_FILENAME


def _write_error_log(lines: list[str]) -> None:
    path = error_log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    text = "".join(line + "\n" for line in lines)
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _record_active_error(code: str, message: str) -> None:
    """Lägg till (eller uppdatera) felet i fel-loggen – samma kod en gång."""
    entries = [e for e in active_errors() if e["code"] != code]
    entries.append(
        {
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "code": code,
            "message": message,
        }
    )
    _write_error_log([_format_error_entry(e) for e in entries])


def _format_error_entry(entry: dict) -> str:
    return f"{entry['time']} [{entry['code']}] {entry['message']}"


def active_errors() -> list[dict]:
    """Alla aktiva fel i fel-loggen som dictar ``time/code/message``."""
    path = error_log_path()
    if not path.is_file():
        return []
    entries: list[dict] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if len(line) < 20 or line[19] != " " or not line.startswith("20"):
            continue
        try:
            stamp, rest = line[:19], line[20:]
            code, message = rest.split("] ", 1)
            code = code.lstrip("[")
        except ValueError:
            continue
        entries.append({"time": stamp, "code": code, "message": message})
    return entries


def resolve_error(code: str) -> int:
    """Ta bort ett fel ur fel-loggen (felet är åtgärdat). Returnerar antalet."""
    entries = [e for e in active_errors() if e["code"] != code]
    removed = len(active_errors()) - len(entries)
    if removed:
        _write_error_log([_format_error_entry(e) for e in entries])
    return removed


def clear_errors() -> int:
    """Töm fel-loggen – alla fel anses åtgärdade. Returnerar antalet."""
    entries = active_errors()
    if entries:
        _write_error_log([])
    return len(entries)
