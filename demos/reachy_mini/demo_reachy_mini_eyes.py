# import basic SIC framework components
# import demo-specific modules
import time

from sic_framework.core import sic_logging
from sic_framework.core.sic_application import SICApplication
from sic_framework.devices.common_reachy_mini.reachy_mini_eyes import (
    EYE_COLORS,
    ReachyMiniEyesAckRequest,
    ReachyMiniEyesBlinkingRequest,
    ReachyMiniEyesBlinkRequest,
    ReachyMiniEyesColorRequest,
    ReachyMiniEyesEnergyRequest,
    ReachyMiniEyesIntensityRequest,
    ReachyMiniEyesOffRequest,
    ReachyMiniEyesStartleRequest,
    ReachyMiniEyesStatusRequest,
)

# import device(s), service(s), and message(s) we will be using
from sic_framework.devices.reachy_mini import ReachyMiniDevice


class ReachyMiniEyesDemo(SICApplication):
    """
    Reachy Mini LED eyes demo.

    The LED eyes (brainwavecollective/reachy-eyes) are plugged into the robot
    over USB. They are controlled through eyes_server.py, which must be running
    on the robot (see the eyes setup notes). This demo goes through every eyes
    request: colors, a single eye, fading, effects, brightness, breathing and
    automatic blinking.
    """

    def __init__(self):
        super(ReachyMiniEyesDemo, self).__init__()

        self.mini = None
        self.mini_ip = "XXX"

        self.set_log_level(sic_logging.INFO)

        # Log files will only be written if set_log_file is called. Must be a valid full path to a directory.
        # self.set_log_file_path("/path/to/log/directory")

        # Load environment variables
        self.load_env("../../conf/.env")

        self.setup()

    def setup(self):
        """Initialize the Reachy Mini device."""
        self.logger.info("Initializing Reachy Mini for eyes demo...")
        self.mini = ReachyMiniDevice(mode="wireless", robot_ip=self.mini_ip)

    def check_eyes(self):
        """Check that the eyes server is running and has the eyes connected."""
        status = self.mini.eyes.request(ReachyMiniEyesStatusRequest())
        if not status.reachable:
            self.logger.error(
                "Eyes server not reachable; is eyes_server.py running on the robot?"
            )
            return False
        if not status.connected:
            self.logger.error(
                "Eyes server is running, but the eyes are not connected (check the USB cable)"
            )
            return False
        self.logger.info("Eyes connected")
        return True

    def tour(self):
        """Guided tour of the eyes features."""
        self.logger.info("--- All colors")
        for color in EYE_COLORS:
            self.logger.info(color)
            self.mini.eyes.request(ReachyMiniEyesColorRequest(color))
            time.sleep(1)

        self.logger.info("--- One color per eye")
        self.mini.eyes.request(ReachyMiniEyesColorRequest("GREEN", eye="LEFT"))
        self.mini.eyes.request(ReachyMiniEyesColorRequest("BLUE", eye="RIGHT"))
        time.sleep(2)

        self.logger.info("--- Fade from cyan to red in 1.5 seconds")
        self.mini.eyes.request(ReachyMiniEyesColorRequest("CYAN"))
        time.sleep(1)
        self.mini.eyes.request(ReachyMiniEyesColorRequest("RED", duration=1.5))
        time.sleep(3)

        self.logger.info("--- Effects: blink, ack, startle")
        for name, request in [
            ("blink", ReachyMiniEyesBlinkRequest()),
            ("ack", ReachyMiniEyesAckRequest()),
            ("startle", ReachyMiniEyesStartleRequest()),
        ]:
            self.logger.info(name)
            self.mini.eyes.request(request)
            time.sleep(1.5)

        self.logger.info("--- Brightness: dim, then full")
        self.mini.eyes.request(ReachyMiniEyesIntensityRequest(0.2))
        time.sleep(1.5)
        self.mini.eyes.request(ReachyMiniEyesIntensityRequest(1.0))
        time.sleep(1.5)

        self.logger.info("--- Breathing for 6 seconds")
        self.mini.eyes.request(ReachyMiniEyesEnergyRequest(0.9))
        time.sleep(6)
        self.mini.eyes.request(ReachyMiniEyesEnergyRequest(0.0))

        self.logger.info("--- Automatic blinking for 6 seconds")
        self.mini.eyes.request(ReachyMiniEyesBlinkingRequest(True))
        time.sleep(6)
        self.mini.eyes.request(ReachyMiniEyesBlinkingRequest(False))

        self.logger.info("--- Off")
        self.mini.eyes.request(ReachyMiniEyesOffRequest())

    def run(self):
        """Main application logic."""
        try:
            if self.check_eyes():
                self.tour()
                self.logger.info("Eyes demo complete")
        except Exception as e:
            self.logger.error("Exception: {}".format(e))
        finally:
            self.shutdown()


if __name__ == "__main__":
    demo = ReachyMiniEyesDemo()
    demo.run()
