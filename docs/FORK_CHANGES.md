# Fork Changes (`Denalgus2/displaycal-py3`)

This repository is a maintained fork of [`eoyilmaz/displaycal-py3`](https://github.com/eoyilmaz/displaycal-py3) (originally created by Florian Höch) focused on **native X-Rite ColorMunki Smile (`USB\VID_0765&PID_6003`) support on Windows**, **Windows 11 calibration safety**, and **streamlined Windows setup**.

> **Calibration math guarantee:** No ICC profiling math, VCGT LUT math, or ArgyllCMS measurement flags were altered. All changes are limited to USB driver handling, pre-flight safety checks, device discovery, and Windows packaging/setup.

---

## Summary of Changes vs Upstream (`eoyilmaz/displaycal-py3`)

### 1. Fixed Windows ArgyllCMS 3.x & ColorMunki Smile USB Driver Installation
- **Root causes fixed in `DisplayCAL/worker.py` and `DisplayCAL/util_win.py`:**
  - `Worker.install_argyll_instrument_drivers()` previously only searched `<DATA_HOME>/dl/Argyll_V<version>/usb/` and fell back to downloading a defunct `displaycal.net` URL (`Argyll_V*_USB_driver_installer.exe.zip`).
  - Even when `ArgyllCMS_install_USB.exe` was found, DisplayCAL invoked it with legacy `zadic` flags (`--vid`, `--pid`, `--usealldevices`, `--create`) that ArgyllCMS 3.x's `ArgyllCMS_install_USB.exe` rejects.
  - `Worker.exec_cmd(..., asroot=True)` on Windows returned `WaitForSingleObject(...) == 0` instead of calling `win32process.GetExitCodeProcess(...)`, silently hiding elevated installer failures, and dropped `working_dir` (`lpDirectory`).
- **New `DisplayCAL/usb_drivers.py` module:**
  - Resolves ArgyllCMS `usb/` from configured `argyll.dir`, active `dispcal`, local/bundled `argyllcms/`, or `DATA_HOME/dl` (with type-safe version sorting and `OSError` guards).
  - Invokes `ArgyllCMS_install_USB.exe` with `--noprompt --verbose`, falls back to `pnputil /add-driver <inf> /install` (handling exit code `3010` reboot-required), and uses `ArgyllCMS_uninstall_USB.exe -v 2` plus localized `pnputil -e` parsing for uninstallation.
  - Detects connected non-HID USB instruments (including ColorMunki Smile `VID_0765&PID_6003`) via Windows PnP (`Win32_PnPEntity`) and identifies whether `libusb0` is bound.

### 2. Calibration Pre-Flight Guards & Smooth Device Handling
- **Windows 11 HDR / Automatic Color Management (ACM) pre-flight warning** (`DisplayCAL/util_win.py`, `DisplayCAL/preflight_checks.py`, `DisplayCAL/ui/main_window.py`, `DisplayCAL/display_cal.py`):
  - Exposes `util_win.get_advanced_color_mode()` (`"SDR"`, `"WCG"`, `"HDR"`).
  - Warns before live **Calibrate**, **Calibrate & Profile**, or **Profile Only** runs if HDR or Windows 11 ACM is enabled on the target display (never triggered on offline `.ti3` profile creation).
- **USB conflict pre-flight check** (`DisplayCAL/usb_drivers.py`, `DisplayCAL/preflight_checks.py`):
  - Detects running X-Rite background services (e.g. `XRD` / X-Rite Device Services) and stale `dispcal.exe`/`dispread.exe`/`spotread.exe` processes that cause `Instrument Access Failed`.
- **ColorMunki Smile CCMX auto-suggestion** (`DisplayCAL/instrument_setup.py`, `DisplayCAL/ui/main_window.py`, `DisplayCAL/display_cal.py`):
  - Prompts to query the official DisplayCAL Colorimeter Corrections Database when a ColorMunki Smile has no display-specific CCMX installed.
  - Fixed a Python 3 iterator exhaustion bug in `display_cal.py` (`check_instrument_setup`).
- **Windows USB hotplug detection** (`DisplayCAL/ui/main_window.py`):
  - Debounced `WM_DEVICECHANGE` listener automatically refreshes connected instruments when plugging/unplugging a meter while idle.
- **Automatic local ArgyllCMS discovery** (`DisplayCAL/argyll.py`):
  - `get_local_argyll_bin()` checks `ARGYLL_DIR`, local `argyllcms/Argyll_V*/bin`, `DATA_HOME/dl`, and standard Windows folders when `argyll.dir` is unset.

### 3. Simplified Windows Setup & Native `.exe` Tools
- Added `windows/setup.ps1` / `windows/setup.bat`, `windows/launch-displaycal.ps1` / `.bat`, `windows/install-colormunki-smile-driver.ps1` / `.bat`, and `windows/build-exes.ps1` + C# sources in `windows/native_exes/` (`DisplayCAL-Setup.exe`, `DisplayCAL.exe`, `ColorMunki-Smile-Driver.exe` with end-to-end Argyll `dispcal -?` probe and Windows 11 HVCI detection).

### 4. ArgyllCMS 3.5.0 Source Patch (Reference)
- Included [patches/argyllcms-3.5.0-colormunki-smile.patch](../patches/argyllcms-3.5.0-colormunki-smile.patch) fixing two ColorMunki Smile C bugs in ArgyllCMS 3.5.0 `spectro/i1disp.c`:
  - `else if (p->btype == instSmile)` -> `else if (p->dtype == instSmile)`
  - `(vv = 0xff || vv == 'M')` -> `(vv == 0xff || vv == 'M')`

---

## Keeping This Fork Synced with Upstream

```bash
git remote add upstream https://github.com/eoyilmaz/displaycal-py3.git
git fetch upstream
git checkout develop
git merge upstream/develop
```
