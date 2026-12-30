"""Build a single-file Windows executable (dist/POE2PriceLookup.exe) via PyInstaller.

Usage:
    py scripts/build_exe.py
"""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENTRY = ROOT / "scripts" / "_exe_entry.py"
ZH_DICT = ROOT / "poe2price" / "data" / "zh.json.gz"
OCR_PS1 = ROOT / "poe2price" / "ocr.ps1"


def main():
    if not ZH_DICT.exists():
        print("zh.json.gz missing; syncing from Exiled Exchange 2 first...")
        subprocess.check_call([sys.executable, str(ROOT / "scripts" / "sync_zh.py")])

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--noconsole",
        "--name", "POE2PriceLookup",
        "--paths", str(ROOT),
        "--add-data", f"{ZH_DICT};poe2price/data",
        "--add-data", f"{OCR_PS1};poe2price",
        str(ENTRY),
    ]
    print("Running:", " ".join(cmd))
    subprocess.check_call(cmd, cwd=str(ROOT))
    exe = ROOT / "dist" / "POE2PriceLookup.exe"
    if exe.exists():
        size_mb = exe.stat().st_size / (1024 * 1024)
        print(f"\nBuilt successfully: {exe} ({size_mb:.1f} MB)")


if __name__ == "__main__":
    main()
