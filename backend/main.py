# backend/main.py
import sys
import os
from pathlib import Path
import asyncio
import json
import threading
import subprocess
from datetime import datetime

# Восстанавливаем PATH для pkexec/root
os.environ["PATH"] = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:" + os.environ.get("PATH", "")

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

sys.path.append(str(Path(__file__).parent))

try:
    from core.scanner import NetworkScanner
    from core.detector import DeviceDetector
    from core.ports import PortScanner
    from core.os_detector import OSDetector
    from core.vulnerability import VulnerabilityAnalyzer
    from core.utils import get_local_ip
    CORE_AVAILABLE = True
except ImportError as e:
    print(f"⚠️ Core modules error: {e}")
    CORE_AVAILABLE = False

app = FastAPI(title="Aether Sentinel API")
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "..")), name="static")

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

class ScanConfig(BaseModel):
    ports: int = 1000
    full_scan: bool = False

active_connections: list[WebSocket] = []

@app.websocket("/ws/scan")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    active_connections.append(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            config = ScanConfig.model_validate_json(data)
            
            thread = threading.Thread(
                target=run_scan, 
                args=(config.ports, config.full_scan, websocket),
                daemon=True
            )
            thread.start()
    except WebSocketDisconnect:
        if websocket in active_connections:
            active_connections.remove(websocket)

def run_scan(max_ports: int, full: bool, ws: WebSocket):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    try:
        if not CORE_AVAILABLE:
            # Демо-режим
            import time
            demo = [
                {"ip": "192.168.1.1", "mac": "AA:BB:CC:DD:EE:FF", "vendor": "Cisco", "os": "Linux", "ports": [80, 443], "risk_score": 0},
                {"ip": "192.168.1.50", "mac": "11:22:33:44:55:66", "vendor": "Apple", "os": "macOS", "ports": [22], "risk_score": 1}
            ]
            for i, d in enumerate(demo):
                loop.run_until_complete(ws.send_json({"type": "device", "data": d}))
                loop.run_until_complete(ws.send_json({"type": "progress", "value": int((i+1)/len(demo)*100)}))
                time.sleep(0.5)
            loop.run_until_complete(ws.send_json({"type": "complete", "total": len(demo)}))
            return

        ip = get_local_ip()
        netmask = "255.255.255.0"
        
        scanner = NetworkScanner()
        detector = DeviceDetector()
        port_scanner = PortScanner()
        os_det = OSDetector()
        vuln_analyzer = VulnerabilityAnalyzer()
        
        devices = scanner.scan(ip, netmask, full=full)
        total = len(devices)
        
        for i, device in enumerate(devices):
            # 🔥 Принудительный пинг для обновления ARP (чинит MAC)
            subprocess.run(["ping", "-c", "1", "-W", "1", device['ip']], capture_output=True, timeout=2)
            
            mac = detector.get_mac(device['ip'])
            device['mac'] = mac
            device['vendor'] = detector.get_vendor(mac)
            device['os'] = os_det.detect(device['ip'])
            
            # 🔥 ИСПОЛЬЗУЕМ НОВЫЙ СКАНЕР ПОРТОВ С ПРАВИЛЬНЫМ АРГУМЕНТОМ
            device['ports'] = port_scanner.scan(device['ip'], max_port=max_ports)
            
            device['vulnerabilities'] = vuln_analyzer.analyze(device['ports'])
            device['risk_score'] = len(device['vulnerabilities'])
            
            loop.run_until_complete(ws.send_json({"type": "device", "data": device}))
            progress = int((i + 1) / max(total, 1) * 100)
            loop.run_until_complete(ws.send_json({"type": "progress", "value": progress}))
            
        loop.run_until_complete(ws.send_json({"type": "complete", "total": total}))
        
    except Exception as e:
        print(f"❌ Error: {e}")
        try:
            loop.run_until_complete(ws.send_json({"type": "error", "message": str(e)}))
        except: pass
    finally:
        loop.close()

@app.get("/")
async def read_root():
    html_path = os.path.join(os.path.dirname(__file__), "..", "frontend", "main.html")
    if os.path.exists(html_path):
        return FileResponse(html_path)
    return {"error": "File not found"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)