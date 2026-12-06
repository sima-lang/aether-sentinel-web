import pandas as pd
from datetime import datetime
from core.ports import PortScanner

class ExcelExporter:
    @staticmethod
    def export(devices, filename=None):
        if filename is None:
            filename = f"reports/scan_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        
        data = []
        for device in devices:
            # Добавляем строку с информацией об устройстве
            row = {
                "IP": device['ip'],
                "MAC": device.get('mac', ''),
                "Производитель": device.get('vendor', ''),
                "ОС": device.get('os', ''),
                "Количество портов": len(device.get('ports', [])),
                "Оценка риска": device.get('risk_score', 0)
            }
            data.append(row)
            
            # Добавляем строки для каждого порта
            for port in device.get('ports', []):
                data.append({
                    "IP": device['ip'],
                    "MAC": "",
                    "Производитель": "",
                    "ОС": "",
                    "Порт": port,
                    "Сервис": PortScanner.get_service(port),
                    "Уязвимость": len([v for v in device.get('vulnerabilities', []) if v['port'] == port]) > 0
                })
        
        df = pd.DataFrame(data)
        df.to_excel(filename, index=False)
        return filename