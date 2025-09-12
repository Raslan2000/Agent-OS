"""Configuration settings for the ADK A2A Host/GSuite/Notion integration."""

import os
from typing import Final
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# API Keys
GOOGLE_API_KEY: Final[str] = os.getenv("GOOGLE_API_KEY", "")
NOTION_API_KEY: Final[str] = os.getenv("NOTION_API_KEY", "")

# A2A Service URLs (defaults match your servers)
HOST_AGENT_A2A_URL: Final[str]   = os.getenv("HOST_AGENT_A2A_URL",   "http://127.0.0.1:8001")
GSUITE_AGENT_A2A_URL: Final[str] = os.getenv("GSUITE_AGENT_A2A_URL", "http://127.0.0.1:8002")
NOTION_AGENT_A2A_URL: Final[str] = os.getenv("NOTION_AGENT_A2A_URL", "http://127.0.0.1:8003")

# MCP Server Configurations
NOTION_MCP_PORT: Final[int] = int(os.getenv("NOTION_MCP_PORT", "50051"))
GSUITE_MCP_PORT: Final[int] = int(os.getenv("GSUITE_MCP_PORT", "50052"))

# MCP Server References (for ADK MCPToolset)
NOTION_MCP_REFERENCE: Final[str] = "notionApi"
GSUITE_MCP_REFERENCE: Final[str] = "gsuiteApi"

# ADK model (match what Agent uses)
ADK_MODEL: Final[str] = os.getenv("ADK_MODEL", "gemini/gemini-2.0-flash")
