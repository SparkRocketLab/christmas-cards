"""Build a desktop package for the current operating system."""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGING = Path(__file__).resolve().parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"
APP_NAME = "Christmas Cards"
VERSION = "0.2.0"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build Christmas Cards for this computer.")
    parser.add_argument("--skip-icons", action="store_true")
    args = parser.parse_args(argv)
    if not args.skip_icons:
        run([sys.executable, str(PACKAGING / "make_icons.py")])
    freeze()
    system = platform.system()
    if system == "Darwin":
        package_macos()
    elif system == "Windows":
        package_windows()
    elif system == "Linux":
        package_linux()
    else:
        raise SystemExit(f"Unsupported platform: {system}")
    return 0


def freeze() -> None:
    run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            str(PACKAGING / "christmas_cards.spec"),
        ],
        cwd=ROOT,
    )


def package_macos() -> None:
    app = DIST / f"{APP_NAME}.app"
    if not app.is_dir():
        raise SystemExit(f"Missing {app}")
    run(["codesign", "--force", "--deep", "--sign", "-", str(app)])
    machine = platform.machine().replace("amd64", "x86_64")
    dmg = DIST / f"ChristmasCards-{VERSION}-macOS-{machine}.dmg"
    if dmg.exists():
        dmg.unlink()
    staging = BUILD / "dmg"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    shutil.copytree(app, staging / app.name, symlinks=True)
    (staging / "Applications").symlink_to("/Applications")
    run(
        [
            "hdiutil",
            "create",
            "-volname",
            APP_NAME,
            "-srcfolder",
            str(staging),
            "-ov",
            "-format",
            "UDZO",
            str(dmg),
        ]
    )
    print(f"Wrote {dmg}")


def package_windows() -> None:
    folder = DIST / APP_NAME
    if not folder.is_dir():
        raise SystemExit(f"Missing {folder}")
    compiler = find_inno_compiler()
    if compiler is None:
        archive = DIST / f"ChristmasCards-{VERSION}-windows.zip"
        if archive.exists():
            archive.unlink()
        shutil.make_archive(str(archive.with_suffix("")), "zip", DIST, APP_NAME)
        print(f"Inno Setup was not found. Wrote {archive}")
        return
    run([str(compiler), str(PACKAGING / "windows" / "christmas-cards.iss")])
    setup = DIST / f"ChristmasCards-{VERSION}-windows-setup.exe"
    print(f"Wrote {setup}")


def package_linux() -> None:
    folder = DIST / APP_NAME
    if not folder.is_dir():
        raise SystemExit(f"Missing {folder}")
    appdir = BUILD / "ChristmasCards.AppDir"
    if appdir.exists():
        shutil.rmtree(appdir)
    (appdir / "usr" / "bin").mkdir(parents=True)
    shutil.copytree(folder, appdir / "usr" / "lib" / "christmas-cards")
    wrapper = appdir / "usr" / "bin" / "christmas-cards"
    wrapper.write_text(
        "#!/bin/sh\n"
        'HERE="$(dirname "$(readlink -f "$0")")"\n'
        'if ! python3 -c "import gi; gi.require_version(\'Gtk\', \'3.0\'); gi.require_version(\'WebKit2\', \'4.1\')" >/dev/null 2>&1 \\\n'
        '  && ! python3 -c "import gi; gi.require_version(\'Gtk\', \'3.0\'); gi.require_version(\'WebKit2\', \'4.0\')" >/dev/null 2>&1; then\n'
        '  echo "Christmas Cards needs GTK 3 and WebKit2GTK. On Debian or Ubuntu: sudo apt install gir1.2-webkit2-4.1" >&2\n'
        "  exit 1\n"
        "fi\n"
        'exec "$HERE/../lib/christmas-cards/Christmas Cards" "$@"\n',
        encoding="utf-8",
    )
    wrapper.chmod(0o755)
    desktop = appdir / "christmas-cards.desktop"
    desktop.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Christmas Cards\n"
        "Comment=Address book and printable labels for Christmas cards\n"
        "Exec=christmas-cards\n"
        "Icon=christmas-cards\n"
        "Categories=Office;\n"
        "Terminal=false\n",
        encoding="utf-8",
    )
    icon = PACKAGING / "icons" / "christmas-cards.png"
    shutil.copy(icon, appdir / "christmas-cards.png")
    shutil.copy(icon, appdir / ".DirIcon")
    (appdir / "AppRun").write_text(
        "#!/bin/sh\n"
        'HERE="$(dirname "$(readlink -f "$0")")"\n'
        'exec "$HERE/usr/bin/christmas-cards" "$@"\n',
        encoding="utf-8",
    )
    (appdir / "AppRun").chmod(0o755)
    machine = platform.machine().replace("amd64", "x86_64")
    appimage = DIST / f"ChristmasCards-{VERSION}-linux-{machine}.AppImage"
    tool = find_appimagetool()
    if tool is None:
        archive = DIST / f"ChristmasCards-{VERSION}-linux-{machine}.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(appdir, arcname="ChristmasCards.AppDir")
        print(f"appimagetool was not found. Wrote {archive}")
        return
    env = os.environ.copy()
    env["ARCH"] = "x86_64" if machine in {"x86_64", "amd64"} else machine
    run([str(tool), str(appdir), str(appimage)], env=env)
    print(f"Wrote {appimage}")


def find_inno_compiler() -> Path | None:
    candidates = [
        Path(os.environ.get("INNO_SETUP", "")),
        Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
        Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
    ]
    which = shutil.which("iscc") or shutil.which("ISCC")
    if which:
        candidates.insert(0, Path(which))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def find_appimagetool() -> Path | None:
    env = os.environ.get("APPIMAGETOOL")
    if env and Path(env).is_file():
        return Path(env)
    which = shutil.which("appimagetool")
    if which:
        return Path(which)
    local = PACKAGING / "linux" / "appimagetool"
    if local.is_file():
        return local
    return None


def run(command: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> None:
    subprocess.run(command, cwd=cwd or ROOT, env=env, check=True)


if __name__ == "__main__":
    raise SystemExit(main())
