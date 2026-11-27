"""Windows USB instrument driver detection and ArgyllCMS driver helpers."""

from __future__ import annotations

import contextlib
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from DisplayCAL import config
from DisplayCAL.argyll import (
    get_argyll_util,
    get_local_argyll_bin,
    parse_argyll_version_string,
)
from DisplayCAL.argyll_instruments import instruments as all_instruments
from DisplayCAL.config import getcfg

if sys.platform == "win32":
    import pythoncom

    try:
        import wmi
    except ImportError:  # pragma: no cover - optional runtime dep
        wmi = None
else:  # pragma: no cover - non-Windows
    pythoncom = None
    wmi = None

COLORMUNKI_SMILE_NAME = "ColorMunki Smile"
COLORMUNKI_SMILE_VID = 0x0765
COLORMUNKI_SMILE_PID = 0x6003
COLORMUNKI_SMILE_HWID = r"USB\VID_0765&PID_6003"


@dataclass(frozen=True)
class ConnectedUSBInstrument:
    """Represents a connected non-HID measurement instrument on Windows."""

    name: str
    vid: int
    pid: int
    device_id: str
    service: str
    pnp_class: str
    status: str
    needs_driver: bool


def get_non_hid_instrument_usb_ids() -> dict[tuple[int, int], list[str]]:
    """Return deduplicated instrument names keyed by ``(vid, pid)``.

    Only non-HID USB instruments are included.

    Returns:
        dict[tuple[int, int], list[str]]: Mapping of ``(vid, pid)`` pairs to
            deduplicated instrument display names.
    """
    usb_ids: dict[tuple[int, int], list[str]] = {}
    for instrument_name, instrument in all_instruments.items():
        entries = instrument.get("usb_ids") or ()
        for entry in entries:
            if entry.get("hid"):
                continue
            usb_id = (entry["vid"], entry["pid"])
            names = usb_ids.setdefault(usb_id, [])
            if instrument_name not in names:
                names.append(instrument_name)
    return usb_ids


def _has_usb_driver_files(usb_dir: str) -> bool:
    """Return whether ``usb_dir`` contains ArgyllCMS USB driver files."""
    if not os.path.isdir(usb_dir):
        return False
    return any(
        os.path.isfile(os.path.join(usb_dir, name))
        for name in (
            "ArgyllCMS_install_USB.exe",
            "ArgyllCMS.inf",
            "ArgyllCMS_uninstall_USB.exe",
        )
    )


def _sorted_dl_usb_dirs(dl_dir: str) -> list[str]:
    """Return ``Argyll_V*/usb`` directories under ``dl_dir`` sorted newest first."""
    if not os.path.isdir(dl_dir):
        return []
    try:
        entries = list(Path(dl_dir).iterdir())
    except OSError:
        return []
    dl_entries: list[tuple[tuple[tuple[int, int | str], ...], str]] = []
    for entry in entries:
        try:
            if not (entry.is_dir() and entry.name.startswith("Argyll_V")):
                continue
        except OSError:
            continue
        ver_parts = parse_argyll_version_string(entry.name[len("Argyll_V") :])
        sort_key = tuple(
            (1, p) if isinstance(p, int) else (0, str(p)) for p in ver_parts
        )
        dl_entries.append((sort_key, str(entry / "usb")))
    dl_entries.sort(key=lambda item: item[0], reverse=True)
    return [usb_path for _, usb_path in dl_entries]


def find_argyll_usb_dir(
    argyll_bin_dir: str | None = None,
    argyll_version_string: str | None = None,
) -> str | None:
    """Locate the ArgyllCMS ``usb`` directory containing Windows driver files.

    Args:
        argyll_bin_dir: Currently active ArgyllCMS ``bin`` directory, if known.
        argyll_version_string: Active ArgyllCMS version string, if known.

    Returns:
        str | None: Path to the ``usb`` directory, or ``None`` if not found.
    """
    candidates: list[str] = []

    def add_bin_candidates(bin_dir: str | None) -> None:
        if not bin_dir:
            return
        norm = bin_dir.rstrip(os.path.sep)
        candidates.append(os.path.join(os.path.dirname(norm), "usb"))
        candidates.append(os.path.join(norm, "usb"))

    add_bin_candidates(getcfg("argyll.dir"))
    add_bin_candidates(argyll_bin_dir)

    dispcal_exe = get_argyll_util("dispcal")
    if dispcal_exe:
        add_bin_candidates(os.path.dirname(dispcal_exe))

    add_bin_candidates(get_local_argyll_bin())

    dl_dir = os.path.join(config.DATA_HOME, "dl")
    if argyll_version_string and argyll_version_string != "0.0.0":
        candidates.append(
            os.path.join(dl_dir, f"Argyll_V{argyll_version_string}", "usb")
        )

    candidates.extend(_sorted_dl_usb_dirs(dl_dir))

    seen: set[str] = set()
    for candidate in candidates:
        norm_candidate = os.path.normpath(candidate)
        key = os.path.normcase(norm_candidate)
        if key in seen:
            continue
        seen.add(key)
        if _has_usb_driver_files(norm_candidate):
            return norm_candidate
    return None


def find_argyll_usb_installer(
    usb_dir: str | None,
) -> tuple[str | None, str | None]:
    """Resolve the Windows USB driver installer and its invocation kind.

    Args:
        usb_dir: ArgyllCMS ``usb`` directory path.

    Returns:
        tuple[str | None, str | None]: ``(path, kind)`` where ``kind`` is
            ``"libwdi"`` when both ``ArgyllCMS_install_USB.exe`` and
            ``ArgyllCMS.inf`` exist, ``"inf"`` when only ``ArgyllCMS.inf``
            exists, or ``(None, None)`` otherwise.
    """
    if not usb_dir or not os.path.isdir(usb_dir):
        return None, None
    exe_path = os.path.join(usb_dir, "ArgyllCMS_install_USB.exe")
    inf_path = os.path.join(usb_dir, "ArgyllCMS.inf")
    if os.path.isfile(exe_path) and os.path.isfile(inf_path):
        return exe_path, "libwdi"
    if os.path.isfile(inf_path):
        return inf_path, "inf"
    return None, None


def find_argyll_usb_uninstaller(usb_dir: str | None) -> str | None:
    """Return ``ArgyllCMS_uninstall_USB.exe`` inside ``usb_dir`` if present.

    Args:
        usb_dir: ArgyllCMS ``usb`` directory path.

    Returns:
        str | None: Full path to ``ArgyllCMS_uninstall_USB.exe`` or ``None``.
    """
    if not usb_dir:
        return None
    uninstaller = os.path.join(usb_dir, "ArgyllCMS_uninstall_USB.exe")
    return uninstaller if os.path.isfile(uninstaller) else None


def inf_supports_usb_id(inf_path: str, vid: int, pid: int) -> bool:
    r"""Return whether an ``.inf`` file contains an active entry for ``(vid, pid)``.

    Args:
        inf_path: Path to the ``.inf`` file.
        vid: USB Vendor ID.
        pid: USB Product ID.

    Returns:
        bool: ``True`` if a non-comment line references ``USB\VID_XXXX&PID_YYYY``.
    """
    if not inf_path or not os.path.isfile(inf_path):
        return False
    target = f"USB\\VID_{vid:04X}&PID_{pid:04X}".upper()
    with open(inf_path, encoding="utf-8", errors="replace") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line or line.startswith(";"):
                continue
            code_part = line.split(";", 1)[0].upper()
            if target in code_part:
                return True
    return False


def build_driver_install_args(
    installer_path: str,
    installer_kind: str,
    usb_id: tuple[int, int] | None = None,
    create_name: str | None = None,
) -> list[str]:
    """Build command-line arguments for the selected Windows USB driver installer.

    Args:
        installer_path: Path to the driver installer executable.
        installer_kind: Installer kind (``"libwdi"`` or ``"legacy"``).
        usb_id: Optional ``(vid, pid)`` tuple used only by legacy zadic builds.
        create_name: Optional device name for legacy ``--create`` mode.

    Returns:
        list[str]: Command-line argument list.
    """
    basename = os.path.basename(installer_path).lower()
    if installer_kind == "libwdi" or basename == "argyllcms_install_usb.exe":
        return ["--noprompt", "--verbose"]
    if installer_kind == "legacy" and usb_id is not None:
        if create_name:
            return [
                "--noprompt",
                "--vid",
                hex(usb_id[0]),
                "--pid",
                hex(usb_id[1]),
                "--create",
                create_name,
            ]
        return [
            "--noprompt",
            "--usealldevices",
            "--vid",
            hex(usb_id[0]),
            "--pid",
            hex(usb_id[1]),
        ]
    return []


def parse_pnputil_argyll_oem_infs(output: str) -> list[str]:
    """Extract OEM ``.inf`` filenames for ArgyllCMS drivers from ``pnputil -e`` output.

    Args:
        output: Captured text output from ``pnputil -e`` / ``pnputil /enum-drivers``.

    Returns:
        list[str]: Deduplicated list of ``oem<n>.inf`` filenames in encounter order.
    """
    oem_infs: list[str] = []
    seen: set[str] = set()
    for block in re.split(r"\r?\n\s*\r?\n", output):
        lowered = block.lower()
        if "argyllcms" not in lowered and "argyll libusb" not in lowered:
            continue
        match = re.search(r"\boem\d+\.inf\b", block, re.IGNORECASE)
        if not match:
            continue
        inf_name = match.group(0).lower()
        if inf_name not in seen:
            seen.add(inf_name)
            oem_infs.append(inf_name)
    return oem_infs


def detect_connected_non_hid_instruments() -> list[ConnectedUSBInstrument]:
    """Query Windows PnP for connected non-HID measurement instruments.

    Returns:
        list[ConnectedUSBInstrument]: Detected connected non-HID instruments.
    """
    if sys.platform != "win32" or wmi is None or pythoncom is None:
        return []

    from threading import current_thread, main_thread

    usb_ids = get_non_hid_instrument_usb_ids()
    not_main_thread = current_thread() != main_thread()
    com_initialized = False
    if not_main_thread:
        try:
            pythoncom.CoInitialize()
            com_initialized = True
        except Exception:
            com_initialized = False

    detected: list[ConnectedUSBInstrument] = []
    try:
        conn = wmi.WMI()
        entities = conn.query(
            "SELECT DeviceID, Name, Service, PNPClass, Status "
            "FROM Win32_PnPEntity WHERE DeviceID LIKE 'USB\\\\VID_%'"
        )
        for entity in entities:
            device_id = str(getattr(entity, "DeviceID", "") or "")
            upper_id = device_id.upper()
            for (vid, pid), names in usb_ids.items():
                prefix = f"USB\\VID_{vid:04X}&PID_{pid:04X}"
                if upper_id.startswith(prefix):
                    service = str(getattr(entity, "Service", "") or "").strip()
                    pnp_class = str(getattr(entity, "PNPClass", "") or "").strip()
                    status = str(getattr(entity, "Status", "") or "").strip()
                    name = (
                        ", ".join(names)
                        if names
                        else str(getattr(entity, "Name", "") or prefix)
                    )
                    detected.append(
                        ConnectedUSBInstrument(
                            name=name,
                            vid=vid,
                            pid=pid,
                            device_id=device_id,
                            service=service,
                            pnp_class=pnp_class,
                            status=status,
                            needs_driver=service.lower() != "libusb0",
                        )
                    )
                    break
    except Exception:
        return []
    finally:
        if com_initialized:
            with contextlib.suppress(Exception):
                pythoncom.CoUninitialize()
    return detected


def find_instruments_needing_driver() -> list[ConnectedUSBInstrument]:
    """Return connected non-HID instruments that are not yet bound to ``libusb0``.

    Returns:
        list[ConnectedUSBInstrument]: Connected instruments needing driver setup.
    """
    return [
        instrument
        for instrument in detect_connected_non_hid_instruments()
        if instrument.needs_driver
    ]


_CONFLICTING_SERVICE_TOKENS = ("xrd", "xrite", "x-rite", "colormunki")
_ARGYLL_LOCKING_EXES = frozenset({"dispcal.exe", "dispread.exe", "spotread.exe"})


def find_conflicting_usb_services() -> list[str]:
    """Return names of running Windows services known to lock X-Rite USB meters.

    Returns:
        list[str]: Running conflicting service names (empty on non-Windows).
    """
    if sys.platform != "win32":
        return []
    try:
        import psutil
    except ImportError:
        return []
    conflicts: list[str] = []
    try:
        for svc in psutil.win_service_iter():
            try:
                name = str(svc.name() or "")
                display = str(svc.display_name() or "")
                status = str(svc.status() or "").lower()
            except OSError:
                continue
            if status != "running":
                continue
            combined = f"{name} {display}".lower()
            if any(tok in combined for tok in _CONFLICTING_SERVICE_TOKENS):
                conflicts.append(display or name)
    except Exception:
        return []
    return conflicts


def find_stale_argyll_processes() -> list[str]:
    """Return running ArgyllCMS measurement executables that may lock the meter.

    Returns:
        list[str]: Process names/PIDs such as ``"dispcal.exe (PID 1234)"``.
    """
    try:
        import psutil
    except ImportError:
        return []
    found: list[str] = []
    try:
        for proc in psutil.process_iter(["pid", "name"]):
            name = str(proc.info.get("name") or "")
            if name.lower() in _ARGYLL_LOCKING_EXES:
                pid = proc.info.get("pid")
                found.append(f"{name} (PID {pid})")
    except Exception:
        return []
    return found


def is_windows_hvci_enabled() -> bool | None:
    """Return whether Windows Memory Integrity (HVCI) is enabled.

    Returns:
        bool | None: ``True`` if enabled, ``False`` if disabled, or ``None``
        if undetermined or non-Windows.
    """
    if sys.platform != "win32":
        return None
    try:
        import winreg

        key_path = (
            r"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios"
            r"\HypervisorEnforcedCodeIntegrity"
        )
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
            val, _ = winreg.QueryValueEx(key, "Enabled")
            return bool(val)
    except OSError:
        return None
