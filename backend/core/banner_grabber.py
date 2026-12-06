import socket

class BannerGrabber:
    @staticmethod
    def grab(ip, port, timeout=3):
        """Захватывает баннер сервиса"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            sock.connect((ip, port))
            
            # Отправляем запрос
            sock.send(b"\n")
            
            # Получаем баннер
            banner = sock.recv(1024).decode().strip()
            sock.close()
            
            return banner[:100]  # Ограничиваем длину
        except:
            return None