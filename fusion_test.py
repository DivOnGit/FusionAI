# fusion_test.py
import time
from core.fusion_controller import FusionController, attach_signal_handler

if __name__ == "__main__":
    fusion = FusionController()
    attach_signal_handler(fusion)
    fusion.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        fusion.stop()
