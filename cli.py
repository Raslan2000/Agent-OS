# cli.py
"""
AgentOS - Your AI Personal Assistant

Plan your day, manage emails, and sync with Notion using AI agents.
Commands:
  - config : Show current configuration
  - plan   : Generate a plan / ask a question (delegates to Host agent)
  - status : Check AgentOS system status (host/gsuite/notion)

Requires environment variables (with sensible defaults):
  HOST_AGENT_A2A_URL   (default: http://127.0.0.1:8001)
  GSUITE_AGENT_A2A_URL (default: http://127.0.0.1:8002)
  NOTION_AGENT_A2A_URL (default: http://127.0.0.1:8003)
"""

from __future__ import annotations

import asyncio
import json
import os
from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx
import typer
from a2a.client import A2AClient
from a2a.types import GetTaskRequest, MessageSendParams, SendMessageRequest, TaskQueryParams
from importlib.metadata import PackageNotFoundError, version
from rich import print
from rich.table import Table

# -----------------------------------------------------------------------------
# App + Version
# -----------------------------------------------------------------------------
app = typer.Typer(
    help="AgentOS - Your AI Personal Assistant\n\nPlan your day, manage emails, and sync with Notion using AI agents.",
    add_completion=False,
)

try:
    __version__ = version("agent-os")
except PackageNotFoundError:
    __version__ = "0.1.0"


# -----------------------------------------------------------------------------
# Config helpers
# -----------------------------------------------------------------------------
TZ = "America/New_York"
HOST_URL = os.getenv("HOST_AGENT_A2A_URL", "http://127.0.0.1:8001")
GSUITE_URL = os.getenv("GSUITE_AGENT_A2A_URL", "http://127.0.0.1:8002")
NOTION_URL = os.getenv("NOTION_AGENT_A2A_URL", "http://127.0.0.1:8003")


def _now_date_iso_ny() -> str:
    return datetime.now(ZoneInfo(TZ)).date().isoformat()


def _extract(obj, *path, default=None):
    """Safely walk attributes/keys across mixed pydantic/dict responses."""
    cur = obj
    for key in path:
        if cur is None:
            return default
        if isinstance(cur, dict):
            cur = cur.get(key)
        else:
            cur = getattr(cur, key, None)
    return cur if cur is not None else default


def _collect_texts_from_artifacts(result) -> list[str]:
    texts: list[str] = []
    artifacts = _extract(result, "artifacts", default=[]) or []
    for art in artifacts:
        parts = art.get("parts") if isinstance(art, dict) else None
        if isinstance(parts, list):
            for p in parts:
                if isinstance(p, dict) and p.get("text"):
                    texts.append(p["text"])
    return texts

def _a2a_result(resp):
    """Return the 'result' payload from A2A responses, regardless of shape."""
    # direct attr
    r = getattr(resp, "result", None)
    if r is not None:
        return r
    # pydantic RootModel
    root = getattr(resp, "root", None)
    if isinstance(root, dict) and "result" in root:
        return root["result"]
    # plain dict
    if isinstance(resp, dict):
        return resp.get("result")
    # last resort: serialize -> parse
    try:
        j = json.loads(resp.model_dump_json(exclude_none=True))  # type: ignore[attr-defined]
        return j.get("result")
    except Exception:
        return None

def _a2a_state(get_resp):
    """Return (result, state) from get_task responses, across shapes."""
    res = _a2a_result(get_resp)
    status = getattr(res, "status", None) or (isinstance(res, dict) and res.get("status"))
    state = getattr(status, "state", None) if status else None
    if state is None and isinstance(status, dict):
        state = status.get("state")
    return res, state



# -----------------------------------------------------------------------------
# Commands
# -----------------------------------------------------------------------------
@app.command()
def config():
    """Show current configuration."""
    table = Table(title="AgentOS Configuration")
    table.add_column("Setting", style="cyan", no_wrap=True)
    table.add_column("Value", style="white")

    table.add_row("Version", __version__)
    table.add_row("Timezone", TZ)
    table.add_row("HOST_AGENT_A2A_URL", HOST_URL)
    table.add_row("GSUITE_AGENT_A2A_URL", GSUITE_URL)
    table.add_row("NOTION_AGENT_A2A_URL", NOTION_URL)
    print(table)


@app.command()
def status():
    """Check AgentOS system status (host/gsuite/notion)."""

    async def check(url: str):
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                r = await client.get(f"{url}/.well-known/agent.json")
                if r.status_code != 200:
                    return (url, False, f"HTTP {r.status_code}")
                data = r.json()
                name = data.get("name", "Unknown")
                version = data.get("version", "n/a")
                return (url, True, f"{name} v{version}")
        except Exception as e:
            return (url, False, str(e))

    async def run():
        results = await asyncio.gather(
            check(HOST_URL),
            check(GSUITE_URL),
            check(NOTION_URL),
            return_exceptions=False,
        )
        table = Table(title="AgentOS Status")
        table.add_column("Service URL", style="cyan")
        table.add_column("OK?", style="white")
        table.add_column("Details", style="white")
        for url, ok, details in results:
            table.add_row(url, "✅" if ok else "❌", details)
        print(table)

    asyncio.run(run())


@app.command()
def plan():
    """Generate a daily plan / ask the Host a question (delegates to agents)."""
    default_prompt = "Plan my day and write my standup. Save to Notion."
    q = input(f"Enter your query ({default_prompt}): ").strip() or default_prompt

    async def run_plan():
        async with httpx.AsyncClient(timeout=90.0) as httpx_client:
            # Connect via Agent Card URL
            client = await A2AClient.get_client_from_agent_card_url(httpx_client, HOST_URL)

            # 1) Send the user's query (messageId is REQUIRED)
            send_req = SendMessageRequest(
                id=str(uuid4()),
                params=MessageSendParams(
                    message={
                        "role": "user",
                        "messageId": uuid4().hex,
                        "parts": [{"text": q}],
                    }
                ),
            )
            send_resp = await client.send_message(send_req)

            # Extract result block regardless of response shape
            result = _a2a_result(send_resp)
            if not result:
                print("Host request failed: empty send_message result")
                try:
                    dump = send_resp.model_dump_json(exclude_none=True)  # type: ignore[attr-defined]
                except Exception:
                    dump = str(send_resp)
                print(dump)
                return

            # Print any immediate agent text (e.g., clarifying questions)
            parts = _extract(result, "parts", default=[])
            if isinstance(parts, list):
                for p in parts:
                    if isinstance(p, dict) and p.get("text"):
                        print(p["text"].strip())

            task_id = _extract(result, "taskId")
            context_id = _extract(result, "contextId")

            # 2) Auto-inject today's date in America/New_York (once), if we have a context
            if context_id:
                followup = f"Context: Today is {_now_date_iso_ny()} in {TZ}. Please treat this as 'today' and continue."
                follow_req = SendMessageRequest(
                    id=str(uuid4()),
                    params=MessageSendParams(
                        message={
                            "role": "user",
                            "contextId": context_id,
                            "messageId": uuid4().hex,
                            "parts": [{"text": followup}],
                        }
                    ),
                )
                await client.send_message(follow_req)

            if not task_id:
                print("[yellow]No taskId returned by host; nothing to poll.[/yellow]")
                return

            # 3) Poll for completion and print text artifacts
            for _ in range(30):
                get_req = GetTaskRequest(id=str(uuid4()), params=TaskQueryParams(id=task_id))
                get_resp = await client.get_task(get_req)

                res, state = _a2a_state(get_resp)

                if state in ("completed", "failed"):
                    texts = _collect_texts_from_artifacts(res)
                    if texts:
                        print("\n".join(t.strip() for t in texts if t.strip()))
                    else:
                        try:
                            print(res.model_dump_json(exclude_none=True))  # type: ignore[attr-defined]
                        except Exception:
                            print(json.dumps(res if isinstance(res, dict) else {}, indent=2))
                    return
                await asyncio.sleep(2.0)

            print("[red]Timed out waiting for task completion[/red]")

    asyncio.run(run_plan())


# -----------------------------------------------------------------------------
# Entry
# -----------------------------------------------------------------------------
@app.callback()
def main(
    version_: bool = typer.Option(False, "--version", help="Show the version and exit.")
):
    if version_:
        print(__version__)
        raise typer.Exit()


if __name__ == "__main__":
    app()
