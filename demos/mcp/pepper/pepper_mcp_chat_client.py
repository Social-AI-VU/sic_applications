"""
Type commands for a Pepper. A language model carries them out with the tools of the Pepper MCP server.

The demo starts the MCP server itself. The server connects to the robot and offers tools to speak,
change the eye color and play animations. The code is in demos/mcp/_mcp_client_common.py.

IMPORTANT
1. Install the packages: pip install "social-interaction-cloud[mcp]"
2. Put your OPENAI_API_KEY in conf/.env. For another provider, use --model.
3. Start Redis. See the README. This is not needed with --mcp-server-stub.

Run it from the main folder of this repository:

    python demos/mcp/pepper/pepper_mcp_chat_client.py --robot-ip <PEPPER_IP>

Without a robot:

    python demos/mcp/pepper/pepper_mcp_chat_client.py --mcp-server-stub
"""

import sys
from pathlib import Path

from sic_framework.mcp.pepper.pepper_client import CLIENT

# The shared code is one folder up
sys.path.append(str(Path(__file__).resolve().parent.parent))
from _mcp_client_common import run_chat_demo  # noqa: E402

if __name__ == "__main__":
    run_chat_demo(CLIENT)
