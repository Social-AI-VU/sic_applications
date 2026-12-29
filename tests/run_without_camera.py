"""
Run app.py with a fake camera and without a window. It stops after a few images.

With --fail there is an error in the main loop instead.
"""

import sys
import time
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
WANTED = 5
shown = []


class FakeCamera:
    def __init__(self, *args):
        pass

    def isOpened(self):
        return True

    def read(self):
        time.sleep(0.02)
        return True, numpy.full((48, 64, 3), 200, dtype=numpy.uint8)

    def release(self):
        pass


def fake_window(title, image):
    assert image.shape == (48, 64, 3) and abs(int(image.mean()) - 200) < 5
    shown.append(image)
    if "--fail" in sys.argv:
        raise RuntimeError("error made by the test")


def fake_key(milliseconds):
    if len(shown) < WANTED:
        return -1
    print("IMAGES SHOWN:", len(shown), flush=True)
    return ord("q")


with (
    patch.object(cv2, "VideoCapture", FakeCamera),
    patch.object(cv2, "imshow", fake_window),
    patch.object(cv2, "waitKey", fake_key),
    patch.object(cv2, "destroyAllWindows"),
):
    from app import MyApp

    MyApp().run()
