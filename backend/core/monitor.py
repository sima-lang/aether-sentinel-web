import time
import json
import os

class DeviceMonitor:
    def __init__(self, history_file="data/device_history.json"):
        self.history_file = history_file
        self.history = self._load_history()
    
    def _load_history(self):
        if os.path.exists(self.history_file):
            with open(self.history_file, 'r') as f:
                return json.load(f)
        return {}
    
    def save_history(self):
        with open(self.history_file, 'w') as f:
            json.dump(self.history, f, indent=2)
    
    def check_new(self, devices):
        new_devices = []
        for device in devices:
            ip = device['ip']
            if ip not in self.history:
                new_devices.append(device)
                self.history[ip] = {
                    'first_seen': time.time(),
                    'mac': device.get('mac', ''),
                    'vendor': device.get('vendor', '')
                }
        if new_devices:
            self.save_history()
        return new_devices