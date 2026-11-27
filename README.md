![license](https://img.shields.io/badge/License-GPL%20v3-blue.svg)
![pyversion](https://img.shields.io/pypi/pyversions/DisplayCAL.svg)
![pypiversion](https://img.shields.io/pypi/v/DisplayCAL.svg)
![wheel](https://img.shields.io/pypi/wheel/DisplayCAL.svg)

# DisplayCAL Python 3 (ColorMunki Smile & Windows Fork)

> **Fork Notice:** This is a fork of [`eoyilmaz/displaycal-py3`](https://github.com/eoyilmaz/displaycal-py3) (originally created by Florian Höch) adding **native Windows support for the X-Rite ColorMunki Smile (`USB\VID_0765&PID_6003`)**, **Windows 11 HDR/ACM & USB conflict pre-flight checks**, **USB hotplug detection**, and **one-step Windows setup with native `.exe` launchers**.
>
> All ArgyllCMS calibration and profiling math is kept completely untouched. See [docs/FORK_CHANGES.md](docs/FORK_CHANGES.md) for the full technical diff vs upstream.

## What's New in This Fork

- **Working ArgyllCMS 3.x & ColorMunki Smile Windows driver installation**: Fixes `Tools -> Instrument -> Install ArgyllCMS instrument drivers...` to use local ArgyllCMS 3.x `usb/ArgyllCMS_install_USB.exe` with valid flags (`--noprompt --verbose`), real Windows elevated exit-code checks (`GetExitCodeProcess`), `pnputil` fallback, and automatic instrument re-detection.
- **Native ColorMunki Smile detection & CCMX guidance**: Detects a connected ColorMunki Smile lacking `libusb0` at startup and offers to search the official DisplayCAL Colorimeter Corrections Database for an EDID-matched CCMX.
- **Windows 11 HDR / ACM & USB conflict pre-flight checks**: Warns before calibration/profiling if Windows HDR, Windows 11 Automatic Color Management (ACM), conflicting X-Rite services (`XRD`), or stale Argyll processes are active.
- **Automatic USB hotplug detection**: Plugging or unplugging a meter in the Qt UI refreshes instruments automatically.
- **Easy Windows setup & native `.exe` tools**: One-step virtual environment + ArgyllCMS 3.5.0 setup (`windows\setup.bat`) and zero-dependency C# `.exe` builder (`windows\build-exes.ps1`) producing `DisplayCAL-Setup.exe`, `DisplayCAL.exe` (defaults to `--qt`), and `ColorMunki-Smile-Driver.exe` (with end-to-end Argyll probe and HVCI/Memory Integrity check).
- **ArgyllCMS 3.5.0 ColorMunki Smile source patch**: Included in [patches/argyllcms-3.5.0-colormunki-smile.patch](patches/argyllcms-3.5.0-colormunki-smile.patch).

## Quick Start (Windows 10 / 11)

1. Install **Python 3.11 – 3.14** (64-bit) from [python.org](https://www.python.org/downloads/windows/) with *"Add Python to PATH"* enabled. *(Visual Studio C++ Build Tools are not required on 64-bit Windows.)*
2. **Option A — Easy `.exe` Installer (Recommended):**
   - Download **`DisplayCAL-Setup.exe`** from the [Releases page](https://github.com/Denalgus2/displaycal-py3/releases) and double-click it. It automatically downloads this fork + ArgyllCMS 3.5.0 into `%LOCALAPPDATA%\DisplayCAL-ColorMunki`, creates `.venv`, builds `DisplayCAL.exe` & `ColorMunki-Smile-Driver.exe`, and creates Desktop & Start Menu shortcuts.
3. **Option B — From Git:**

   ```powershell
   git clone https://github.com/Denalgus2/displaycal-py3.git
   cd displaycal-py3
   .\windows\setup.ps1 -BuildExes
   ```

   *(Or double-click `windows\setup.bat`.)*
4. Plug in your **ColorMunki Smile** and run `ColorMunki-Smile-Driver.exe` (or `windows\install-colormunki-smile-driver.bat`) to install the `libusb0` driver and click **Test Meter (Argyll)** to confirm detection.
   - *Windows 11 note:* If **Memory Integrity (HVCI)** is enabled and blocks `libusb0.sys`, temporarily toggle it off under *Windows Security → Device security → Core isolation*.
5. Launch DisplayCAL via **`DisplayCAL.exe`** (or `windows\launch-displaycal.bat`).

---

DisplayCAL Python 3 Project (Upstream README)
=============================================

This project intended to modernize the DisplayCAL code including Python 3 support.

Florian Höch, the original developer, did an incredible job of creating and maintaining
DisplayCAL for all these years. But, it seems that, during the pandemic, very
understandably, he lost his passion to the project. Now, it is time for us, the
DisplayCAL community, to contribute back to this great tool.

This project is based on the ``HEAD`` of the Sourceforge version, which had 5 extra
commits that Florian has created over the ``3.8.9.3`` release on 14 Jan 2020.

Thanks to all the efforts put by the community DisplayCAL is now working with Python
3.11+:

![image](screenshots/DisplayCAL-screenshot-GNOME-3.9.5-running_on_python3.10.png)

New Qt User Interface
=====================

DisplayCAL 3.10 comes with a new user interface built with Qt, next to the classic
wxPython one. The plan is:

- **3.10.x**: wxPython stays the default, the Qt UI is opt-in.
- **3.11.x**: the Qt UI becomes the default, wxPython is still available.
- **4.0.0**: Qt only.

To try it, accept the offer DisplayCAL shows on startup, or enable
**Options > Advanced > Use Qt user interface (experimental)** and restart DisplayCAL.
You can switch back the same way from the Qt UI. The `--qt` / `--wx` command line
flags and the `DISPLAYCAL_UI=qt` / `DISPLAYCAL_UI=wx` environment variable override
the setting for a single launch.

Installation Instructions
=========================

Follow the instructions depending on your OS:

- [Windows](docs/install_instructions_windows.md)
- [MacOS](docs/install_instructions_macos.md)
- [Linux](docs/install_instructions_linux.md)

Have fun!
