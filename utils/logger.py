# utils/logger.py
import threading
from datetime import datetime

def log(msg: str, level: str = "INFO"):
    time = datetime.now().strftime("%H:%M:%S")
    thread = threading.current_thread().name
    print(f"[{time}] [{level}] ({thread}) → {msg}")
