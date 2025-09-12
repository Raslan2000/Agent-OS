#!/usr/bin/env python3
"""Multi-Agent Startup Script (Host + GSuite + Notion).

This script starts, manages, and monitors the A2A services used in this project.

USAGE
- Start all agents (Host, GSuite, Notion):
  $ python start_agents.py

- Start only child agents (GSuite, Notion) without Host:
  $ python start_agents.py --no-with-host

FEATURES
- Click-based CLI
- Loads .env
- Optional env checks (NOTION_API_KEY)
- Starts each agent in its own subprocess; logs to ./logs/
- Health-checks via /.well-known/agent.json
- Graceful shutdown on Ctrl+C
"""

import asyncio
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import click
import httpx
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# --- Agent Configurations ---
AGENT_CONFIGS: Dict[str, Dict[str, Any]] = {
    # GSuite (Gmail + Calendar) Agent
    "gsuite": {
        "module": "gsuite_agent",
        "port": int(os.getenv("A2A_GSUITE_PORT", "8002")),
        "host": os.getenv("A2A_GSUITE_HOST", "localhost"),
        "env_var": None,  # OAuth is handled at runtime; no API key needed here
    },
    # Notion Agent
    "notion": {
        "module": "notion_agent",
        "port": int(os.getenv("A2A_NOTION_PORT", "8003")),
        "host": os.getenv("A2A_NOTION_HOST", "localhost"),
        "env_var": "NOTION_API_KEY",
    },
    # Host Orchestrator
    "host": {
        "module": "host_agent",
        "port": int(os.getenv("A2A_HOST_PORT", "8001")),
        "host": os.getenv("A2A_HOST_HOST", "localhost"),
        # The Host warns about GOOGLE_API_KEY itself; keep this optional here.
        "env_var": None,
    },
}


def check_env_vars(agents_to_start: List[str]) -> None:
    """Check for required environment variables before starting agents."""
    for agent_name in agents_to_start:
        config = AGENT_CONFIGS[agent_name]
        env_var = config.get("env_var")
        if env_var and not os.getenv(env_var):
            raise click.UsageError(
                f"Missing environment variable: {env_var} is required for '{agent_name}' agent. "
                "Please set it in your .env file."
            )
    print("✅ Environment check passed.")


async def wait_for_service(agent_name: str, url: str, timeout: int = 30) -> bool:
    """Wait for an agent's A2A service to be ready."""
    start_time = time.time()
    print(f"⏳ Waiting for {agent_name} at {url} ...")
    while time.time() - start_time < timeout:
        try:
            async with httpx.AsyncClient(timeout=2.5) as client:
                resp = await client.get(url)
                if resp.status_code == 200:
                    print(f"✅ {agent_name.title()} agent is ready!")
                    return True
        except (httpx.ConnectError, httpx.TimeoutException):
            await asyncio.sleep(1)
    print(f"❌ {agent_name.title()} agent failed to start within {timeout}s.")
    return False


def ensure_logs_directory() -> Path:
    """Ensure the logs directory exists and return its path."""
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    return logs_dir


@click.command()
@click.option(
    "--with-host/--no-with-host",
    default=True,
    help="Start the host agent in addition to child agents. Default is --with-host.",
)
def main(with_host: bool) -> None:
    """Starts and manages the A2A agent services."""
    agents_to_start = ["gsuite", "notion"]
    if with_host:
        agents_to_start.append("host")

    logs_dir = ensure_logs_directory()
    print(f"📁 Agent logs will be saved to: {logs_dir.absolute()}")

    try:
        check_env_vars(agents_to_start)
    except click.UsageError as e:
        click.echo(f"Error: {e}")
        sys.exit(1)

    processes: Dict[str, subprocess.Popen] = {}

    try:
        # Start requested agents
        for agent_name in agents_to_start:
            cfg = AGENT_CONFIGS[agent_name]
            cmd = [
                sys.executable, "-m", cfg["module"],
                "--host", cfg["host"],
                "--port", str(cfg["port"]),
            ]

            print(f"🚀 Starting {agent_name} with: {' '.join(cmd)}")

            stdout_log = logs_dir / f"{agent_name}_agent_stdout.log"
            stderr_log = logs_dir / f"{agent_name}_agent_stderr.log"
            print(f"   📋 Logs: {stdout_log}  |  {stderr_log}")

            # Launch process and redirect stdout/stderr to files
            # (File handles can be closed here; child keeps the FDs.)
            with open(stdout_log, "w") as out_f, open(stderr_log, "w") as err_f:
                proc = subprocess.Popen(
                    cmd,
                    stdout=out_f,
                    stderr=err_f,
                    text=True,
                )
            processes[agent_name] = proc

        # Wait for all .well-known/agent.json endpoints
        async def wait_for_all():
            tasks = []
            for agent_name in agents_to_start:
                cfg = AGENT_CONFIGS[agent_name]
                url = f"http://{cfg['host']}:{cfg['port']}/.well-known/agent.json"
                tasks.append(wait_for_service(agent_name, url))
            results = await asyncio.gather(*tasks)
            if not all(results):
                raise RuntimeError("One or more agents failed to start. Shutting down.")

        asyncio.run(wait_for_all())

        print("\n🎉 All agents are running. Press Ctrl+C to stop.")
        # Keep alive
        while True:
            time.sleep(1)

    except (KeyboardInterrupt, RuntimeError) as e:
        if isinstance(e, RuntimeError):
            print(f"\nError: {e}")
        print("\n🛑 Shutting down all agents...")

    finally:
        for agent_name, proc in processes.items():
            if proc.poll() is None:
                print(f"   Terminating {agent_name} (PID {proc.pid})...")
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    print(f"   {agent_name} did not terminate gracefully, killing.")
                    proc.kill()
        print("✅ All agent processes terminated.")


if __name__ == "__main__":
    main()
