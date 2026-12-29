"""
Shared code of the MCP demos in the folders nao and pepper. This is not a demo itself.

- ``McpSICApplication`` starts the MCP server of the robot and a LangGraph agent that uses its tools.
- ``McpChatDemo`` sends what the user types to the agent.
- ``McpVoiceDemo`` sends what the robot hears to the agent.
- ``run_chat_demo`` and ``run_voice_demo`` read the command line and start a demo.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import signal
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from sic_framework.core import sic_logging
from sic_framework.core.sic_application import SICApplication
from sic_framework.core.utils import format_exception_message
from sic_framework.mcp.mcp_server import call_tool_text
from sic_framework.mcp.naoqi.naoqi_client import (
    NaoqiMcpClient,
    build_google_stt_conf,
    mcp_session_log_dir,
)

CONF_DIR = Path(__file__).resolve().parent.parent.parent / "conf"

# Spoken via MCP say_text once the server session is up (stub mode logs only).
READY_ANNOUNCEMENT = "I'm ready when you are!"

DEFAULT_AGENT_MODEL = "openai:gpt-6-luna"

LISTEN_TOOL_NAME = "listen_for_speech"
# Must exceed the server's STT/listen timeout so MCP does not cut off a slow utterance.
LISTEN_MCP_TIMEOUT_S = 30.0


def format_message(m: BaseMessage) -> str:
    if isinstance(m, HumanMessage):
        role = "User"
    elif isinstance(m, AIMessage):
        role = "Assistant"
    elif isinstance(m, ToolMessage):
        role = f"Tool({m.name})"
    else:
        role = type(m).__name__
    content = m.content
    if isinstance(content, list):
        text = str(content)
    else:
        text = str(content) if content else ""
    extra = ""
    if isinstance(m, AIMessage) and m.tool_calls:
        extra = f" tool_calls={m.tool_calls!r}"
    return f"{role}: {text}{extra}"


def print_delta(messages: list[BaseMessage], start: int) -> None:
    # Only print new assistant/tool lines since the last turn (skip echoed user text).
    for m in messages[start:]:
        if isinstance(m, HumanMessage):
            continue
        line = format_message(m)
        if line.strip():
            print(line)


class McpSICApplication(SICApplication):
    """
    SICApplication base for asyncio MCP clients.

    Skips SIC's SIGINT/atexit handlers (they call sys.exit and break stdio MCP).
    Ctrl+C sets shutdown_event via asyncio; run() always cleans up in finally.
    """

    # What the agent is told about the messages it gets. A subclass sets this.
    instructions = ""
    # Tools of the server that the agent may not use.
    exclude_mcp_tools: frozenset[str] = frozenset()

    def __init__(
        self,
        *,
        client: NaoqiMcpClient,
        model: str,
        mcp_connections: dict[str, dict[str, Any]],
        thread_id: str,
        log_dir: str,
    ):
        super().__init__()
        self.client = client
        self.robot_name = client.config.robot_display_name
        self.model = model
        self.mcp_connections = mcp_connections
        self.thread_id = thread_id

        self.set_log_level(sic_logging.INFO)
        self.set_log_file_path(log_dir)

    def register_exit_handler(self) -> None:
        """Do not register handlers that sys.exit during asyncio.run."""
        self._shutdown_handler_registered = True

    def exit_handler(self, signum=None, frame=None) -> None:
        self.shutdown_event.set()

    def _interrupt(self) -> None:
        self._sigint_count += 1
        self.shutdown_event.set()
        if self._sigint_count >= 2:
            os._exit(130)
        self.logger.info("Stopping... (Ctrl+C again to force quit)")

    def _cleanup(self) -> None:
        # Client never owns the robot; the stdio MCP subprocess shuts down in its own finally.
        self.cleanup_resources(log_shutdown=False)

    async def _announce_ready(self, mcp_session: Any) -> None:
        try:
            result = await mcp_session.call_tool(
                "say_text",
                arguments={"text": READY_ANNOUNCEMENT, "animated": False},
            )
            text = call_tool_text(result)
            if text.startswith("ERROR:"):
                self.logger.warning("Ready announcement failed: %s", text)
        except Exception as exc:
            self.logger.warning("Ready announcement failed: %r", exc)

    async def _run_mcp_agent_session(
        self,
        *,
        model: str,
        mcp_connections: dict[str, dict[str, Any]],
        system_prompt: str,
        thread_id: str,
        exclude_mcp_tools: frozenset[str] = frozenset(),
    ) -> Any:
        from langchain.agents import create_agent
        from langchain.chat_models import init_chat_model
        from langchain_mcp_adapters.client import MultiServerMCPClient
        from langchain_mcp_adapters.tools import load_mcp_tools
        from langgraph.checkpoint.memory import InMemorySaver

        mcp = MultiServerMCPClient(mcp_connections)
        if len(mcp_connections) != 1:
            raise ValueError("expected exactly one MCP server in mcp_connections")
        server_name = next(iter(mcp_connections))
        loop = asyncio.get_running_loop()
        # Route Ctrl+C through shutdown_event instead of SIC's sys.exit-based handlers.
        try:
            loop.add_signal_handler(signal.SIGINT, self._interrupt)
            loop.add_signal_handler(signal.SIGTERM, self._interrupt)
        except (NotImplementedError, RuntimeError):
            pass

        session_started = False
        agent_error = None
        try:
            async with mcp.session(server_name) as session:
                tools = await load_mcp_tools(
                    session,
                    callbacks=mcp.callbacks,
                    server_name=server_name,
                    tool_interceptors=mcp.tool_interceptors,
                    tool_name_prefix=mcp.tool_name_prefix,
                )
                if exclude_mcp_tools:
                    # Voice demo drives listen_for_speech itself; the agent must not block on mic.
                    tools = [t for t in tools if t.name not in exclude_mcp_tools]
                session_started = True
                # Without reasoning the robot reacts faster, and one of the two OpenAI APIs requires it for tools.
                settings = (
                    {"reasoning_effort": "none"} if model == DEFAULT_AGENT_MODEL else {}
                )
                try:
                    agent = create_agent(
                        init_chat_model(model, **settings),
                        tools,
                        system_prompt=system_prompt,
                        checkpointer=InMemorySaver(),
                    )
                    await self._announce_ready(session)
                    # Subclasses implement chat REPL or voice listen loop against this session.
                    await self._async_mcp_loop(
                        agent, thread_id=thread_id, mcp_session=session
                    )
                except Exception as exc:
                    # Shown below, after the server has stopped.
                    agent_error = exc
        except (KeyboardInterrupt, asyncio.CancelledError):
            self.shutdown_event.set()
            return
        except SystemExit:
            raise
        except BaseException as exc:
            if self.shutdown_event.is_set():
                return
            if not session_started:
                self._handle_mcp_connect_error(exc)
                raise SystemExit(1) from exc
            agent_error = agent_error or exc

        if agent_error is not None and not self.shutdown_event.is_set():
            print(
                f"\nThe demo stopped because of an error.\n"
                f"Reason: {format_exception_message(agent_error)}\n\n"
                f"Common fixes:\n"
                f"  - Check the key of the language model in {CONF_DIR / '.env'}.\n"
                f"  - Check the name of the model: {model}\n"
                f"  - Check the internet connection.",
                file=sys.stderr,
            )
            raise SystemExit(1)

    def _handle_mcp_connect_error(self, exc: BaseException) -> None:
        self.client.print_mcp_stdio_spawn_help(exc)

    async def _async_mcp_loop(
        self, agent: Any, *, thread_id: str, mcp_session: Any = None
    ) -> None:
        raise NotImplementedError

    def run(self) -> None:
        self._sigint_count = 0
        self._cleanup_in_progress = False
        try:
            asyncio.run(self._async_run())
        finally:
            # Always tear down SIC client state even when asyncio exits via Ctrl+C.
            self._cleanup()

    async def _async_run(self) -> None:
        self.logger.info("Starting MCP agent session...")
        await self._run_mcp_agent_session(
            model=self.model,
            mcp_connections=self.mcp_connections,
            system_prompt=(
                f"You control a SoftBank {self.robot_name} via MCP tools. "
                f"{self.instructions} Use only the provided tools."
            ),
            thread_id=self.thread_id,
            exclude_mcp_tools=self.exclude_mcp_tools,
        )


async def _read_line(prompt: str) -> str:
    # input() blocks the thread pool so the asyncio event loop can still handle Ctrl+C.
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, lambda: input(prompt))


class McpChatDemo(McpSICApplication):
    """SIC app: keyboard chat -> LangGraph agent -> MCP tools of the robot."""

    instructions = (
        "The user types commands in a chat session; interpret each message as an "
        "instruction and use tools to fulfill it."
    )

    async def _async_mcp_loop(
        self, agent: Any, *, thread_id: str, mcp_session: Any = None
    ) -> None:
        # InMemorySaver keys conversation turns by thread_id across REPL lines.
        thread_config: dict[str, Any] = {"configurable": {"thread_id": thread_id}}
        prior_len = 0

        print(
            "MCP chat (stdio subprocess). Type a command and press Enter.\n"
            "Empty line or Ctrl+C to quit.\n"
        )
        while not self.shutdown_event.is_set():
            try:
                line = await _read_line("You> ")
            except (EOFError, KeyboardInterrupt):
                break
            if self.shutdown_event.is_set() or not line.strip():
                break
            result = await agent.ainvoke(
                {"messages": [HumanMessage(content=line.strip())]},
                thread_config,
            )
            messages = result.get("messages", [])
            print_delta(messages, prior_len)
            prior_len = len(messages)
            print()


class McpVoiceDemo(McpSICApplication):
    """SIC app: MCP listen_for_speech -> LangGraph agent -> MCP tools of the robot."""

    instructions = (
        "The user's message is speech transcribed from the robot's microphone; "
        "interpret it as a short command and use tools to fulfill it."
    )
    # Agent gets TTS/LED/motion tools only; the loop below owns the microphone.
    exclude_mcp_tools = frozenset({LISTEN_TOOL_NAME})

    def _handle_mcp_connect_error(self, exc: BaseException) -> None:
        self.client.print_mcp_stdio_spawn_help(
            exc,
            extra_lines=(
                "  - run-google-stt must be running.\n"
                "  - Google STT installed: pip install 'social-interaction-cloud[google-stt]'.\n"
                "  - Pass --google-keyfile or use the default conf/google/google-key.json.\n"
            ),
        )

    async def _listen_via_mcp(self, mcp_session: Any) -> str | None:
        # Blocking listen runs in the MCP server process where the robot mic + Google STT live.
        result = await mcp_session.call_tool(
            LISTEN_TOOL_NAME,
            arguments={},
            read_timeout_seconds=timedelta(seconds=LISTEN_MCP_TIMEOUT_S),
        )
        text = call_tool_text(result).strip()
        if text.startswith("ERROR:"):
            self.logger.error("%s", text)
            await asyncio.sleep(0.3)
            return None
        return text or None

    async def _async_mcp_loop(
        self, agent: Any, *, thread_id: str, mcp_session: Any = None
    ) -> None:
        thread_config: dict[str, Any] = {"configurable": {"thread_id": thread_id}}
        prior_len = 0
        self.logger.info(
            "Listening on the %s mic (via MCP). Speak a command; Ctrl+C to stop.\n",
            self.robot_name,
        )
        while not self.shutdown_event.is_set():
            transcript = await self._listen_via_mcp(mcp_session)
            if self.shutdown_event.is_set():
                break
            if not transcript:
                # Timeout or silence: poll again without waking the agent.
                continue
            self.logger.info("\n[heard] %s", transcript)
            result = await agent.ainvoke(
                {"messages": [HumanMessage(content=transcript)]},
                thread_config,
            )
            messages = result.get("messages", [])
            print_delta(messages, prior_len)
            prior_len = len(messages)


def _load_conf_dotenv() -> None:
    """Load conf/.env before the command line is read, because it can hold the robot IP and the model."""
    try:
        from dotenv import load_dotenv
    except ImportError as exc:
        print(
            "Missing python-dotenv. Install: pip install 'social-interaction-cloud[mcp]'\n",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc
    load_dotenv(CONF_DIR / ".env", override=False)


def _create_parser(
    client: NaoqiMcpClient, description: str, thread_id: str
) -> argparse.ArgumentParser:
    """Return a parser with the options that the chat and the voice demo share."""
    robot = client.config.robot_display_name
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--robot-ip",
        type=str,
        default=client.resolve_robot_ip(),
        help=f"{robot} IP. Default: ROBOT_IP or {robot.upper()}_IP.",
    )
    parser.add_argument(
        "--mcp-server-stub",
        action="store_true",
        help="Try the demo without a robot: the server only logs what it would do.",
    )
    parser.add_argument(
        "--mcp-server-arg",
        action="append",
        default=[],
        dest="mcp_server_args",
        metavar="ARG",
        help="Extra argv for the spawned MCP server. Repeatable.",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=os.environ.get(f"{robot.upper()}_MCP_AGENT_MODEL", DEFAULT_AGENT_MODEL),
        help="Language model of the agent, as provider:model. Default: %(default)s.",
    )
    parser.add_argument(
        "--thread-id",
        type=str,
        default=thread_id,
        help="LangGraph checkpointer thread id (conversation memory).",
    )
    parser.add_argument(
        "--log-dir",
        type=str,
        default=None,
        help=(
            "Directory for SIC file logs (client and stdio MCP server). "
            "Default: logs/mcp in this repository."
        ),
    )
    return parser


def _start(
    demo_class: type[McpSICApplication],
    client: NaoqiMcpClient,
    args: argparse.Namespace,
    stt_conf: dict[str, Any] | None = None,
) -> None:
    if args.model.startswith("openai:") and not os.environ.get("OPENAI_API_KEY"):
        print(
            f"OPENAI_API_KEY is not set. Add it to {CONF_DIR / '.env'}\n"
            "for the default OpenAI model, or pass --model for another provider.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    log_dir = (args.log_dir or "").strip() or mcp_session_log_dir(caller_file=__file__)
    demo_class(
        client=client,
        model=args.model,
        mcp_connections=client.mcp_stdio_connection(
            robot_ip=args.robot_ip,
            server_stub=args.mcp_server_stub,
            extra_server_args=args.mcp_server_args,
            log_dir=log_dir,
            stt_conf=stt_conf,
        ),
        thread_id=args.thread_id,
        log_dir=log_dir,
    ).run()


def run_chat_demo(client: NaoqiMcpClient) -> None:
    """Read the command line and start the chat demo for one robot."""
    _load_conf_dotenv()
    robot = client.config.robot_display_name
    parser = _create_parser(
        client,
        description=f"Keyboard chat with a LangGraph agent that calls {robot} MCP tools.",
        thread_id=f"{client.config.server_name}-mcp-chat",
    )
    _start(McpChatDemo, client, parser.parse_args())


def run_voice_demo(client: NaoqiMcpClient) -> None:
    """Read the command line and start the voice demo for one robot."""
    _load_conf_dotenv()
    robot = client.config.robot_display_name
    parser = _create_parser(
        client,
        description=f"{robot} mic + Google STT (MCP server) + LangGraph agent.",
        thread_id=f"{client.config.server_name}-mcp-voice",
    )
    parser.add_argument(
        "--google-keyfile",
        type=str,
        default=str(CONF_DIR / "google" / "google-key.json"),
    )
    parser.add_argument(
        "--language", type=str, default="en-US", help="Language of the speech."
    )
    args = parser.parse_args()

    stt_conf = None
    if not args.mcp_server_stub:
        if not (args.robot_ip or "").strip():
            parser.error(
                f"no robot IP: pass --robot-ip or set ROBOT_IP or {robot.upper()}_IP"
            )
        if not os.path.isfile(args.google_keyfile):
            parser.error(f"Google key file not found: {args.google_keyfile}")
        # The settings and the key go to the spawned MCP server, which owns the robot mic.
        stt_conf = build_google_stt_conf(
            google_keyfile=args.google_keyfile, language=args.language
        )
    _start(McpVoiceDemo, client, args, stt_conf)
