import schedule
import time
import threading
from datetime import datetime

class Scheduler:
    def __init__(self, scan_func):
        self.scan_func = scan_func
        self.running = False
        self.thread = None
    
    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._run)
        self.thread.daemon = True
        self.thread.start()
    
    def stop(self):
        self.running = False
    
    def _run(self):
        while self.running:
            schedule.run_pending()
            time.sleep(1)
    
    def add_daily(self, time_str="09:00"):
        schedule.every().day.at(time_str).do(self.scan_func)
        print(f"📅 Ежедневное сканирование в {time_str}")
    
    def add_weekly(self, day="monday", time_str="09:00"):
        getattr(schedule.every(), day).at(time_str).do(self.scan_func)
        print(f"📅 Еженедельное сканирование в {day} {time_str}")