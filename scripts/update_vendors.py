#!/usr/bin/env python3
"""Собирает базу производителей по MAC (OUI) в data/vendors.json.

Зачем: приложение определяет производителя устройства по первым 6/7/8 hex-символам
MAC. Готовая база в репозиторий не входит (это ~3 МБ чужого справочника), поэтому
её нужно сгенерировать один раз. Источник — официальные реестры IEEE:

    MA-L (24 бита)  https://standards-oui.ieee.org/oui/oui.csv
    MA-M (28 бит)   https://standards-oui.ieee.org/oui28/mam.csv
    MA-S (36 бит)   https://standards-oui.ieee.org/oui36/oui36.csv

Формат результата — словарь, который читает backend/core/detector.py:
    {"286FB9": "Nokia Shanghai Bell Co., Ltd.", "C85CE27": "SYNERGY SYSTEMS ..."}

Запуск:
    python scripts/update_vendors.py            # в data/vendors.json
    python scripts/update_vendors.py --out /tmp/vendors.json
"""
import argparse
import csv
import io
import json
import pathlib
import sys
import urllib.request

SOURCES = [
    ("MA-L", "https://standards-oui.ieee.org/oui/oui.csv"),
    ("MA-M", "https://standards-oui.ieee.org/oui28/mam.csv"),
    ("MA-S", "https://standards-oui.ieee.org/oui36/oui36.csv"),
]


def fetch(url: str) -> str:
    print(f"  ↓ {url}")
    # IEEE отдаёт 418 без «браузерного» User-Agent
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36",
        "Accept": "text/csv,*/*",
    })
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse(text: str) -> dict[str, str]:
    """CSV IEEE: Registry,Assignment,Organization Name,Address."""
    vendors: dict[str, str] = {}
    reader = csv.reader(io.StringIO(text))
    next(reader, None)  # заголовок
    for row in reader:
        if len(row) < 3:
            continue
        prefix = row[1].strip().upper()
        name = row[2].strip().strip('"')
        if prefix and name:
            vendors[prefix] = name
    return vendors


def main() -> int:
    parser = argparse.ArgumentParser(description="Обновление базы производителей по MAC")
    parser.add_argument("--out", default="data/vendors.json", help="куда сохранить (по умолчанию data/vendors.json)")
    args = parser.parse_args()

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    vendors: dict[str, str] = {}
    for label, url in SOURCES:
        try:
            part = parse(fetch(url))
        except Exception as exc:
            print(f"  ⚠️ {label}: не удалось загрузить ({exc}) — пропускаю")
            continue
        print(f"  ✓ {label}: {len(part)} записей")
        vendors.update(part)

    if not vendors:
        print("❌ Не удалось получить ни одной записи. Проверьте интернет.")
        return 1

    with open(out, "w", encoding="utf-8") as f:
        json.dump(vendors, f, ensure_ascii=False, separators=(",", ":"))

    size_mb = out.stat().st_size / (1024 * 1024)
    print(f"\n✅ Сохранено: {out} — {len(vendors)} записей, {size_mb:.1f} МБ")
    print("   Приложение подхватит файл при следующем сканировании.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
