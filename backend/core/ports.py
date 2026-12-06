# backend/core/ports.py
import socket
from concurrent.futures import ThreadPoolExecutor, as_completed

class PortScanner:
    @staticmethod
    def scan(ip, max_port=1024, timeout=0.5, workers=100):
        """
        Сканирует порты устройства используя многопоточность.
        Замена nmap на чистый Python sockets.
        """
        open_ports = []
        
        # Оптимизированный список частых портов для быстрого старта
        common_ports = [21, 22, 23, 25, 53, 80, 110, 135, 139, 143, 443, 445, 
                        993, 995, 1723, 3306, 3389, 5432, 5900, 8080, 8443]
        
        # Добавляем общие порты к диапазону, чтобы не дублировать
        ports_to_scan = set(range(1, max_port + 1))
        ports_to_scan.update(common_ports)
        ports_to_scan = sorted(list(ports_to_scan))[:max_port] # Обрезаем до лимита
        
        def check_port(port):
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(timeout)
                result = sock.connect_ex((ip, port))
                sock.close()
                if result == 0:
                    return port
            except:
                pass
            return None

        # Многопоточное сканирование
        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_to_port = {executor.submit(check_port, port): port for port in ports_to_scan}
            
            for future in as_completed(future_to_port):
                port = future.result()
                if port is not None:
                    open_ports.append(port)
                    
        return sorted(open_ports)