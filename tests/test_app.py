"""
Check that the application starts, shows images, stops and shows errors. Needs no camera.

Run it from the main folder: python -m unittest discover tests -v
It starts its own Redis server on a free port, with the settings in conf/redis/redis.conf.
"""

import os
import shutil
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path

import redis

ROOT = Path(__file__).resolve().parent.parent
PASSWORD = "only-for-this-test"


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class AppTest(unittest.TestCase):
    def setUp(self):
        bundled = ROOT / "conf" / "redis" / "redis-server.exe"
        server = (
            str(bundled) if sys.platform == "win32" else shutil.which("redis-server")
        )
        self.assertTrue(server, "Install Redis first, see README.md")
        self.port = free_port()
        process = subprocess.Popen(
            [
                server,
                "conf/redis/redis.conf",
                "--port",
                str(self.port),
                "--requirepass",
                PASSWORD,
                "--save",
                "",
            ],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
        )
        self.addCleanup(process.wait, 10)
        self.addCleanup(process.terminate)
        with redis.Redis(port=self.port, password=PASSWORD) as client:
            for _ in range(50):
                self.assertIsNone(process.poll(), "Redis did not start")
                try:
                    client.ping()
                    return
                except redis.exceptions.ConnectionError:
                    time.sleep(0.1)
        self.fail("Redis did not answer")

    def run_app(self, *arguments):
        settings = {
            "DB_IP": "127.0.0.1",
            "DB_PORT": str(self.port),
            "DB_PASS": PASSWORD,
        }
        return subprocess.run(
            [sys.executable, str(ROOT / "tests" / "run_without_camera.py"), *arguments],
            env={**os.environ, **settings},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )

    def test_app_shows_images_and_stops(self):
        result = self.run_app()
        self.assertIn("IMAGES SHOWN: 5", result.stdout, result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_error_is_shown_and_gives_exit_code_1(self):
        result = self.run_app("--fail")
        self.assertIn("Traceback (most recent call last)", result.stdout, result.stdout)
        self.assertIn("RuntimeError: error made by the test", result.stdout)
        self.assertEqual(result.returncode, 1, result.stdout)


if __name__ == "__main__":
    unittest.main()
