"""ComrAde main entry point."""

import sys
import click
from rich.console import Console

console = Console()


@click.group()
@click.version_option(version="0.1.0")
def main():
    """ComrAde - Local-first Personal AI Assistant for macOS."""
    from comrade.offline import restrict_network
    restrict_network()


@main.command()
@click.option("--preset", default=None, help="Preset configuration to use.")
@click.option("--force", is_flag=True, help="Overwrite existing config.")
def init(preset: str, force: bool):
    """Initialize ComrAde configuration."""
    from comrade.core.config import load_config, save_config, create_default_config
    from comrade.core.paths import get_config_path, ensure_directories

    config_path = get_config_path()
    if config_path.exists() and not force:
        console.print(f"[yellow]Config already exists at {config_path}. Use --force to overwrite.[/yellow]")
        return

    ensure_directories()
    config = create_default_config()
    save_config(config)
    console.print(f"[green]Created config at {config_path}[/green]")
    console.print("[dim]Edit ~/.comrade/config.toml to customize settings.[/dim]")
    console.print("[dim]Run 'comrade chat' to start.[/dim]")


@main.command()
@click.option("-e", "--engine", default=None, help="Engine backend.")
@click.option("-m", "--model", default=None, help="Model ID.")
@click.option("-a", "--agent", default=None, help="Agent type.")
@click.option("--tools", default=None, help="Comma-separated tool names.")
@click.option("--system", default=None, help="Custom system prompt.")
@click.option("--voice", is_flag=True, default=False, help="Enable voice I/O.")
def chat(engine: str, model: str, agent: str, tools: str, system: str, voice: bool):
    """Start interactive chat session."""
    from comrade.cli.chat import chat as chat_cmd
    # Forward to the chat command
    ctx = click.get_current_context()
    ctx.invoke(chat_cmd, engine_key=engine, model_name=model, agent_name=agent, tools=tools, system_prompt=system, voice_mode=voice)


@main.command()
def doctor():
    """Check the actual configured offline components without provisioning."""
    import shutil
    import subprocess
    from comrade.core.config import load_config
    from comrade.engine import get_engine
    from comrade.offline import whisper_path, ROOT
    config = load_config()
    failures = []

    def check(name, fn):
        try:
            result = fn()
            if not result:
                raise ValueError("unavailable")
            click.echo(f"OK {name}: {result}")
        except Exception as exc:
            failures.append(name)
            click.echo(f"FAIL {name}: {exc}")

    def inference():
        name, engine = get_engine(config)
        if not engine.health():
            raise RuntimeError("start scripts/local.sh first")
        model = config.intelligence.default_model
        if name == "ollama":
            engine.require_model(model)
        return f"{name} {model}"

    def voice():
        voices = subprocess.check_output(["say", "-v", "?"], text=True)
        if config.speech.tts_backend != "macos-say":
            raise ValueError("select macos-say")
        return next((line for line in voices.splitlines()
                     if line.startswith(config.speech.voice_id + " ")), None)

    click.echo(f"Python {sys.version.split()[0]}, {shutil.disk_usage(ROOT.parent).free // 2**30} GiB free")
    check("Inference", inference)
    check("Whisper", lambda: whisper_path(config.speech.model))
    check("Speech", voice)
    if sys.platform == "darwin":
        import ctypes
        cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        ax = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
        for label, probe in [("Screen Recording", cg.CGPreflightScreenCaptureAccess),
                             ("Accessibility", ax.AXIsProcessTrusted)]:
            probe.restype = ctypes.c_bool
            click.echo(f"{label} for this process: {'granted' if probe() else 'not granted (optional)'}")
    if failures:
        raise click.ClickException("Unavailable: " + ", ".join(failures))


@main.command()
@click.argument("args", nargs=-1)
def memory(args):
    """Manage long-term memory."""
    from comrade.memory import create_fact_store

    store = create_fact_store()

    if not args or args[0] == "list":
        facts = store.list()
        if not facts:
            console.print("[dim]No facts stored.[/dim]")
        else:
            for i, fact in enumerate(facts):
                trust = "✓" if fact.trusted_for_recall else "⚠"
                console.print(f"{i+1}. [{trust}] {fact.text} ({fact.source})")
    elif args[0] == "stats":
        console.print(f"Total facts: {store.count()}")
        console.print(f"Store path: {store.path}")
    elif args[0] == "clear":
        if len(args) > 1 and args[1] == "--confirm":
            count = store.clear()
            console.print(f"Cleared {count} facts.")
        else:
            console.print("[yellow]Use 'comrade memory clear --confirm' to confirm.[/yellow]")
    else:
        console.print("[red]Unknown memory command. Use: list, stats, clear[/red]")


@main.command()
@click.argument("args", nargs=-1)
def skills(args):
    """Manage agent skills."""
    from comrade.tools import SkillManageTool
    import json

    tool = SkillManageTool()

    if not args or args[0] == "list":
        result = tool.execute(action="list")
        console.print(result.content)
    elif args[0] == "create":
        if len(args) < 3:
            console.print("[red]Usage: comrade skills create <name> <description> [steps_json][/red]")
            return
        name = args[1]
        desc = args[2]
        steps = []
        if len(args) > 3:
            try:
                steps = json.loads(args[3])
            except json.JSONDecodeError:
                console.print("[red]Invalid steps JSON[/red]")
                return
        result = tool.execute(action="create", name=name, description=desc, steps=steps)
        console.print(result.content)
    elif args[0] == "load":
        if len(args) < 2:
            console.print("[red]Usage: comrade skills load <name>[/red]")
            return
        result = tool.execute(action="load", name=args[1])
        console.print(result.content)
    elif args[0] == "delete":
        if len(args) < 2:
            console.print("[red]Usage: comrade skills delete <name>[/red]")
            return
        result = tool.execute(action="delete", name=args[1])
        console.print(result.content)
    else:
        console.print("[red]Unknown skills command. Use: list, create, load, delete[/red]")


@main.command()
@click.argument("channel", required=False)
def connect(channel: str):
    raise click.ClickException("Online channels are disabled in offline mode.")


@main.command()
def digest():
    raise click.ClickException("Online digests are disabled in offline mode.")


@main.command()
def serve():
    """Run as a JSON-RPC server for Tauri frontend."""
    from contextlib import redirect_stdout
    from comrade.runtime import run_server
    import os
    if os.getenv("COMRADE_CHECK_AX") == "1":
        from comrade.offline import ROOT
        import subprocess
        print(subprocess.check_output([ROOT / "bin/textedit", "--check"], text=True).strip(), file=sys.stderr)
    # Libraries may log to stdout; keep the protocol stream separate.
    with redirect_stdout(sys.stderr):
        run_server(output_stream=sys.__stdout__)


@main.group()
def schedule():
    """Manage opt-in local reminders and scheduled tasks."""


@schedule.command("add")
@click.argument("task")
@click.option("--at", required=True, help="Future local ISO datetime, e.g. 2027-01-05T08:00")
@click.option("--daily", is_flag=True)
@click.option("--agent-task", is_flag=True, help="Run an assistant task instead of displaying a reminder.")
def schedule_add(task, at, daily, agent_task):
    from comrade.scheduler import Scheduler
    job_id = Scheduler().add(task, at, daily, "task" if agent_task else "reminder")
    console.print(f"Scheduled job {job_id}. Keep comrade schedule run active.")


@schedule.command("list")
def schedule_list():
    from datetime import datetime
    from comrade.scheduler import Scheduler
    for jid, task, due, repeat, kind in Scheduler().list():
        console.print(f"{jid}: {datetime.fromtimestamp(due):%Y-%m-%d %H:%M} | {kind} | {task} | daily={bool(repeat)}")


@schedule.command("cancel")
@click.argument("job_id", type=int)
def schedule_cancel(job_id):
    from comrade.scheduler import Scheduler
    console.print("Canceled" if Scheduler().cancel(job_id) else "Job not found")


@schedule.command("history")
def schedule_history():
    """List run timestamps and the last recorded step."""
    from comrade.scheduler import Scheduler
    for job, due, state, step in Scheduler().runs():
        click.echo(f"{job} {due} {state} {step}")


@schedule.command("resolve")
@click.argument("job", type=int)
@click.argument("due", type=float)
@click.confirmation_option(prompt="Have you checked the outcome and stopped any active worker? This will not replay the run.")
def schedule_resolve(job, due):
    from comrade.scheduler import Scheduler
    if not Scheduler().resolve(job,due):
        raise click.ClickException("No pending run found.")


@schedule.command("run")
@click.option("--once", is_flag=True, help="Process due jobs and exit.")
def schedule_run(once):
    import time
    from comrade.scheduler import Scheduler
    from comrade.core.config import load_config
    from comrade.runtime import Session
    scheduler = Scheduler()
    console.print("Scheduler active. Ctrl+C to stop. External actions require approval.")
    try:
        while True:
            for jid, task, due, _, kind in scheduler.claim_due():
                click.echo(f"Due job {jid}: {task}")
                if kind == "reminder":
                    scheduler.checkpoint(jid,due,"displayed","completed")
                    continue
                def approve(prompt):
                    if not sys.stdin.isatty() or not click.confirm(prompt):
                        raise PermissionError("Approval needed. Review the job before rescheduling.")
                    return True
                def event(name, **data):
                    if name == "tool_activity":
                        scheduler.checkpoint(jid,due,"started "+data["tool"])
                    elif name == "new_message":
                        click.echo(data["content"])
                session = None
                try:
                    session = Session(load_config(), event, approve)
                    from comrade.control import Turn, current
                    token = current.set(Turn())
                    try:
                        ok = session.turn(task)
                    finally:
                        current.reset(token)
                    if ok:
                        scheduler.checkpoint(jid,due,"finished","completed")
                    else:
                        scheduler.checkpoint(jid,due,"incomplete","review")
                except Exception as exc:
                    scheduler.checkpoint(jid,due,type(exc).__name__,"review")
                    click.echo(f"Job {jid} requires review: {exc}")
                finally:
                    if session:
                        session.close()
            if once:
                break
            time.sleep(10)
    except KeyboardInterrupt:
        console.print("Scheduler stopped.")


if __name__ == "__main__":
    main()