import os
import json
from pathlib import Path
from google.adk.agents.llm_agent import Agent
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset, StdioServerParameters
from google.adk.models.lite_llm import LiteLlm
from gsuite_agent.prompt import GSUITE_PROMPT  # keep your prompt import, now GSuite-tailored
from utils.generate_google_oauth import main as generate_google_oauth
from utils.custom_adk_patches import CustomMCPToolset
import sys

# Resolve project root = directory where this script lives
PROJECT_ROOT = Path(__file__).resolve().parent.parent  # adjust if script is nested

GAUTH_FILE = os.getenv("GAUTH_FILE", str(PROJECT_ROOT / ".gauth.json"))
CAL_TOKEN_PATH = os.getenv("CAL_TOKEN_PATH", str(PROJECT_ROOT / "credentials" / "gmail.credentials.json"))
ACCOUNTS_FILE = os.getenv("ACCOUNTS_FILE", str(PROJECT_ROOT / ".accounts.json"))
CREDENTIALS_DIR = os.getenv("CREDENTIALS_DIR", str(PROJECT_ROOT / "credentials"))
if not CREDENTIALS_DIR:
    os.makedirs(CREDENTIALS_DIR, exist_ok=True)
    generate_google_oauth()


def create_workspace_agent() -> Agent:
    return Agent(
        name="workspace_pa_mcp",
        model="gemini-2.0-flash",
        description="Personal assistant for Gmail + Google Calendar via MCP (reads mail, checks schedule, prioritizes).",
        instruction=GSUITE_PROMPT,
        tools=[
            # Gmail (auto-auth server)
            CustomMCPToolset(
                connection_params=StdioServerParameters(
                    command="npx",
                    args=["-y", "@gongrzhe/server-gmail-autoauth-mcp"],
                    # no env needed: server uses ~/.gmail-mcp/{gcp-oauth.keys.json,credentials.json}
                )
            ),
            # Google Calendar
            CustomMCPToolset(
                connection_params=StdioServerParameters(
                    command="npx",
                    args=["-y", "@cocal/google-calendar-mcp"],
                    env={
                        "GOOGLE_OAUTH_CREDENTIALS": GAUTH_FILE,
                        # optional but handy to keep tokens in your repo:
                        "GOOGLE_CALENDAR_MCP_TOKEN_PATH": CAL_TOKEN_PATH,
                    },
                )
            ),
        ],
    )

root_agent = create_workspace_agent()
