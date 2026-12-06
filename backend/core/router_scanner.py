import socket
import subprocess
import platform
import re

class RouterScanner:
    @staticmethod
    def get_router_ip():
        """Определяет IP-адрес роутера (шлюз по умолчанию)"""
        try:
            system = platform.system()
            if system == "Windows":
                result = subprocess.run(["ipconfig"], capture_output=True, text=True)
                for line in result.stdout.splitlines():
                    if "Основной шлюз" in line or "Default Gateway" in line:
                        match = re.search(r"([\d.]+)", line)
                        if match:
                            return match.group(1)
            else:
                result = subprocess.run(["route", "-n"], capture_output=True, text=True)
                for line in result.stdout.splitlines():
                    if "0.0.0.0" in line:
                        parts = line.split()
                        if len(parts) >= 2:
                            return parts[1]
        except:
            pass
        return None
    
    @staticmethod
    def scan_router(router_ip):
        """Сканирует открытые порты на роутере"""
        if not router_ip:
            return None
        
        common_ports = [80, 443, 22, 23, 21, 8080, 8443, 9000]
        open_ports = []
        
        for port in common_ports:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.settimeout(1)
                    if s.connect_ex((router_ip, port)) == 0:
                        open_ports.append(port)
            except:
                pass
        
        return open_ports