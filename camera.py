"""
camera.py - grab a downscaled JPEG from the Pi Camera Module 3 Wide.

Quick test:
    python camera.py        # writes frame.jpg
"""

import io
import time

from picamera2 import Picamera2

# 16:9 to match the Camera Module 3 sensor; small enough to keep
# Claude calls fast and cheap, big enough to see a ball across a room.
SIZE = (1024, 576)


class Camera:
    def __init__(self, size=SIZE):
        self.cam = Picamera2()
        config = self.cam.create_still_configuration(main={"size": size})
        self.cam.configure(config)
        self.cam.start()
        time.sleep(1.5)          # let autofocus and exposure settle

    def jpeg(self):
        buf = io.BytesIO()
        self.cam.capture_file(buf, format="jpeg")
        return buf.getvalue()

    def close(self):
        self.cam.stop()
        self.cam.close()


if __name__ == "__main__":
    cam = Camera()
    data = cam.jpeg()
    with open("frame.jpg", "wb") as f:
        f.write(data)
    cam.close()
    print(f"Wrote frame.jpg ({len(data) // 1024} KB)")
