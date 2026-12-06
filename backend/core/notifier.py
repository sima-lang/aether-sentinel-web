import requests
import json
import os

class TelegramNotifier:
    def __init__(self, config_file="data/config.json"):
        self.config = self._load_config(config_file)
        self.token = self.config.get("telegram_token", "")
        self.chat_id = self.config.get("telegram_chat_id", "")
    
    def _load_config(self, config_file):
        if os.path.exists(config_file):
            with open(config_file, 'r') as f:
                return json.load(f)
        return {}
    
    def send(self, message):
        if not self.token or not self.chat_id:
            print("⚠️ Telegram не настроен")
            return False
        
        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        try:
            response = requests.post(url, json={
                "chat_id": self.chat_id,
                "text": message,
                "parse_mode": "HTML"
            }, timeout=10)
            return response.status_code == 200
        except:
            return False
    
    def notify_new_device(self, device):
        message = f"🆕 <b>Новое устройство в сети</b>\n"
        message += f"IP: {device['ip']}\n"
        message += f"MAC: {device.get('mac', 'Неизвестно')}\n"
        message += f"Производитель: {device.get('vendor', 'Неизвестно')}\n"
        message += f"ОС: {device.get('os', 'Неизвестно')}"
        self.send(message)
    
    def notify_vulnerability(self, device, vuln):
        risk_emoji = "🔴" if vuln['risk'] == "Критический" else "🟠" if vuln['risk'] == "Высокий" else "🟡"
        message = f"{risk_emoji} <b>Уязвимость на {device['ip']}</b>\n"
        message += f"Порт: {vuln['port']} ({vuln['name']})\n"
        message += f"Риск: {vuln['risk']}\n"
        message += f"Рекомендация: {vuln['recommendation']}"
        self.send(message)