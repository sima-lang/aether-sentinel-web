import json
from datetime import datetime
import os

class ReportGenerator:
    def __init__(self, report_dir="reports"):
        self.report_dir = report_dir
        os.makedirs(report_dir, exist_ok=True)
    
    def save(self, devices, format="html"):
        """Сохраняет отчёт в файл"""
        if format == "html":
            return self._save_html(devices)
        elif format == "json":
            return self._save_json(devices)
        else:
            return self._save_txt(devices)
    
    def _save_html(self, devices):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = os.path.join(self.report_dir, f"scan_{timestamp}.html")
        
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Сканер сети - отчёт</title>
            <style>
                body {{ background: #0a0a0f; color: #00ff41; font-family: monospace; }}
                table {{ border-collapse: collapse; width: 100%; }}
                th, td {{ border: 1px solid #00ff41; padding: 8px; text-align: left; }}
                th {{ background: #1a1a2e; }}
                tr:hover {{ background: #1a1a2e; }}
                h1 {{ color: #00ff41; }}
            </style>
        </head>
        <body>
            <h1>🕵️ Отчёт сканирования сети</h1>
            <p>Дата: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
            <p>Найдено устройств: {len(devices)}</p>
            <table>
                <tr>
                    <th>IP</th>
                    <th>MAC</th>
                    <th>Производитель</th>
                    <th>Открытые порты</th>
                </tr>
        """
        
        for device in devices:
            html += f"""
                <tr>
                    <td>{device.get('ip', '')}</td>
                    <td>{device.get('mac', 'Неизвестно')}</td>
                    <td>{device.get('vendor', 'Неизвестно')}</td>
                    <td>{', '.join(map(str, device.get('ports', [])))}</td>
                </tr>
            """
        
        html += """
            </table>
        </body>
        </html>
        """
        
        with open(filename, "w", encoding="utf-8") as f:
            f.write(html)
        
        return filename
    
    def _save_json(self, devices):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = os.path.join(self.report_dir, f"scan_{timestamp}.json")
        
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(devices, f, indent=2, ensure_ascii=False)
        
        return filename
    
    def _save_txt(self, devices):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = os.path.join(self.report_dir, f"scan_{timestamp}.txt")
        
        with open(filename, "w", encoding="utf-8") as f:
            f.write("=" * 50 + "\n")
            f.write("🕵️ Отчёт сканирования сети\n")
            f.write(f"Дата: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Найдено устройств: {len(devices)}\n")
            f.write("=" * 50 + "\n\n")
            
            for i, device in enumerate(devices, 1):
                f.write(f"{i}. IP: {device.get('ip', '')}\n")
                f.write(f"   MAC: {device.get('mac', 'Неизвестно')}\n")
                f.write(f"   Производитель: {device.get('vendor', 'Неизвестно')}\n")
                f.write(f"   Открытые порты: {', '.join(map(str, device.get('ports', [])))}\n\n")
        
        return filename