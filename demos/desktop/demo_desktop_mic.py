# Import basic SIC framework modules
import threading
import wave

# Import demo-specific modules
from datetime import datetime

from sic_framework.core import sic_logging
from sic_framework.core.sic_application import SICApplication

# Import the device(s), service(s), and message(s) we will be using
from sic_framework.devices.common_desktop.desktop_microphone import MicrophoneConf
from sic_framework.devices.desktop import Desktop


class DesktopMicRecordingDemo(SICApplication):
    """
    This demo records five seconds of audio using the desktop microphone and saves it to your computer.

    The recording is saved as desktop_mic_<date>_<time>.wav in the folder where you start the demo.

    No services are needed, only Redis. Run it with: python demo_desktop_mic.py

    To use another microphone, set device_index in MicrophoneConf.
    Run utils/available_audio.py to see the indexes.
    """

    def __init__(self):
        super(DesktopMicRecordingDemo, self).__init__()
        self.record_seconds = 5
        self.mic_conf = MicrophoneConf(sample_rate=44100)
        self.output_path = "desktop_mic_{stamp}.wav".format(
            stamp=datetime.now().strftime("%Y%m%d_%H%M%S")
        )
        # 16-bit mono audio, so 2 bytes per sample
        self.bytes_needed = self.record_seconds * self.mic_conf.sample_rate * 2
        self.audio = bytearray()
        self.recorded = threading.Event()
        self.desktop = None

        self.set_log_level(sic_logging.INFO)

        # Log files will only be written if set_log_file_path is called. Must be a valid full path to a directory.
        # self.set_log_file_path("/path/to/log/directory")

        # Load environment variables
        self.load_env("../../conf/.env")

        # Setup the demo
        self.setup()

    def on_audio(self, message):
        """Collect the audio that the microphone sends, until there is enough."""
        if self.recorded.is_set():
            return
        self.audio.extend(message.waveform)
        if len(self.audio) >= self.bytes_needed:
            self.recorded.set()

    def setup(self):
        self.desktop = Desktop(mic_conf=self.mic_conf)

    def run(self):
        try:
            self.desktop.mic.register_callback(self.on_audio)
            self.logger.info("Recording for {} seconds...".format(self.record_seconds))

            # Wait a bit longer than the recording takes, because the microphone has to start
            if not self.recorded.wait(self.record_seconds + 5):
                self.logger.error("The microphone did not send enough audio")
                return

            with wave.open(self.output_path, "wb") as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)  # 16-bit PCM
                wav_file.setframerate(self.mic_conf.sample_rate)
                wav_file.writeframes(bytes(self.audio[: self.bytes_needed]))

            self.logger.info("Saved {}".format(self.output_path))
        except Exception as e:
            self.logger.error("Recording failed: {}".format(e))
        finally:
            self.shutdown()


if __name__ == "__main__":
    demo = DesktopMicRecordingDemo()
    demo.run()
