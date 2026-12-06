import json
import os
from datetime import datetime

class History:
    def __init__(self, file="data/history.json"):
        self.file = file
        self.data = self._load()
    
    def _load(self):
        if os.path.exists(self.file):
            try:
                with open(self.file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return []
        return []
    
    def save(self):
        with open(self.file, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)
    
    def add_scan(self, devices):
        self.data.append({
            "timestamp": datetime.now().isoformat(),
            "devices": [
                {
                    "ip": d['ip'],
                    "mac": d.get('mac', ''),
                    "vendor": d.get('vendor', ''),
                    "os": d.get('os', ''),
                    "ports": d.get('ports', []),
                    "risk_score": d.get('risk_score', 0)
                }
                for d in devices
            ]
        })
        self.save()
    
    def get_diff(self, devices):
        """Сравнивает с последним сканированием"""
        if not self.data:
            return {"new": [], "missing": []}
        
        last_scan = self.data[-1]
        last_ips = {d['ip'] for d in last_scan['devices']}
        current_ips = {d['ip'] for d in devices}
        
        return {
            "new": current_ips - last_ips,
            "missing": last_ips - current_ips
        }