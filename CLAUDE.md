# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Repo Is

`sic_applications` is a collection of demo applications for the [Social Interaction Cloud (SIC)](https://github.com/Social-AI-VU/social-interaction-cloud) framework (`social-interaction-cloud` PyPI package). It also includes NarDial (`nardial` package) conversational demos, MCP-based AI agent demos for the NAO and Pepper robots, and Franka arm control demos.

This repo does **not** contain the SIC framework itself — it consumes it as a dependency.

On GitHub this repository is called `sic-demos`. New projects start from [sic-app-template](https://github.com/Social-AI-VU/sic-app-template). Change `conf/`, the Redis files and the basic application pattern there first, and then here.

## Setup

```bash
# Install in editable mode with dev tools
pip install -e ".[dev]"

# Install pre-commit hooks
pre-commit install
```

Credentials are kept outside version control:
- `conf/.env` — API keys (ElevenLabs, OpenAI, etc.)
- `conf/google/google-key.json` — Google Cloud service account
- `conf/redis/` — Redis config and TLS certs (redis-server.exe is bundled on Windows)

## Running Demos

Most demos require **Redis** running first:

```bash
# Linux/Mac
redis-server conf/redis/redis.conf

# Windows
.\conf\redis\redis-server.exe .\conf\redis\redis.conf
```

Additional services are started with `run-*` CLI commands installed by the SIC package, e.g.:
- `run-google-tts` / `run-google-stt`
- `run-elevenlabs-tts`
- `run-local-whisper`

Each demo script's docstring lists the exact services required for that script.

## Linting

CI runs on PRs to `main` against Python 3.11 and 3.12:

```bash
# Format
black .
isort .

# Check only (matches CI)
black . --check --diff
isort . --check --diff
```

## Architecture

### SIC Application Pattern

Every demo subclasses `SICApplication` from `sic_framework.core.sic_application`. The pattern is:

1. **`__init__`** — call `super().__init__()`, load env (`self.load_env("../../conf/.env")`), call `setup()`
2. **`setup()`** — instantiate devices (`Desktop()`, `Nao(ip=...)`, etc.) and services (STT, TTS, face detection, etc.), wire them together with `input_source=device.mic` style args, register callbacks
3. **`run()`** — main loop using `self.shutdown_event.is_set()` as the stop condition, with `self.shutdown()` in `finally`. Do not catch all errors in `run()`. SIC then shows the traceback and gives exit code 1

All applications are singletons per process. Components communicate over Redis pub/sub — that is why Redis must be running.

### Custom Components

`custom_components/` shows how to extend SIC components. Subclass the `*Component` class to override behavior, pair it with a `SICConnector` subclass that sets `component_class`, and register it with `SICComponentManager([MyComponent])` in `main()`.

### NarDial Demos (`demos/nardial/`)

NarDial demos use the `nardial` package for structured conversation management. The architecture is:

- **`SessionManager`** — drives a session agenda (list of dialog node IDs)
- **`ConversationAgent`** — wraps device + TTS + NLU providers
- **`InteractionConfig`** — timing and signaling behavior
- Dialog flows are defined in JSON files under `dialog_configs/` — nodes have `id`, `type` (`functional`/`narrative`), and a `moves` list with types `say`, `ask_open`, `ask_yesno`, `ask_options`, `branch`, etc.
- Devices are adapted via `DesktopAdapter` / `PepperAdapter` — the same dialog JSON runs on any device by swapping the adapter

Gitignored per-session state: `**/participants/` and `**/tts_cache/`.

### MCP / AI Agent Demos (`demos/mcp/`)

These use LangGraph + MCP (Model Context Protocol) to let an LLM agent control a NAO or Pepper:

- **`nao/nao_mcp_chat_client.py`**, **`pepper/pepper_mcp_chat_client.py`**: typed text input
- **`nao/nao_mcp_voice_client.py`**, **`pepper/pepper_mcp_voice_client.py`**: microphone of the robot via Google STT over MCP
- **`_mcp_client_common.py`**: the code of the demos, shared by both robots. The scripts above only choose the robot

The MCP server runs as a subprocess (spawned via `mcp_stdio_connection`); the client process calls tools over stdio. The servers are in the SIC repository, in `sic_framework/mcp`. The default model is `DEFAULT_AGENT_MODEL` in `_mcp_client_common.py`. Change it with `--model`, or with `NAO_MCP_AGENT_MODEL` or `PEPPER_MCP_AGENT_MODEL`. Use `--mcp-server-stub` to try a demo without a robot.

### Demos by Robot / Platform

| Directory | Platform |
|---|---|
| `demos/desktop/` | Webcam + mic on a PC |
| `demos/nao/` | SoftBank NAO |
| `demos/pepper/` | SoftBank Pepper |
| `demos/alphamini/` | Alphamini robot |
| `demos/reachy_mini/` | Pollen Robotics Reachy Mini |
| `demos/franka/` | Franka arm (SpaceMouse / voice control) |
| `demos/nardial/` | NarDial conversation demos (multi-platform) |
| `demos/mcp/` | MCP-based LLM agent demos |
| `demos/webserver/` | Web-based interaction demos |
| `demos/datastore/` | Redis-backed persistent storage demos |
