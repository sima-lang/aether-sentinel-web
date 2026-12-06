#!/usr/bin/env python3
"""Сборка Aether Sentinel в один исполняемый файл (PyInstaller).

Что делает:
  1. проверяет наличие PyInstaller;
  2. кладёт frontend/ и logo.png внутрь бинарника;
  3. собирает backend/main.py в один файл (onefile, console);
  4. готовый файл появляется в dist/.

Запуск:
    python build.py            # полная сборка (с отчётами XLSX/PDF и расписанием)
    python build.py --slim     # только ядро и API, без pandas/reportlab/schedule
    python build.py --clean    # сначала удалить build/ и dist/

Запуск собранного приложения:
    ./dist/aether-sentinel            # Linux/macOS
    dist\\aether-sentinel.exe         # Windows
    # если нужны привилегии для ARP/сканирования:
    sudo ./dist/aether-sentinel

Данные пишутся рядом с бинарником: data/ (config.json, whitelist.json, history.json)
и reports/ (готовые отчёты).
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENTRY = ROOT / "backend" / "main.py"
NAME = "aether-sentinel"
SEP = os.pathsep  # ':' на Unix, ';' на Windows

# Пакеты, которые PyInstaller иначе затягивает из общего окружения разработчика
# (в этом окружении сборка раздувалась до ~3 ГБ из-за torch/jedi/scipy и т.п.).
# Ни один из них приложению не нужен.
EXCLUDES = [
    "torch", "torchaudio", "torchvision", "scipy", "numba", "llvmlite",
    "IPython", "ipykernel", "jupyter", "jedi", "parso", "sympy",
    "pytest", "_pytest", "matplotlib", "tkinter", "PyQt5", "PyQt6", "PySide6",
    "sqlalchemy", "flask", "werkzeug", "sounddevice", "openwakeword", "silero_vad",
    "cv2", "pygame", "pandas", "openpyxl", "reportlab", "schedule",
]

# Что реально используется: экспорт XLSX/PDF и планировщик.
REPORT_MODULES = ["pandas", "openpyxl", "reportlab", "schedule"]


def fail(message: str) -> None:
    print(f"❌ {message}")
    sys.exit(1)


def check_pyinstaller() -> None:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        fail("PyInstaller не установлен. Установите: pip install pyinstaller")


def clean() -> None:
    for path in (ROOT / "build", ROOT / "dist"):
        if path.exists():
            print(f"🧹 Удаляю {path.name}/")
            shutil.rmtree(path)


def main() -> None:
    if not ENTRY.exists():
        fail(f"Не найден входной файл: {ENTRY}")
    if not (ROOT / "frontend" / "main.html").exists():
        fail("Не найден frontend/main.html")

    check_pyinstaller()
    if "--clean" in sys.argv:
        clean()

    slim = "--slim" in sys.argv
    excludes = list(EXCLUDES)
    if not slim:
        # В полной сборке оставляем только то, что нужно для отчётов и расписания
        excludes = [m for m in excludes if m not in REPORT_MODULES]

    args = [
        sys.executable, "-m", "PyInstaller",
        str(ENTRY),
        "--name", NAME,
        "--onefile",
        "--console",
        "--noconfirm",
        "--clean",
        "--paths", str(ROOT / "backend"),
        # Ресурсы внутри бинарника (см. BUNDLE_DIR в backend/main.py)
        "--add-data", f"{ROOT / 'frontend'}{SEP}frontend",
    ]
    logo = ROOT / "logo.png"
    if logo.exists():
        args += ["--add-data", f"{logo}{SEP}."]

    for module in excludes:
        args += ["--exclude-module", module]

    # uvicorn подтягивает реализации loop/http/websockets динамически
    args += [
        "--collect-submodules", "uvicorn",
        "--hidden-import", "websockets.legacy",
    ]

    print(f"📦 Сборка Aether Sentinel ({'slim' if slim else 'full'})...")
    result = subprocess.run(args, cwd=ROOT)
    if result.returncode != 0:
        fail("PyInstaller завершился с ошибкой")

    exe = ROOT / "dist" / (NAME + (".exe" if os.name == "nt" else ""))
    size_mb = exe.stat().st_size / (1024 * 1024) if exe.exists() else 0
    print(f"\n✅ Готово: {exe}  ({size_mb:.1f} МБ)")
    print("   Запуск: " + ("dist\\" if os.name == "nt" else "./dist/") + exe.name)


if __name__ == "__main__":
    main()
