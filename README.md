# Volumey-Okabe

An **unofficial** portable build of [Volumey](https://github.com/G-Stas/Volumey) (per-app volume control for
Windows), made from one pinned upstream commit: `c8cbcc15539c224ffc351c01ca0b643b04840a19` (v2.3.1.0).

This repo holds no Volumey source, only the build recipe. Volumey is GPL-3.0. The full source of every build here is
upstream at that commit plus `okabe/okabe.patch` and `okabe/look.py`. Not affiliated with or endorsed by Volumey or its author.

## What is different from the official zip

- **No update check.** AutoUpdater.NET is removed. The "Check for updates" button only says that the check is off.
- **No remote logging.** The code that sends warnings, errors and crash reports to Loggly is removed.
- **No support-link download.** The About page no longer fetches `links.json` from GitHub.
- **Portable.** Settings are in `data\settings.json` beside the exe, not in `%LOCALAPPDATA%\Volumey`. The
  variable `VOLUMEY_SETTINGS_DIR` still overrides this. Settings of an official install are not imported.
- **Own name and icon colour**, so it can't be mistaken for the official program: the exe is `Volumey-Okabe.exe`, and
  the app icon and tray icons are teal (#33D5CA; a darker teal on a light taskbar). The theme is as upstream made it.
  If you choose the device icon or Windows' own icons for the tray, those come from Windows and stay as they are.

## Use

Unzip to a folder you can write to and run `Volumey-Okabe.exe` (Windows 10 2004 or newer, 64-bit; .NET is included).
To update, unzip the new version over the old one and keep the `data` folder. (An old `Volumey.exe`
left in that folder can be deleted; the settings are in `data`.) The build is not code-signed, so
SmartScreen warns. Turning on "start with Windows" writes the usual entry in your user's registry Run key.

The packages are restored against `okabe/packages.lock.json` (exact versions and content hashes).
