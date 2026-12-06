# backend/core/detector.py
import subprocess
import re
import json
import platform
from pathlib import Path

class DeviceDetector:
    def __init__(self):
        # Абсолютный путь к базе вендоров относительно корня проекта
        base_dir = Path(__file__).parent.parent.parent
        self.vendor_file = base_dir / "data" / "vendors.json"
        self.vendors = self._load_vendors()
        
        # Для отладки: проверяем, загрузилась ли база
        if self.vendors:
            print(f"✅ Detector loaded {len(self.vendors)} vendor entries")
        else:
            print("⚠️ Warning: Vendor database is empty or failed to load!")
    
    def _load_vendors(self):
        try:
            if self.vendor_file.exists():
                with open(self.vendor_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    # Нормализуем ключи: убираем дефисы/двоеточия, верхний регистр
                    return {k.replace("-", "").replace(":", "").upper(): v for k, v in data.items()}
        except Exception as e:
            print(f"❌ Error loading vendor DB: {e}")
        return {}
    
    def get_mac(self, ip):
        """Агрессивный поиск MAC-адреса (Root/Linux optimized)"""
        try:
            system = platform.system()
            
            if system == "Windows":
                result = subprocess.run(["arp", "-a", ip], capture_output=True, text=True, timeout=2)
                match = re.search(r"([a-f0-9]{2}-[a-f0-9]{2}-[a-f0-9]{2}-[a-f0-9]{2}-[a-f0-9]{2}-[a-f0-9]{2})", result.stdout, re.I)
                if match:
                    return match.group(1).replace("-", ":").upper()
            
            else:  # Linux
                # Метод 1: Прямое чтение из ядра /proc/net/arp (Самый надежный при root/pkexec)
                try:
                    with open("/proc/net/arp", "r") as f:
                        for line in f:
                            parts = line.split()
                            # Формат строки: IP address HW type Flags HW address Mask Device
                            if len(parts) >= 4 and parts[0] == ip:
                                mac = parts[3]
                                # Игнорируем неполные или нулевые записи
                                if mac != "00:00:00:00:00:00" and "(incomplete)" not in line.lower():
                                    return mac.upper()
                except Exception:
                    pass

                # Метод 2: ip neigh show (Fallback для современных дистрибутивов)
                result = subprocess.run(["ip", "neigh", "show", ip], capture_output=True, text=True, timeout=2)
                output = result.stdout
                if "FAILED" not in output.upper() and "incomplete" not in output.lower():
                    match = re.search(r"([a-f0-9]{2}:[a-f0-9]{2}:[a-f0-9]{2}:[a-f0-9]{2}:[a-f0-9]{2}:[a-f0-9]{2})", output, re.I)
                    if match:
                        return match.group(1).upper()

                # Метод 3: arp -n (Классика)
                result = subprocess.run(["arp", "-n", ip], capture_output=True, text=True, timeout=2)
                output = result.stdout
                if "incomplete" not in output.lower():
                    match = re.search(r"([a-f0-9]{2}:[a-f0-9]{2}:[a-f0-9]{2}:[a-f0-9]{2}:[a-f0-9]{2}:[a-f0-9]{2})", output, re.I)
                    if match:
                        return match.group(1).upper()
                    
        except Exception:
            pass
        
        return None
    
    def get_vendor(self, mac):
        """Определяет производителя с приоритетом на известные бренды"""
        if not mac:
            return "Неизвестно"
        
        clean_mac = mac.replace(":", "").replace("-", "").upper()
        prefix6 = clean_mac[:6]

        # 🔥 РУЧНАЯ ПРОВЕРКА ДЛЯ ИЗВЕСТНЫХ БРЕНДОВ (приоритет выше базы)
        known_vendors = {
            "409A30": "Keenetic (Zyxel)",
            "001D0F": "Keenetic (Zyxel)", 
            "C8D15E": "Keenetic (Zyxel)",
            "001FCF": "Keenetic (Zyxel)",
            "B0487A": "TP-Link",
            "50D4F7": "TP-Link",
            "A42BB0": "TP-Link",
            "001B21": "Apple",
            "ACDE48": "Apple",
            "DC:A6:32": "Intel",
        }
        
        # Проверяем ручную базу (нормализуем ключи словаря тоже)
        for key, name in known_vendors.items():
            if key.replace(":", "").replace("-", "").upper() == prefix6:
                return name

        # Проверка на приватный MAC (2-й бит первого байта = 1)
        # Такие адреса используют VM, Docker, рандомизация в iOS/Android
        try:
            first_byte = int(clean_mac[:2], 16)
            if first_byte & 0x02: 
                return "Local/Private MAC"
        except:
            pass

        # Поиск в основной базе OUI
        for length in [6, 7, 8]:
            p = clean_mac[:length]
            if p in self.vendors:
                return self.vendors[p]
        
        return "Неизвестно"