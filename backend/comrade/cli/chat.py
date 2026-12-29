"""``comrade chat`` — interactive multi-turn chat REPL with voice support."""

from __future__ import annotations

import logging
import sys
from typing import List, Optional

import click
from rich.console import Console
from rich.markdown import Markdown
from rich.markup import escape

from comrade.cli.voice_chat import VOICE_EXIT, VoiceSession, read_voice_input, speak
from comrade.core.config import load_config
from comrade.core.events import EventBus
from comrade.core.types import Message, Role
from comrade.memory import publish_completed_exchange
from comrade.tools import create_tools_from_config, get_tool_names_from_config

logger = logging.getLogger(__name__)


def _safe_rich_label(value: object) -> str:
    return escape(str(value))


def _read_input(prompt: str = "You> ") -> Optional[str]:
    """Read user input with graceful EOF handling."""
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        return None


@click.command()
@click.option("-e", "--engine", "engine_key", default=None, help="Engine backend (ollama, mlx, llamacpp).")
@click.option(
    "-m",
    "--model",
    "model_name",
    default=None,
    help="Model ID. Omit to use config default.",
)
@click.option("-a", "--agent", "agent_name", default=None, help="Agent type (simple, orchestrator, computer_control, morning_digest).")
@click.option("--tools", default=None, help="Comma-separated tool names to enable.")
@click.option("--system", "system_prompt", default=None, help="Custom system prompt.")
@click.option(
    "--voice",
    "voice_mode",
    is_flag=True,
    default=False,
    help="Enable voice I/O: mic input with silence detection + TTS response playback.",
)
def chat(
    engine_key: str | None,
    model_name: str | None,
    agent_name: str | None,
    tools: str | None,
    system_prompt: str | None,
    voice_mode: bool,
) -> None:
    """Start an interactive multi-turn chat session.

    Pass --voice to use microphone input (silence-detection) and hear responses
    read back via text-to-speech.
    """
    console = Console(stderr=True)

    # Load configuration
    config = load_config()
    bus = EventBus(record_history=False)

    # Resolve engine
    from comrade.engine import get_engine
    resolved = get_engine(config, engine_key)
    if resolved is None:
        console.print("[red]No inference engine available.[/red]")
        sys.exit(1)

    engine_name, engine = resolved

    # Resolve model
    model = model_name or config.intelligence.default_model
    if not model:
        console.print("[red]No model available. Set default_model in config or use -m.[/red]")
        sys.exit(1)

    # Setup security
    from comrade.security import setup_security
    security = setup_security(config, engine, bus)
    engine = security.engine

    # Resolve agent
    agent = None
    agent_key = agent_name or config.agent.default_agent
    if agent_key and agent_key != "none":
        try:
            from comrade.agents import create_agent
            tool_names = get_tool_names_from_config(config)
            if tools:
                tool_names = [t.strip() for t in tools.split(",") if t.strip()]

            if tools:
                config.agent.tools = tools
            tool_instances = create_tools_from_config(config)

            kwargs = {"bus": bus, "tools": tool_instances, "max_turns": config.agent.max_turns}
            if system_prompt:
                kwargs["system_prompt"] = system_prompt

            def _confirm(prompt: str) -> bool:
                console.print(f"[yellow]Confirm:[/yellow] {prompt} [y/N] ", end="")
                ans = input().strip().lower()
                return ans in ("y", "yes")

            from comrade.tools.advanced import build_advanced_tools
            tool_instances.extend(build_advanced_tools(engine, model, config, tool_instances, _confirm, bus))
            kwargs["interactive"] = True
            kwargs["confirm_callback"] = _confirm

            agent = create_agent(agent_key, engine, model, **kwargs)
            console.print(f"[dim]Agent: {agent_key}[/dim]")
        except Exception as exc:
            console.print(f"[yellow]Agent '{_safe_rich_label(agent_key)}' failed: {escape(str(exc))}[/yellow]")
            agent = None

    # Voice session
    voice_session = VoiceSession(config) if voice_mode else None
    if voice_session is not None and sys.stdin.isatty():
        voice_session.warm_up()

    # Memory service
    memory_service = None
    try:
        from comrade.memory import build_memory_service
        memory_service = build_memory_service(config, engine, model, event_bus=bus)
        if memory_service is not None:
            memory_service.start()
            console.print("[dim]Memory: active[/dim]")
    except Exception as exc:
        console.print(f"[yellow]Memory service unavailable: {exc}[/yellow]")

    # Print banner
    voice_hint = (
        "  [magenta]Voice mode ON[/magenta] — type normally, or press Enter to speak; silence stops recording.\n"
        if voice_mode else ""
    )
    console.print(
        f"[green bold]ComrAde Chat[/green bold]\n"
        f"  Engine: [cyan]{_safe_rich_label(engine_name)}[/cyan]  "
        f"Model: [cyan]{_safe_rich_label(model)}[/cyan]"
        f"  Agent: [cyan]{_safe_rich_label(agent_key or 'direct')}[/cyan]\n"
        f"{voice_hint}"
        f"  Type /help for commands, /quit to exit.\n",
    )

    # Conversation state
    if not system_prompt and agent is None:
        system_prompt = config.agent.system_prompt or "You are ComrAde, a helpful AI assistant running locally."

    history: List[Message] = []
    if system_prompt:
        history.append(Message(role=Role.SYSTEM, content=system_prompt))

    # REPL loop
    while True:
        if voice_mode:
            assert voice_session is not None
            result = read_voice_input(console, voice_session)
            if result is VOICE_EXIT:
                console.print("\n[dim]Goodbye![/dim]")
                break
            if result is None:
                continue
            user_input = result
        else:
            user_input = _read_input()
            if user_input is None:
                console.print("\n[dim]Goodbye![/dim]")
                break
            user_input = user_input.strip()
            if not user_input:
                continue

        # Handle slash commands
        cmd = user_input.lower()
        if cmd in ("/quit", "/exit", "/q"):
            console.print("[dim]Goodbye![/dim]")
            break
        elif cmd == "/clear":
            history = []
            if system_prompt:
                history.append(Message(role=Role.SYSTEM, content=system_prompt))
            console.print("[dim]History cleared.[/dim]")
            continue
        elif cmd == "/model":
            console.print(f"Model: [cyan]{_safe_rich_label(model)}[/cyan]  Engine: [cyan]{_safe_rich_label(engine_name)}[/cyan]")
            continue
        elif cmd == "/help":
            console.print(
                "[bold]Commands:[/bold]\n"
                "  /quit, /exit  — end session\n"
                "  /clear        — clear conversation\n"
                "  /model        — show model info\n"
                "  /history      — show conversation\n"
                "  /help         — this message"
            )
            continue
        elif cmd == "/history":
            if not history:
                console.print("[dim]No history yet.[/dim]")
            else:
                for msg in history:
                    role_str = msg.role if isinstance(msg.role, str) else msg.role.value
                    role = role_str.upper()
                    console.print(f"[bold]{role}:[/bold] {msg.content[:200]}")
            continue

        # Add user message
        history.append(Message(role=Role.USER, content=user_input))

        # Inject memory context
        generation_history = history
        if config.agent.context_from_memory and memory_service:
            try:
                from comrade.memory.indexed import ranked
                facts = ranked(memory_service.list_facts(), user_input, config.memory.context_top_k)
                if facts:
                    fact_text = "\n".join(f"- {f.text}" for f in facts)
                    context_msg = Message(
                        role=Role.SYSTEM,
                        content=f"Relevant memories:\n{fact_text}",
                    )
                    generation_history = [history[0]] + [context_msg] + history[1:] if history else [context_msg]
            except Exception:
                pass

        # Generate response
        try:
            if agent is not None:
                from comrade.agents.base import AgentContext
                agent_context = AgentContext()
                for msg in generation_history[:-1]:
                    agent_context.conversation.append(msg)
                response = agent.run(user_input, context=agent_context)
                content = response.content
            else:
                result = engine.generate(generation_history, model=model)
                content = result.get("content", "") if isinstance(result, dict) else str(result)

            history.append(Message(role=Role.ASSISTANT, content=content))
            console.print()
            console.print(Markdown(content))
            console.print()

            if voice_mode:
                assert voice_session is not None
                speak(content, console, voice_session)

            publish_completed_exchange(bus, user_input, content, source="cli.chat")
        except KeyboardInterrupt:
            console.print("\n[dim]Generation interrupted.[/dim]")
        except Exception as exc:
            console.print(f"\n[red]Error: {exc}[/red]\n")

    # Cleanup
    if memory_service:
        memory_service.stop()


__all__ = ["chat"]