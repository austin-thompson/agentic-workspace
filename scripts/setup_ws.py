"""Install or remove per-user wrappers. --bin confines all edits to a test directory."""
import argparse
import os
from pathlib import Path
import shlex
import shutil

ENTRY = Path(__file__).resolve().with_name("ws").as_posix()


def wrappers():
    files = {"ws": "#!/usr/bin/env bash\nexec bash " + shlex.quote(ENTRY) + ' "$@"\n'}
    if os.name == "nt":
        files["ws"] = ("#!/usr/bin/env bash\nset -eu\nentry=" + shlex.quote(ENTRY) +
                       '\nif [[ -n ${WSL_DISTRO_NAME:-} ]]; then entry=$(wslpath -u "$entry"); fi\n'
                       'exec bash "$entry" "$@"\n')
        git = shutil.which("git.exe")
        if not git:
            raise SystemExit("Git for Windows is required")
        bash = next((base / "bin/bash.exe" for base in Path(git).parents
                     if (base / "bin/bash.exe").is_file()), None)
        if not bash:
            raise SystemExit("Could not locate Git Bash next to git.exe")
        if "%" in ENTRY or "%" in str(bash):
            raise SystemExit("Choose a checkout and Git path without percent signs")
        files["ws.cmd"] = f'@echo off\r\n@setlocal DisableDelayedExpansion\r\n@"{bash}" "{ENTRY}" %*\r\n'
        files["ws.ps1"] = ("& '" + str(bash).replace("'", "''") + "' '" +
                           ENTRY.replace("'", "''") + "' @args\nexit $LASTEXITCODE\n")
    return files


def update_path(parts, folder, remove, marker):
    """Return a changed list only for a path entry this installer owns."""
    if remove:
        if not marker.is_file() or str(folder) not in parts:
            return parts
        result = parts.copy()
        result.remove(str(folder))
        return result
    if any(Path(os.path.expandvars(p)) == folder for p in parts if p):
        return parts
    return [*parts, str(folder)]


def user_path(folder, remove):
    import ctypes
    import winreg
    marker = folder / ".ws-path-owner"
    if marker.is_symlink() or (marker.exists() and marker.read_bytes() != ENTRY.encode()):
        raise SystemExit("Unrecognized PATH ownership marker")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0,
                        winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as key:
        try:
            value, kind = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            value, kind = "", winreg.REG_EXPAND_SZ
        parts = value.split(";") if value else []
        updated = update_path(parts, folder, remove, marker)
        if updated == parts:
            if remove and marker.exists():
                marker.unlink()
            return
        winreg.SetValueEx(key, "Path", 0, kind, ";".join(updated))
        if remove:
            marker.unlink()
        else:
            marker.write_bytes(ENTRY.encode())
    ctypes.windll.user32.SendMessageTimeoutW(0xffff, 0x1a, 0, "Environment", 2, 1000, None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", type=Path, help="Custom directory, no PATH edits")
    parser.add_argument("--remove", action="store_true")
    args = parser.parse_args()
    windows_path = os.name == "nt" and not args.bin
    folder = args.bin or (Path(os.environ["LOCALAPPDATA"]) / "agentic-workspace/bin"
                          if windows_path else Path.home() / ".local/bin")
    targets = {folder / name: text.encode() for name, text in wrappers().items()}
    if windows_path and folder.exists():
        extra = set(folder.iterdir()) - set(targets) - {folder / ".ws-path-owner"}
        if extra and not args.remove:
            raise SystemExit("Unexpected files in dedicated launcher directory")
    if not args.bin and not args.remove:
        existing = shutil.which("ws")
        if existing and Path(existing) not in targets:
            raise SystemExit(f"Another ws is already on PATH at {existing}")
    for path, data in targets.items():
        if path.is_symlink() or (path.exists() and (not path.is_file() or path.read_bytes() != data)):
            raise SystemExit(f"Refusing to replace or remove {path}")
    if windows_path and args.remove:
        user_path(folder, True)
    if not args.remove:
        folder.mkdir(parents=True, exist_ok=True)
    for path, data in targets.items():
        if args.remove:
            if path.exists():
                path.unlink()
        elif not path.exists():
            with path.open("xb") as stream:
                stream.write(data)
            if os.name != "nt":
                path.chmod(0o755)
    if windows_path and not args.remove:
        user_path(folder, False)
    print("Removed ws from" if args.remove else "Installed ws in", folder)
    if not args.bin and not args.remove:
        print("Start a new login shell. Ensure this directory is on your user PATH.")


if __name__ == "__main__":
    main()
