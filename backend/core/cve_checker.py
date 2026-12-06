import json
import os
import requests

class CVEChecker:
    def __init__(self, db_file="data/cve.json"):
        self.db_file = db_file
        self.cve_db = self._load_db()
    
    def _load_db(self):
        if os.path.exists(self.db_file):
            with open(self.db_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}
    
    def check(self, service, version):
        """Проверяет, есть ли известные CVE для сервиса"""
        if service not in self.cve_db:
            return []
        
        cves = []
        for cve in self.cve_db[service]:
            if version in cve["versions"]:
                cves.append(cve)
        return cves
    
    def check_online(self, service, version):
        """Проверяет CVE через онлайн-базу (NVD)"""
        try:
            url = f"https://services.nvd.nist.gov/rest/json/cves/2.0?keywordSearch={service} {version}"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                return data.get("vulnerabilities", [])
        except:
            pass
        return []