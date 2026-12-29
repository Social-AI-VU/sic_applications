"""
My SIC application: show the camera of this computer.

This is the starting point for your own project. It needs no robot and no keys.

Before you start:
    1. Install the packages:  pip install -r requirements.txt
    2. Make your settings:    copy conf/.example_env to conf/.env
    3. Start Redis:           see README.md

Run:
    python app.py

Press q in the camera window, or Ctrl+C in the terminal, to stop.
"""

import queue
from pathlib import Path

import cv2
from dotenv import load_dotenv

# SIC connects to Redis at the first device or service. Load the settings before that.
load_dotenv(Path(__file__).resolve().parent / "conf" / ".env")

from sic_framework.core import sic_logging
from sic_framework.core.sic_application import SICApplication
from sic_framework.devices.common_desktop.desktop_camera import DesktopCameraConf
from sic_framework.devices.desktop import Desktop


class MyApp(SICApplication):
    """Shows the images of the camera in a window."""

    def __init__(self):
        super().__init__()
        self.set_log_level(sic_logging.INFO)
        self.images = queue.Queue(maxsize=1)
        self.setup()

    def setup(self):
        """Choose the devices and services, and connect them to your functions."""
        # flip=1 mirrors the image. Use flip=None to turn that off.
        self.desktop = Desktop(camera_conf=DesktopCameraConf(flip=1))
        self.desktop.camera.register_callback(self.on_image)

    def on_image(self, message):
        """SIC calls this for every new image, in another thread than run()."""
        if not self.images.full():  # skip images that we cannot show in time
            self.images.put(message.image)

    def run(self):
        """The main loop. It runs until you stop the application."""
        try:
            while not self.shutdown_event.is_set():
                try:
                    image = self.images.get(timeout=0.1)
                except queue.Empty:
                    continue
                cv2.imshow("My SIC application (press q to stop)", image)
                if cv2.waitKey(1) == ord("q"):
                    break
        except Exception as error:
            self.logger.error(
                "The application stopped because of an error: {}".format(error)
            )
        finally:
            cv2.destroyAllWindows()
            self.shutdown()  # stops the camera and closes the connection with Redis


if __name__ == "__main__":
    MyApp().run()
