import json
import os

class Whitelist:
    def __init__(self, file="data/whitelist.json"):
        self.file = file
        self.ips = self._load()
    
    def _load(self):
        if os.path.exists(self.file):
            with open(self.file, 'r') as f:
                return json.load(f)
        return []
    
    def save(self):
        with open(self.file, 'w') as f:
            json.dump(self.ips, f, indent=2)
    
    def add(self, ip):
        if ip not in self.ips:
            self.ips.append(ip)
            self.save()
    
    def remove(self, ip):
        if ip in self.ips:
            self.ips.remove(ip)
            self.save()
    
    def is_whitelisted(self, ip):
        return ip in self.ips