"""
Speak to a Pepper. A language model carries out what you say with the tools of the Pepper MCP server.

The demo starts the MCP server itself. The server connects to the robot and turns the sound of its
microphone into text with Google. The demo asks the server for the next sentence and gives it to the
language model. The code is in demos/mcp/_mcp_client_common.py.

IMPORTANT
1. Install the packages: pip install "social-interaction-cloud[mcp,google-stt]"
2. Put your OPENAI_API_KEY in conf/.env. For another provider, use --model.
3. Put your Google key in conf/google/google-key.json, or use --google-keyfile.
4. Start Redis. See the README.
5. Start the speech recognition in another terminal: run-google-stt

Run it from the main folder of this repository:

    python demos/mcp/pepper/pepper_mcp_voice_client.py --robot-ip <PEPPER_IP>
"""

import sys
from pathlib import Path

from sic_framework.mcp.pepper.pepper_client import CLIENT

# The shared code is one folder up
sys.path.append(str(Path(__file__).resolve().parent.parent))
from _mcp_client_common import run_voice_demo  # noqa: E402

if __name__ == "__main__":
    run_voice_demo(CLIENT)
