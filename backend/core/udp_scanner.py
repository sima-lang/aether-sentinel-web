import socket
import threading
from concurrent.futures import ThreadPoolExecutor

class UDPScanner:
    def __init__(self, timeout=2):
        self.timeout = timeout
        self.open_ports = []
        self.lock = threading.Lock()
    
    def scan(self, ip, ports):
        """Сканирует UDP-порты"""
        self.open_ports = []
        
        with ThreadPoolExecutor(max_workers=50) as executor:
            futures = [executor.submit(self._check_udp, ip, port) for port in ports]
            for future in futures:
                port, is_open = future.result()
                if is_open:
                    self.open_ports.append(port)
        
        return sorted(self.open_ports)
    
    def _check_udp(self, ip, port):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(self.timeout)
            sock.sendto(b"\x00", (ip, port))
            data, addr = sock.recvfrom(1024)
            sock.close()
            return port, True
        except socket.timeout:
            return port, False
        except:
            return port, False