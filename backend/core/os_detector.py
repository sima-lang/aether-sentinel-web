import subprocess
import platform
import re

class OSDetector:
    @staticmethod
    def detect(ip):
        try:
            param = "-n" if platform.system() == "Windows" else "-c"
            result = subprocess.run(
                ["ping", param, "1", ip],
                capture_output=True,
                text=True,
                timeout=2
            )
            
            ttl = None
            for line in result.stdout.splitlines():
                match = re.search(r"[Tt][Tt][Ll]=(\d+)", line)
                if match:
                    ttl = int(match.group(1))
                    break
            
            if ttl is None:
                return "❓ Unknown"
            
            if ttl <= 64:
                return "🐧 Linux/macOS"
            elif ttl <= 128:
                return "🪟 Windows"
            elif ttl <= 255:
                return "🔧 Cisco/Unix"
            else:
                return "❓ Unknown"
        except:
            return "❓ Unknown"