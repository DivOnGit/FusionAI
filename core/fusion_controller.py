# core/fusion_controller.py
import threading
import signal
import time
from core.event_bus import EventBus
from utils.logger import log
from modules.ai_listener import AIListener
from modules.ai_speaker import AISpeaker

class FusionController:
    def __init__(self):
        self.event_bus = EventBus()
        self.modules = []
        self.running = False
        self.heartbeat_thread = threading.Thread(
            target=self._heartbeat, name="Heartbeat", daemon=True
        )

    def start(self):
        log("Starting FusionController...")
        self.running = True
        self.event_bus.start()

        listener = AIListener(self.event_bus)
        speaker = AISpeaker(self.event_bus)
        self.modules = [listener, speaker]

        for mod in self.modules:
            mod.start()

        # start heartbeat monitor
        self.heartbeat_thread.start()
        log("All modules started successfully")

    def stop(self):
        if not self.running:
            return
        log("Stopping FusionController...")
        self.running = False

        for mod in self.modules:
            mod.stop()

        self.event_bus.stop()
        log("FusionController stopped cleanly")

    # --- heartbeat monitor ---
    def _heartbeat(self):
        while self.running:
            alive_threads = [t.name for t in threading.enumerate()]
            log(f"Heartbeat OK | Active Threads: {len(alive_threads)}", level="DEBUG")
            time.sleep(5)

# --- graceful shutdown setup ---
def attach_signal_handler(controller: "FusionController"):
    def handle_sigint(sig, frame):
        log("Interrupt received, shutting down...")
        controller.stop()
        exit(0)
    signal.signal(signal.SIGINT, handle_sigint)
