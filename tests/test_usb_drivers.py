"""Tests for Windows USB driver detection and ArgyllCMS driver installation."""

# ruff: noqa: S101

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from DisplayCAL import argyll, config
from DisplayCAL.instrument_setup import resolve_instrument_setup_needs
from DisplayCAL.usb_drivers import (
    COLORMUNKI_SMILE_NAME,
    COLORMUNKI_SMILE_PID,
    COLORMUNKI_SMILE_VID,
    ConnectedUSBInstrument,
    build_driver_install_args,
    find_argyll_usb_dir,
    find_argyll_usb_installer,
    get_non_hid_instrument_usb_ids,
    inf_supports_usb_id,
    parse_pnputil_argyll_oem_infs,
)
from DisplayCAL.worker import Error, Worker


def test_non_hid_usb_ids_include_colormunki_smile_without_duplicates() -> None:
    """ColorMunki Smile is listed once for (0x0765, 0x6003) without HID meters."""
    usb_ids = get_non_hid_instrument_usb_ids()
    assert usb_ids[(COLORMUNKI_SMILE_VID, COLORMUNKI_SMILE_PID)] == [
        COLORMUNKI_SMILE_NAME
    ]
    # i1 DisplayPro / ColorMunki Display uses HID and must not be included
    assert (0x0765, 0x5020) not in usb_ids


def test_inf_supports_usb_id_on_bundled_argyll_inf_and_comments(
    tmp_path: Path,
) -> None:
    """Active INF lines match ColorMunki Smile while commented lines are ignored."""
    sample_inf = tmp_path / "sample.inf"
    sample_inf.write_text(
        '; "Eye-One Display 3 (Argyll)" = LIBUSB0_DEV, USB\\VID_0765&PID_5020\n'
        '"ColorMunki Smile (Argyll)" = LIBUSB0_DEV, USB\\VID_0765&PID_6003\n',
        encoding="utf-8",
    )
    assert inf_supports_usb_id(str(sample_inf), 0x0765, 0x6003) is True
    assert inf_supports_usb_id(str(sample_inf), 0x0765, 0x5020) is False

    repo_inf = (
        Path(__file__).resolve().parents[2]
        / "argyllcms"
        / "Argyll_V3.5.0"
        / "usb"
        / "ArgyllCMS.inf"
    )
    if repo_inf.is_file():
        assert inf_supports_usb_id(str(repo_inf), 0x0765, 0x6003) is True
        assert inf_supports_usb_id(str(repo_inf), 0x0765, 0x5020) is False


def test_find_argyll_usb_dir_prefers_configured_and_highest_dl_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """find_argyll_usb_dir resolves configured argyll.dir and newest DATA_HOME/dl."""
    cfg_bin = tmp_path / "configured" / "Argyll_V3.5.0" / "bin"
    cfg_usb = tmp_path / "configured" / "Argyll_V3.5.0" / "usb"
    cfg_bin.mkdir(parents=True)
    cfg_usb.mkdir(parents=True)
    (cfg_usb / "ArgyllCMS_install_USB.exe").write_bytes(b"exe")
    (cfg_usb / "ArgyllCMS.inf").write_text("[Version]\n", encoding="utf-8")

    monkeypatch.setattr(config, "DATA_HOME", str(tmp_path / "data_home"))
    monkeypatch.setattr("DisplayCAL.usb_drivers.getcfg", lambda _k: str(cfg_bin))
    monkeypatch.setattr("DisplayCAL.usb_drivers.get_argyll_util", lambda _n: None)
    monkeypatch.setattr("DisplayCAL.usb_drivers.get_local_argyll_bin", lambda: None)

    assert find_argyll_usb_dir() == str(cfg_usb)
    installer, kind = find_argyll_usb_installer(str(cfg_usb))
    assert installer == str(cfg_usb / "ArgyllCMS_install_USB.exe")
    assert kind == "libwdi"

    # Now clear argyll.dir and verify DATA_HOME/dl picks highest version
    dl_dir = tmp_path / "data_home" / "dl"
    for ver in ("2.3.1", "3.5.0"):
        usb_dir = dl_dir / f"Argyll_V{ver}" / "usb"
        usb_dir.mkdir(parents=True)
        (usb_dir / "ArgyllCMS.inf").write_text("[Version]\n", encoding="utf-8")

    monkeypatch.setattr("DisplayCAL.usb_drivers.getcfg", lambda _k: "")
    found = find_argyll_usb_dir()
    assert found == str(dl_dir / "Argyll_V3.5.0" / "usb")


def test_build_driver_install_args_for_libwdi_and_legacy() -> None:
    """Modern ArgyllCMS_install_USB.exe only receives --noprompt --verbose."""
    assert build_driver_install_args(
        r"C:\Argyll_V3.5.0\usb\ArgyllCMS_install_USB.exe",
        "libwdi",
        usb_id=(0x0765, 0x6003),
    ) == ["--noprompt", "--verbose"]

    assert build_driver_install_args(
        r"C:\dl\Argyll_V2.3.1_USB_driver_installer.exe",
        "legacy",
        usb_id=(0x0765, 0x6003),
    ) == ["--noprompt", "--usealldevices", "--vid", "0x765", "--pid", "0x6003"]

    assert build_driver_install_args(
        r"C:\dl\Argyll_V2.3.1_USB_driver_installer.exe",
        "legacy",
        usb_id=(0x0765, 0x6003),
        create_name="ColorMunki Smile (Argyll)",
    ) == [
        "--noprompt",
        "--vid",
        "0x765",
        "--pid",
        "0x6003",
        "--create",
        "ColorMunki Smile (Argyll)",
    ]


def test_parse_pnputil_argyll_oem_infs() -> None:
    """Parse ArgyllCMS OEM INFs across English and localized pnputil outputs."""
    sample = (
        "Microsoft PnP Utility\n\n"
        "Published Name:     oem12.inf\n"
        "Original Name:      argyllcms.inf\n"
        "Provider Name:      ArgyllCMS\n"
        "Class Name:         Argyll LibUSB-win32 devices\n\n"
        "Published Name:     oem4.inf\n"
        "Original Name:      other.inf\n"
        "Provider Name:      Contoso\n\n"
        "Veröffentlichter Name: oem27.inf\n"
        "Anbietername:          ArgyllCMS\n"
    )
    assert parse_pnputil_argyll_oem_infs(sample) == ["oem12.inf", "oem27.inf"]


def test_get_local_argyll_bin_uses_argyll_dir_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """get_local_argyll_bin respects ARGYLL_DIR and validates via check_argyll_bin."""
    bin_dir = tmp_path / "Argyll_V3.5.0" / "bin"
    bin_dir.mkdir(parents=True)
    monkeypatch.setenv("ARGYLL_DIR", str(bin_dir.parent))
    monkeypatch.setattr(
        argyll,
        "check_argyll_bin",
        lambda paths=None: bool(paths and os.path.normpath(paths[0]) == str(bin_dir)),
    )
    assert argyll.get_local_argyll_bin() == str(bin_dir)


def test_worker_install_drivers_uses_local_argyll_usb_without_displaycal_net(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Worker installs ArgyllCMS 3.5.0 driver locally using valid libwdi flags."""
    usb_dir = tmp_path / "Argyll_V3.5.0" / "usb"
    usb_dir.mkdir(parents=True)
    exe_path = usb_dir / "ArgyllCMS_install_USB.exe"
    inf_path = usb_dir / "ArgyllCMS.inf"
    exe_path.write_bytes(b"exe")
    inf_path.write_text(
        '"ColorMunki Smile (Argyll)" = LIBUSB0_DEV, USB\\VID_0765&PID_6003\n',
        encoding="utf-8",
    )

    worker = Worker()
    worker.argyll_version_string = "3.5.0"
    worker.argyll_bin_dir = str(tmp_path / "Argyll_V3.5.0" / "bin")

    monkeypatch.setattr(
        "DisplayCAL.worker.sys.getwindowsversion", lambda: (10, 0), raising=False
    )
    monkeypatch.setattr(
        "DisplayCAL.usb_drivers.find_argyll_usb_dir", lambda *_a: str(usb_dir)
    )
    monkeypatch.setattr(
        "DisplayCAL.usb_drivers.detect_connected_non_hid_instruments",
        lambda: [
            ConnectedUSBInstrument(
                name=COLORMUNKI_SMILE_NAME,
                vid=COLORMUNKI_SMILE_VID,
                pid=COLORMUNKI_SMILE_PID,
                device_id=r"USB\VID_0765&PID_6003\1234",
                service="",
                pnp_class="USBDevice",
                status="Error",
                needs_driver=True,
            )
        ],
    )
    monkeypatch.setattr(
        worker,
        "download",
        lambda *_a, **_k: pytest.fail("Should not download from displaycal.net"),
    )

    calls: list[tuple[str, list[str], dict[str, object]]] = []

    def fake_exec_cmd(
        cmd: str, args: list[str] | None = None, **kwargs: object
    ) -> bool:
        calls.append((cmd, args or [], kwargs))
        worker.output = ["Installation succeeded."]
        return True

    monkeypatch.setattr(worker, "exec_cmd", fake_exec_cmd)

    res = worker.install_argyll_instrument_drivers(uninstall=False, launch_devman=False)
    assert res is True
    assert len(calls) == 1
    cmd, args, kwargs = calls[0]
    assert cmd == str(exe_path)
    assert args == ["--noprompt", "--verbose"]
    assert kwargs["asroot"] is True
    assert kwargs["working_dir"] == str(usb_dir)


def test_worker_install_drivers_falls_back_to_pnputil_on_libwdi_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When ArgyllCMS_install_USB.exe fails, Worker falls back to pnputil."""
    usb_dir = tmp_path / "Argyll_V3.5.0" / "usb"
    usb_dir.mkdir(parents=True)
    exe_path = usb_dir / "ArgyllCMS_install_USB.exe"
    inf_path = usb_dir / "ArgyllCMS.inf"
    exe_path.write_bytes(b"exe")
    inf_path.write_text(
        '"ColorMunki Smile (Argyll)" = LIBUSB0_DEV, USB\\VID_0765&PID_6003\n',
        encoding="utf-8",
    )

    worker = Worker()
    worker.argyll_version_string = "3.5.0"
    monkeypatch.setattr(
        "DisplayCAL.worker.sys.getwindowsversion", lambda: (10, 0), raising=False
    )
    monkeypatch.setattr(
        "DisplayCAL.usb_drivers.find_argyll_usb_dir", lambda *_a: str(usb_dir)
    )
    monkeypatch.setattr(
        "DisplayCAL.usb_drivers.detect_connected_non_hid_instruments", list
    )
    monkeypatch.setattr(
        "DisplayCAL.worker.which", lambda name: rf"C:\Windows\System32\{name}"
    )

    calls: list[tuple[str, list[str]]] = []

    def fake_exec_cmd(
        cmd: str, args: list[str] | None = None, **_kwargs: object
    ) -> bool:
        calls.append((cmd, args or []))
        if cmd == str(exe_path):
            worker.output = ["Failed to install driver"]
            return False
        worker.output = ["Driver package added successfully."]
        return True

    monkeypatch.setattr(worker, "exec_cmd", fake_exec_cmd)

    res = worker.install_argyll_instrument_drivers(uninstall=False, launch_devman=False)
    assert res is True
    assert calls[0][0] == str(exe_path)
    assert calls[1] == (
        r"C:\Windows\System32\PnPutil.exe",
        ["/add-driver", str(inf_path), "/install"],
    )

    # If pnputil also fails, return Error
    monkeypatch.setattr(worker, "exec_cmd", lambda *_a, **_k: False)
    err = worker.install_argyll_instrument_drivers(uninstall=False, launch_devman=False)
    assert isinstance(err, Error)


def test_worker_uninstall_drivers_uses_uninstaller_and_pnputil(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Uninstall runs ArgyllCMS_uninstall_USB.exe and removes matching OEM INFs."""
    usb_dir = tmp_path / "Argyll_V3.5.0" / "usb"
    usb_dir.mkdir(parents=True)
    uninstaller = usb_dir / "ArgyllCMS_uninstall_USB.exe"
    uninstaller.write_bytes(b"exe")

    worker = Worker()
    worker.argyll_version_string = "3.5.0"
    monkeypatch.setattr(
        "DisplayCAL.worker.sys.getwindowsversion", lambda: (10, 0), raising=False
    )
    monkeypatch.setattr(
        "DisplayCAL.usb_drivers.find_argyll_usb_dir", lambda *_a: str(usb_dir)
    )
    monkeypatch.setattr(
        "DisplayCAL.worker.which", lambda name: rf"C:\Windows\System32\{name}"
    )

    calls: list[tuple[str, list[str]]] = []

    def fake_exec_cmd(
        cmd: str, args: list[str] | None = None, **_kwargs: object
    ) -> bool:
        calls.append((cmd, args or []))
        if args == ["-e"]:
            worker.output = [
                "Published Name: oem19.inf",
                "Provider Name: ArgyllCMS",
            ]
        return True

    monkeypatch.setattr(worker, "exec_cmd", fake_exec_cmd)
    res = worker.install_argyll_instrument_drivers(uninstall=True, launch_devman=False)
    assert res is True
    assert (str(uninstaller), ["-v", "2"]) in calls
    assert (r"C:\Windows\System32\PnPutil.exe", ["-f", "-d", "oem19.inf"]) in calls


def test_worker_exec_cmd_asroot_checks_process_exit_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Windows elevated execution inspects GetExitCodeProcess."""
    if os.name != "nt":
        pytest.skip("Windows-specific ShellExecuteEx exit code check")

    worker = Worker()
    monkeypatch.setattr(
        "DisplayCAL.worker.sys.getwindowsversion", lambda: (10, 0), raising=False
    )
    fake_handle = MagicMock()
    monkeypatch.setattr(
        "DisplayCAL.worker.run_as_admin",
        lambda *_a, **_k: {"hProcess": fake_handle},
    )
    monkeypatch.setattr(
        "DisplayCAL.worker.win32event.WaitForSingleObject", lambda *_a: 0
    )

    monkeypatch.setattr(
        "DisplayCAL.worker.win32process.GetExitCodeProcess", lambda _h: 1
    )
    assert (
        worker.exec_cmd(
            "installer.exe", ["--noprompt"], asroot=True, skip_scripts=True
        )
        is False
    )
    assert worker.retcode == 1

    monkeypatch.setattr(
        "DisplayCAL.worker.win32process.GetExitCodeProcess", lambda _h: 0
    )
    assert (
        worker.exec_cmd(
            "installer.exe", ["--noprompt"], asroot=True, skip_scripts=True
        )
        is True
    )
    assert worker.retcode == 0


def test_resolve_instrument_setup_needs_detects_missing_smile_driver(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Startup setup check flags ColorMunki Smile when no instruments are found."""
    config.initcfg()
    fake_worker = SimpleNamespace(
        instruments=[],
        spyder2_firmware_exists=lambda: True,
        spyder4_cal_exists=lambda: True,
    )
    monkeypatch.setattr("DisplayCAL.instrument_setup.sys.platform", "win32")
    monkeypatch.setattr(
        "DisplayCAL.instrument_setup.find_instruments_needing_driver",
        lambda: [
            ConnectedUSBInstrument(
                name=COLORMUNKI_SMILE_NAME,
                vid=COLORMUNKI_SMILE_VID,
                pid=COLORMUNKI_SMILE_PID,
                device_id=r"USB\VID_0765&PID_6003\1234",
                service="",
                pnp_class="USBDevice",
                status="Error",
                needs_driver=True,
            )
        ],
    )
    needs = resolve_instrument_setup_needs(fake_worker, [])
    assert needs.instruments_needing_driver == (COLORMUNKI_SMILE_NAME,)


def test_resolve_instrument_setup_needs_suggests_smile_ccmx_when_missing() -> None:
    """ColorMunki Smile without a local CCMX triggers the online DB suggestion."""
    config.initcfg()
    config.setcfg("colorimeter_correction_matrix_file", "AUTO:")
    fake_worker = SimpleNamespace(
        instruments=[COLORMUNKI_SMILE_NAME],
        spyder2_firmware_exists=lambda: True,
        spyder4_cal_exists=lambda: True,
    )
    needs_missing = resolve_instrument_setup_needs(fake_worker, [])
    assert needs_missing.needs_smile_ccmx_web_check is True

    needs_present = resolve_instrument_setup_needs(
        fake_worker, [COLORMUNKI_SMILE_NAME]
    )
    assert needs_present.needs_smile_ccmx_web_check is False


def test_windows_advanced_color_preflight_warning(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pre-flight check warns on Windows HDR/ACM (WCG) and stays quiet on SDR."""
    from DisplayCAL import preflight_checks, util_win

    config.initcfg()
    config.setcfg("display.number", 1)
    monkeypatch.setattr("DisplayCAL.preflight_checks.sys.platform", "win32")
    monkeypatch.setattr(config, "is_uncalibratable_display", lambda: False)
    monkeypatch.setattr(
        util_win,
        "get_real_display_devices_info",
        lambda: [{"Device": r"\\.\DISPLAY1"}],
    )

    monkeypatch.setattr(util_win, "get_advanced_color_mode", lambda _d: "SDR")
    assert util_win.is_advanced_color_enabled(r"\\.\DISPLAY1") is False
    assert preflight_checks.get_windows_advanced_color_warning() is None

    monkeypatch.setattr(util_win, "get_advanced_color_mode", lambda _d: "WCG")
    assert util_win.is_advanced_color_enabled(r"\\.\DISPLAY1") is True
    assert preflight_checks.get_windows_advanced_color_warning() == (
        "WCG",
        r"\\.\DISPLAY1",
    )
    assert "Automatic Color Management" in (
        preflight_checks.format_windows_advanced_color_warning("WCG", r"\\.\DISPLAY1")
    )

    monkeypatch.setattr(util_win, "get_advanced_color_mode", lambda _d: "HDR")
    assert util_win.is_advanced_color_enabled(r"\\.\DISPLAY1") is True
    assert preflight_checks.get_windows_advanced_color_warning() == (
        "HDR",
        r"\\.\DISPLAY1",
    )
    assert "Windows HDR" in (
        preflight_checks.format_windows_advanced_color_warning("HDR", r"\\.\DISPLAY1")
    )

    monkeypatch.setattr(config, "is_uncalibratable_display", lambda: True)
    assert preflight_checks.get_windows_advanced_color_warning() is None


def test_usb_conflict_preflight_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    """USB conflict warning reports X-Rite services and stale Argyll processes."""
    from DisplayCAL import preflight_checks

    monkeypatch.setattr("DisplayCAL.preflight_checks.sys.platform", "win32")
    monkeypatch.setattr(
        "DisplayCAL.usb_drivers.find_conflicting_usb_services", list
    )
    monkeypatch.setattr(
        "DisplayCAL.usb_drivers.find_stale_argyll_processes", list
    )
    assert preflight_checks.get_usb_conflict_warning() is None

    monkeypatch.setattr(
        "DisplayCAL.usb_drivers.find_conflicting_usb_services",
        lambda: ["X-Rite Device Services Manager"],
    )
    monkeypatch.setattr(
        "DisplayCAL.usb_drivers.find_stale_argyll_processes",
        lambda: ["dispcal.exe (PID 4242)"],
    )
    msg = preflight_checks.get_usb_conflict_warning()
    assert msg is not None
    assert "X-Rite Device Services Manager" in msg
    assert "dispcal.exe (PID 4242)" in msg


def test_versioned_argyll_bins_handles_mixed_numeric_and_text_names(
    tmp_path: Path,
) -> None:
    """Sorting Argyll_V* folders does not crash when non-numeric suffixes exist."""
    for name in ("Argyll_backup", "Argyll_V2.3.1", "Argyll_V3.5.0", "Argyll_src"):
        (tmp_path / name / "bin").mkdir(parents=True)

    bins = argyll._versioned_argyll_bins(tmp_path)
    assert bins[0].endswith(os.path.join("Argyll_V3.5.0", "bin"))
    assert bins[1].endswith(os.path.join("Argyll_V2.3.1", "bin"))
