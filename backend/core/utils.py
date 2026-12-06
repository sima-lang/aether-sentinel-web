# core/utils.py
import subprocess
import platform
import re
import ipaddress
import socket
import os

def get_network_info():
    system = platform.system()
    if system == "Windows":
        return _get_windows_network_info()
    elif system in ("Linux", "Darwin"):
        return _get_unix_network_info()
    return "127.0.0.1", "255.255.255.0"

def _get_windows_network_info():
    try:
        result = subprocess.run(["ipconfig"], capture_output=True, text=True)
        lines = result.stdout.splitlines()
        for i, line in enumerate(lines):
            if "IPv4-адрес" in line or "IPv4 Address" in line:
                ip_match = re.search(r"[\d.]+", line)
                if ip_match:
                    ip = ip_match.group()
                    for j in range(i, min(i+10, len(lines))):
                        if "Маска подсети" in lines[j] or "Subnet Mask" in lines[j]:
                            mask_match = re.search(r"[\d.]+", lines[j])
                            if mask_match:
                                return ip, mask_match.group()
                    return ip, "255.255.255.0"
    except:
        pass
    return "127.0.0.1", "255.255.255.0"

def _get_unix_network_info():
    """Получает IP и маску через современные утилиты Linux/macOS"""
    # 1. Пробуем 'ip addr show' (современный стандарт)
    try:
        result = subprocess.run(["ip", "-o", "-4", "addr", "show"], 
                              capture_output=True, text=True, timeout=2)
        # Ищем интерфейс eth0/wlan0/enp... (исключаем lo/127.0.0.1)
        for line in result.stdout.splitlines():
            if "lo" not in line and "inet" in line:
                match = re.search(r"inet\s+([\d.]+)/(\d+)", line)
                if match:
                    ip = match.group(1)
                    prefix_len = int(match.group(2))
                    # Конвертируем префикс в маску (например /24 -> 255.255.255.0)
                    mask = str(ipaddress.IPv4Network(f"0.0.0.0/{prefix_len}", strict=False).netmask)
                    return ip, mask
    except:
        pass

    # 2. Fallback на nmcli (NetworkManager)
    try:
        result = subprocess.run(["nmcli", "-t", "-f", "IP4.ADDRESS", "device", "show"], 
                              capture_output=True, text=True, timeout=2)
        for line in result.stdout.splitlines():
            if "/" in line:
                parts = line.strip().split("/")
                if len(parts) == 2:
                    ip = parts[0]
                    prefix_len = int(parts[1])
                    mask = str(ipaddress.IPv4Network(f"0.0.0.0/{prefix_len}", strict=False).netmask)
                    return ip, mask
    except:
        pass

    # 3. Старый добрый ifconfig (для macOS и старых Linux)
    try:
        result = subprocess.run(["ifconfig"], capture_output=True, text=True, timeout=2)
        ip_match = re.search(r"inet ([\d.]+)\s+netmask", result.stdout)
        mask_match = re.search(r"netmask\s+0x([a-f0-9]+)", result.stdout)
        if ip_match:
            ip = ip_match.group(1)
            if ip != "127.0.0.1":
                mask = "255.255.255.0"
                if mask_match:
                    hex_mask = mask_match.group(1)
                    mask = ".".join([str(int(hex_mask[i:i+2], 16)) for i in range(0, 8, 2)])
                return ip, mask
    except:
        pass

    return "127.0.0.1", "255.255.255.0"

def ip_to_range(ip, netmask):
    try:
        network = ipaddress.IPv4Network(f"{ip}/{netmask}", strict=False)
        # Исключаем сетевой адрес и broadcast
        hosts = list(network.hosts())
        return [str(h) for h in hosts[:254]]  # Лимит для скорости
    except:
        base = ".".join(ip.split(".")[:3])
        return [f"{base}.{i}" for i in range(1, 255)]

def ping_command(ip, timeout_ms=1000):
    """Собирает кроссплатформенную команду ping.

    Флаги таймаута различаются по платформам:
      Linux (iputils):  -c <count>, -W <таймаут в СЕКУНДАХ>
      macOS (BSD):      -c <count>, -W <таймаут в МИЛЛИСЕКУНДАХ>
      Windows:          -n <count>, -w <таймаут в МИЛЛИСЕКУНДАХ>
    Прежний вариант с `-W 1` на macOS означал 1 мс — хост почти всегда
    считался недоступным; на Windows использовались Linux-флаги.
    """
    system = platform.system()
    if system == "Windows":
        return ["ping", "-n", "1", "-w", str(timeout_ms), ip]
    if system == "Darwin":
        return ["ping", "-n", "-c", "1", "-W", str(timeout_ms), ip]
    return ["ping", "-n", "-c", "1", "-W", str(max(1, round(timeout_ms / 1000))), ip]

def ping(ip, timeout_ms=1000):
    """Проверяет доступность устройства (ping). True — получен ответ."""
    cmd = ping_command(ip, timeout_ms)
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 2)
        return result.returncode == 0
    except (subprocess.SubprocessError, OSError):
        return False

def get_local_ip():
    """Надежное получение локального IP через UDP-сокет"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        # Проверка на localhost
        if ip.startswith("127.") or ip == "0.0.0.0":
            return _get_unix_network_info()[0]
        return ip
    except:
        return _get_unix_network_info()[0]

def is_admin():
    if platform.system() == "Windows":
        try:
            import ctypes
            return ctypes.windll.shell32.IsUserAnAdmin()
        except:
            return False
    else:
        return os.geteuid() == 0