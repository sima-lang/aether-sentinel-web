# core/scanner.py
import socket
import threading
import platform
import subprocess
from core.utils import ping, ip_to_range, get_network_info, get_local_ip

class NetworkScanner:
    def __init__(self, max_threads=50):
        self.max_threads = max_threads
        self.devices = []
        self.lock = threading.Lock()
    
    def scan(self, ip=None, netmask=None, full=False):
        if ip is None or netmask is None:
            ip, netmask = get_network_info()
        
        print(f"📡 Сканирование сети: {ip}/{netmask}")
        ip_list = ip_to_range(ip, netmask)
        print(f"📡 Проверяем {len(ip_list)} IP...")
        
        threads = []
        local_ip = get_local_ip()
        
        for i, ip_addr in enumerate(ip_list):
            if not full and ip_addr == local_ip:
                continue
            
            if len(threads) >= self.max_threads:
                for t in threads:
                    t.join(timeout=2)
                threads = []
            
            t = threading.Thread(target=self._scan_ip, args=(ip_addr, full))
            t.start()
            threads.append(t)
        
        for t in threads:
            t.join(timeout=2)
        
        print(f"✅ Найдено устройств: {len(self.devices)}")
        return self.devices
    
    def _scan_ip(self, ip, full=False):
        # 1. Пинг как базовый фильтр
        if not ping(ip):
            return
        
        # 2. Полный режим: всё, что пингуется
        if full:
            with self.lock:
                self.devices.append({"ip": ip})
                print(f"   ✅ Найдено (full): {ip}")
            return
        
        # 3. Обычный режим: MAC ИЛИ порты (не И!)
        has_mac = self._check_arp_entry(ip)
        has_ports = self._check_common_ports(ip)
        
        if has_mac or has_ports:
            with self.lock:
                self.devices.append({"ip": ip})
                print(f"   ✅ Найдено: {ip} (MAC:{has_mac}, Ports:{has_ports})")
    
    def _check_arp_entry(self, ip):
        try:
            system = platform.system()
            cmd = ["arp", "-n", ip] if system != "Windows" else ["arp", "-a", ip]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=1)
            output = result.stdout.lower()
            
            import re
            mac_pattern = r"[a-f0-9]{2}[:-][a-f0-9]{2}[:-][a-f0-9]{2}[:-][a-f0-9]{2}[:-][a-f0-9]{2}[:-][a-f0-9]{2}"
            match = re.search(mac_pattern, output)
            
            return bool(match and "incomplete" not in output)
        except:
            return False
    
    def _check_common_ports(self, ip):
        common_ports = [80, 443, 22, 21, 25, 53, 135, 139, 445, 3306, 3389, 8080, 8443, 9090]
        for port in common_ports:
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(0.8)  # Увеличен с 0.3
                result = sock.connect_ex((ip, port))
                sock.close()
                if result == 0:
                    return True
            except:
                pass
        return False