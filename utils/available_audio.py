"""
This script lists the available audio input (microphones) and output (speakers) devices, using the sounddevice library.

Use the index and sample rate of a device in MicrophoneConf or SpeakersConf to select it.

No services are needed. Run it with: python available_audio.py
"""

import sounddevice as sd


class AvailableAudio:

    def list_available_audio_device(self):
        self._print_devices("Microphones", "Input", "max_input_channels")
        print()
        self._print_devices("Speakers", "Output", "max_output_channels")

    def _print_devices(self, title, kind, channels_key):
        print(f"Available {title}")
        for device in sd.query_devices():
            if device[channels_key] > 0:
                print(f"{kind} Device id {device['index']} - {device['name']}")
                print(f"    - Index: {device['index']}")
                print(f"    - Sample rate: {device['default_samplerate']}")


if __name__ == "__main__":
    available_audio = AvailableAudio()
    available_audio.list_available_audio_device()
