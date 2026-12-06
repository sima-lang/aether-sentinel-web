# backend/main.py
import sys
import os
import json
import asyncio
import threading
from pathlib import Path
from datetime import datetime
from typing import Optional

# Восстанавливаем PATH для pkexec/root
os.environ["PATH"] = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:" + os.environ.get("PATH", "")

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

FROZEN = getattr(sys, "frozen", False)

if FROZEN:
    # Собранный PyInstaller бинарник: ресурсы лежат в _MEIPASS,
    # а data/ и reports/ пишем рядом с исполняемым файлом.
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    EXE_DIR = Path(sys.executable).resolve().parent
    STATIC_DIR = BUNDLE_DIR
    FRONTEND_DIR = BUNDLE_DIR / "frontend"
    DATA_DIR = EXE_DIR / "data"
    REPORTS_DIR = EXE_DIR / "reports"
else:
    BASE_DIR = Path(__file__).resolve().parent
    PROJECT_DIR = BASE_DIR.parent
    STATIC_DIR = PROJECT_DIR
    FRONTEND_DIR = PROJECT_DIR / "frontend"
    DATA_DIR = PROJECT_DIR / "data"
    REPORTS_DIR = PROJECT_DIR / "reports"
    sys.path.append(str(BASE_DIR))

DATA_DIR.mkdir(exist_ok=True)
REPORTS_DIR.mkdir(exist_ok=True)

# --- ядро сканирования ---
try:
    from core.scanner import NetworkScanner
    from core.detector import DeviceDetector
    from core.ports import PortScanner
    from core.os_detector import OSDetector
    from core.vulnerability import VulnerabilityAnalyzer
    from core.utils import get_local_ip, ping
    CORE_AVAILABLE = True
except ImportError as e:
    print(f"⚠️ Core modules error: {e}")
    CORE_AVAILABLE = False

# --- модули, которые раньше не были подключены к API ---
try:
    from core.history import History
    from core.monitor import DeviceMonitor
    from core.notifier import TelegramNotifier
    from core.whitelist import Whitelist
    from core.router_scanner import RouterScanner
    from core.udp_scanner import UDPScanner
    from core.banner_grabber import BannerGrabber
    from core.cve_checker import CVEChecker
    from core.report import ReportGenerator
    from core.recommendations import Recommendations
    EXTRA_AVAILABLE = True
except ImportError as e:
    print(f"⚠️ Дополнительные модули недоступны: {e}")
    EXTRA_AVAILABLE = False

# --- опциональные: требуют сторонних пакетов (schedule / pandas / reportlab) ---
try:
    from core.scheduler import Scheduler
    SCHEDULER_AVAILABLE = True
except ImportError:
    SCHEDULER_AVAILABLE = False

try:
    from core.exporter import ExcelExporter
    EXCEL_AVAILABLE = True
except ImportError:
    EXCEL_AVAILABLE = False

try:
    from core.pdf_exporter import PDFExporter
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False


app = FastAPI(title="Aether Sentinel API")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

CONFIG_FILE = DATA_DIR / "config.json"
HISTORY_FILE = DATA_DIR / "history.json"
WHITELIST_FILE = DATA_DIR / "whitelist.json"
MONITOR_FILE = DATA_DIR / "device_history.json"

class ScanConfig(BaseModel):
    ports: int = 1000
    full_scan: bool = False

class UdpScanConfig(BaseModel):
    ip: str
    ports: list[int] = [53, 67, 68, 123, 137, 138, 161, 1900, 5353]

class WhitelistEntry(BaseModel):
    ip: str

class SettingsPayload(BaseModel):
    telegram_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    scan_schedule: Optional[str] = None  # off | daily | weekly
    scan_time: Optional[str] = "09:00"
    scan_day: Optional[str] = "monday"

class SchedulerPayload(BaseModel):
    action: str = "start"          # start | stop
    mode: str = "daily"            # daily | weekly
    time: str = "09:00"
    day: str = "monday"

active_connections: list[WebSocket] = []

# Последний скан: используется отчётами, историей, монитором и планировщиком
STATE = {
    "devices": [],
    "last_scan": None,
    "scanning": False,
    "scheduler": None,
    "diff": {"new": [], "missing": []},
}

# ================= конфигурация =================

def load_config() -> dict:
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError):
            return {}
    return {}

def save_config(data: dict) -> None:
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def notify(message: str) -> bool:
    if not EXTRA_AVAILABLE:
        return False
    try:
        return TelegramNotifier(str(CONFIG_FILE)).send(message)
    except Exception:
        return False

# ================= сканирование =================

def _demo_devices() -> list[dict]:
    """Демо-данные, если ядро недоступно."""
    return [
        {"ip": "192.168.1.1", "mac": "AA:BB:CC:DD:EE:FF", "vendor": "Cisco", "os": "Linux",
         "ports": [80, 443], "vulnerabilities": [], "risk_score": 0},
        {"ip": "192.168.1.50", "mac": "11:22:33:44:55:66", "vendor": "Apple", "os": "macOS",
         "ports": [22], "vulnerabilities": [], "risk_score": 1},
    ]

def perform_scan(max_ports: int = 1000, full: bool = False, on_device=None, on_progress=None) -> list[dict]:
    """Один скан сети. Колбэки on_device/on_progress используются WebSocket-режимом.

    Побочные эффекты: обновляет data/history.json, data/device_history.json,
    шлёт уведомления в Telegram о новых устройствах, пишет STATE.
    """
    STATE["scanning"] = True
    try:
        if not CORE_AVAILABLE:
            devices = _demo_devices()
            for i, d in enumerate(devices):
                if on_device:
                    on_device(d)
                if on_progress:
                    on_progress(int((i + 1) / len(devices) * 100))
            STATE["devices"] = devices
            STATE["last_scan"] = datetime.now().isoformat()
            return devices

        scanner = NetworkScanner()
        detector = DeviceDetector()
        port_scanner = PortScanner()
        os_det = OSDetector()
        vuln_analyzer = VulnerabilityAnalyzer()

        whitelist = Whitelist(str(WHITELIST_FILE)) if EXTRA_AVAILABLE else None
        monitor = DeviceMonitor(str(MONITOR_FILE)) if EXTRA_AVAILABLE else None

        ip, netmask = get_local_ip(), "255.255.255.0"
        devices = scanner.scan(ip, netmask, full=full)
        total = len(devices)

        for i, device in enumerate(devices):
            # Принудительный пинг для обновления ARP (чинит MAC); флаги — из core.utils
            ping(device["ip"])

            mac = detector.get_mac(device["ip"])
            device["mac"] = mac
            device["vendor"] = detector.get_vendor(mac)
            device["os"] = os_det.detect(device["ip"])
            device["ports"] = port_scanner.scan(device["ip"], max_port=max_ports)
            device["vulnerabilities"] = vuln_analyzer.analyze(device["ports"])
            device["risk_score"] = len(device["vulnerabilities"])
            if whitelist:
                device["whitelisted"] = whitelist.is_whitelisted(device["ip"])

            if on_device:
                on_device(device)
            if on_progress:
                on_progress(int((i + 1) / max(total, 1) * 100))

        # Новые устройства в сети — уведомление в Telegram (белый список игнорируем)
        if monitor:
            for new_device in monitor.check_new(devices):
                if not new_device.get("whitelisted"):
                    notify(
                        f"🆕 Новое устройство в сети\nIP: {new_device['ip']}\n"
                        f"MAC: {new_device.get('mac', 'Неизвестно')}\n"
                        f"Производитель: {new_device.get('vendor', 'Неизвестно')}"
                    )

        # История сканирований (сравнение «новые/пропавшие» — /api/history/diff)
        if EXTRA_AVAILABLE:
            history = History(str(HISTORY_FILE))
            diff = history.get_diff(devices)          # сравнение с ПРЕДЫДУЩИМ сканом
            STATE["diff"] = {
                "new": sorted(str(x) for x in diff["new"]),
                "missing": sorted(str(x) for x in diff["missing"]),
            }
            history.add_scan(devices)

        STATE["devices"] = devices
        STATE["last_scan"] = datetime.now().isoformat()
        return devices
    finally:
        STATE["scanning"] = False

def _send(ws: WebSocket, payload: dict, loop: asyncio.AbstractEventLoop) -> None:
    """Отправка из рабочего потока в loop WebSocket-обработчика."""
    try:
        asyncio.run_coroutine_threadsafe(ws.send_json(payload), loop)
    except Exception:
        pass

def run_scan(max_ports: int, full: bool, ws: WebSocket, loop: asyncio.AbstractEventLoop) -> None:
    try:
        devices = perform_scan(
            max_ports,
            full,
            on_device=lambda d: _send(ws, {"type": "device", "data": d}, loop),
            on_progress=lambda v: _send(ws, {"type": "progress", "value": v}, loop),
        )
        _send(ws, {"type": "complete", "total": len(devices)}, loop)
    except Exception as e:
        print(f"❌ Error: {e}")
        _send(ws, {"type": "error", "message": str(e)}, loop)

@app.websocket("/ws/scan")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    active_connections.append(websocket)
    loop = asyncio.get_running_loop()
    try:
        while True:
            data = await websocket.receive_text()
            config = ScanConfig.model_validate_json(data)
            thread = threading.Thread(
                target=run_scan,
                args=(config.ports, config.full_scan, websocket, loop),
                daemon=True
            )
            thread.start()
    except WebSocketDisconnect:
        if websocket in active_connections:
            active_connections.remove(websocket)

# ================= API: состояние и настройки =================

@app.get("/api/status")
async def api_status():
    config = load_config()
    return {
        "core_available": CORE_AVAILABLE,
        "extra_modules": EXTRA_AVAILABLE,
        "optional": {"scheduler": SCHEDULER_AVAILABLE, "excel": EXCEL_AVAILABLE, "pdf": PDF_AVAILABLE},
        "scanning": STATE["scanning"],
        "last_scan": STATE["last_scan"],
        "devices": len(STATE["devices"]),
        "whitelist": len(Whitelist(str(WHITELIST_FILE)).ips) if EXTRA_AVAILABLE else 0,
        "telegram_configured": bool(config.get("telegram_token") and config.get("telegram_chat_id")),
        "schedule": {"mode": config.get("scan_schedule", "off"), "time": config.get("scan_time", "09:00"),
                     "day": config.get("scan_day", "monday")},
    }

@app.get("/api/settings")
async def api_settings_get():
    config = load_config()
    token = config.get("telegram_token", "")
    # Токен не отдаём целиком — только признак и последние 4 символа
    config["telegram_token"] = f"••••{token[-4:]}" if token else ""
    return config

@app.post("/api/settings")
async def api_settings_set(payload: SettingsPayload):
    config = load_config()
    for key, value in payload.model_dump(exclude_none=True).items():
        config[key] = value
    save_config(config)

    applied = "сохранены"
    if SCHEDULER_AVAILABLE and config.get("scan_schedule") in ("daily", "weekly"):
        apply_schedule(config.get("scan_schedule"), config.get("scan_time", "09:00"), config.get("scan_day", "monday"))
        applied = "сохранены, расписание обновлено"
    return {"ok": True, "message": f"Настройки {applied}"}

@app.get("/api/devices")
async def api_devices():
    return {"last_scan": STATE["last_scan"], "devices": STATE["devices"]}

# ================= API: сканирование =================

@app.post("/api/scan")
async def api_scan(config: ScanConfig = ScanConfig()):
    """Скан без WebSocket: результат доступен в /api/devices и /api/reports."""
    devices = await asyncio.to_thread(perform_scan, config.ports, config.full_scan)
    return {"ok": True, "total": len(devices), "devices": devices}

@app.post("/api/scan/udp")
async def api_scan_udp(config: UdpScanConfig):
    if not EXTRA_AVAILABLE:
        raise HTTPException(status_code=501, detail="UDP-сканер недоступен")
    ports = await asyncio.to_thread(UDPScanner().scan, config.ip, config.ports)
    return {"ip": config.ip, "checked": config.ports, "open_udp_ports": ports}

@app.get("/api/router")
async def api_router():
    if not EXTRA_AVAILABLE:
        raise HTTPException(status_code=501, detail="Модуль роутера недоступен")
    ip = await asyncio.to_thread(RouterScanner.get_router_ip)
    ports = await asyncio.to_thread(RouterScanner.scan_router, ip) if ip else []
    return {"router_ip": ip, "open_ports": ports}

@app.get("/api/banner")
async def api_banner(ip: str = Query(...), port: int = Query(...)):
    if not EXTRA_AVAILABLE:
        raise HTTPException(status_code=501, detail="Banner grabber недоступен")
    banner = await asyncio.to_thread(BannerGrabber.grab, ip, port)
    return {"ip": ip, "port": port, "banner": banner}

@app.get("/api/cve")
async def api_cve(service: str = Query(...), version: str = Query(default=""), online: bool = Query(default=False)):
    if not EXTRA_AVAILABLE:
        raise HTTPException(status_code=501, detail="CVE-чекер недоступен")
    checker = CVEChecker()
    local = checker.check(service, version) if version else []
    remote = await asyncio.to_thread(checker.check_online, service, version) if online else []
    return {"service": service, "version": version, "local": local, "online": remote}

# ================= API: отчёты, история, рекомендации =================

@app.get("/api/reports")
async def api_reports():
    files = sorted(REPORTS_DIR.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    return {
        "reports": [
            {"name": f.name, "size": f.stat().st_size,
             "created": datetime.fromtimestamp(f.stat().st_mtime).isoformat()}
            for f in files if f.is_file()
        ]
    }

@app.get("/api/reports/{name}")
async def api_report_file(name: str):
    """Скачивание ранее сохранённого отчёта по имени файла."""
    safe = os.path.basename(name)
    if not safe or safe != name:
        raise HTTPException(status_code=400, detail="Некорректное имя файла")
    path = REPORTS_DIR / safe
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Отчёт не найден")
    return FileResponse(path, filename=safe)

@app.get("/api/export")
async def api_export(format: str = Query(default="json"), devices: bool = Query(default=False)):
    if not EXTRA_AVAILABLE:
        raise HTTPException(status_code=501, detail="Экспорт недоступен")
    data = STATE["devices"]
    if not data:
        raise HTTPException(status_code=400, detail="Нет данных: сначала выполните скан")

    fmt = format.lower()
    if fmt in ("json", "html", "txt"):
        path = await asyncio.to_thread(ReportGenerator(str(REPORTS_DIR)).save, data, fmt)
    elif fmt == "xlsx":
        if not EXCEL_AVAILABLE:
            raise HTTPException(status_code=501, detail="Нужен пакет pandas (pip install pandas openpyxl)")
        path = await asyncio.to_thread(
            ExcelExporter.export, data, str(REPORTS_DIR / f"scan_{datetime.now():%Y%m%d_%H%M%S}.xlsx")
        )
    elif fmt == "pdf":
        if not PDF_AVAILABLE:
            raise HTTPException(status_code=501, detail="Нужен пакет reportlab (pip install reportlab)")
        path = await asyncio.to_thread(
            PDFExporter.export, data, str(REPORTS_DIR / f"scan_{datetime.now():%Y%m%d_%H%M%S}.pdf")
        )
    else:
        raise HTTPException(status_code=400, detail="Форматы: json, html, txt, xlsx, pdf")

    return FileResponse(path, filename=os.path.basename(path))

@app.get("/api/recommendations")
async def api_recommendations():
    if not EXTRA_AVAILABLE:
        raise HTTPException(status_code=501, detail="Модуль рекомендаций недоступен")
    vulns = [v for d in STATE["devices"] for v in d.get("vulnerabilities", [])]
    return {"count": len(vulns), "recommendations": Recommendations.generate(vulns)}

@app.get("/api/history")
async def api_history(limit: int = Query(default=10, ge=1, le=100)):
    if not EXTRA_AVAILABLE or not HISTORY_FILE.exists():
        return {"scans": []}
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        scans = json.load(f)
    return {"total": len(scans), "scans": scans[-limit:]}

@app.get("/api/history/diff")
async def api_history_diff():
    """Что появилось/пропало по сравнению с предыдущим сканом."""
    if not EXTRA_AVAILABLE:
        raise HTTPException(status_code=501, detail="История недоступна")
    return STATE.get("diff", {"new": [], "missing": []})

# ================= API: белый список =================

@app.get("/api/whitelist")
async def api_whitelist():
    if not EXTRA_AVAILABLE:
        return {"ips": []}
    return {"ips": Whitelist(str(WHITELIST_FILE)).ips}

@app.post("/api/whitelist")
async def api_whitelist_add(entry: WhitelistEntry):
    if not EXTRA_AVAILABLE:
        raise HTTPException(status_code=501, detail="Белый список недоступен")
    wl = Whitelist(str(WHITELIST_FILE))
    wl.add(entry.ip.strip())
    return {"ok": True, "ips": wl.ips}

@app.delete("/api/whitelist")
async def api_whitelist_remove(ip: str = Query(...)):
    if not EXTRA_AVAILABLE:
        raise HTTPException(status_code=501, detail="Белый список недоступен")
    wl = Whitelist(str(WHITELIST_FILE))
    wl.remove(ip.strip())
    return {"ok": True, "ips": wl.ips}

# ================= API: планировщик =================

def apply_schedule(mode: str, time_str: str, day: str) -> None:
    """Пересоздаёт планировщик с новым расписанием."""
    if not SCHEDULER_AVAILABLE:
        raise HTTPException(status_code=501, detail="Нужен пакет schedule (pip install schedule)")

    def scheduled_scan():
        try:
            devices = perform_scan(1000, False)
            notify(f"📅 Плановое сканирование завершено\nУстройств: {len(devices)}")
        except Exception as e:
            notify(f"⚠️ Ошибка планового сканирования: {e}")

    if STATE["scheduler"]:
        STATE["scheduler"].stop()

    sched = Scheduler(scheduled_scan)
    if mode == "weekly":
        sched.add_weekly(day, time_str)
    else:
        sched.add_daily(time_str)
    sched.start()
    STATE["scheduler"] = sched

@app.get("/api/scheduler")
async def api_scheduler_status():
    config = load_config()
    return {
        "available": SCHEDULER_AVAILABLE,
        "running": STATE["scheduler"] is not None and STATE["scheduler"].running,
        "mode": config.get("scan_schedule", "off"),
        "time": config.get("scan_time", "09:00"),
        "day": config.get("scan_day", "monday"),
    }

@app.post("/api/scheduler")
async def api_scheduler(payload: SchedulerPayload):
    config = load_config()
    if payload.action == "stop":
        if STATE["scheduler"]:
            STATE["scheduler"].stop()
            STATE["scheduler"] = None
        config["scan_schedule"] = "off"
        save_config(config)
        return {"ok": True, "running": False}

    config.update({"scan_schedule": payload.mode, "scan_time": payload.time, "scan_day": payload.day})
    save_config(config)
    apply_schedule(payload.mode, payload.time, payload.day)
    return {"ok": True, "running": True, "mode": payload.mode, "time": payload.time, "day": payload.day}

# ================= UI =================

@app.get("/")
async def read_root():
    html_path = FRONTEND_DIR / "main.html"
    if html_path.exists():
        return FileResponse(str(html_path))
    return {"error": "File not found"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
