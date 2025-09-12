"""GSuite Agent A2A Service Entry Point."""

import logging
import os

import click
import uvicorn
from dotenv import load_dotenv

# A2A server imports
from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentSkill

# ADK imports
from google.adk.artifacts import InMemoryArtifactService
from google.adk.memory.in_memory_memory_service import InMemoryMemoryService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

# Local agent + executor
from gsuite_agent.agent import create_workspace_agent
from gsuite_agent.agent_executor import GSuiteADKAgentExecutor

# Load environment variables from .env
load_dotenv()

# Basic logging configuration
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@click.command()
@click.option(
    "--host",
    "host",
    default=os.getenv("A2A_GSUITE_HOST", "localhost"),
    show_default=True,
    help="Host for the GSuite agent server.",
)
@click.option(
    "--port",
    "port",
    default=int(os.getenv("A2A_GSUITE_PORT", 8002)),
    show_default=True,
    type=int,
    help="Port for the GSuite agent server.",
)
def main(host: str, port: int) -> None:
    """Runs the GSuite ADK Agent as an A2A service."""

    # Check for required API key
    if not os.getenv("GOOGLE_API_KEY"):
        logger.warning(
            "GOOGLE_API_KEY environment variable not set. "
            "The GSuite agent may fail to authenticate with Gmail/Calendar."
        )

    # Define AgentCard for GSuite
    gsuite_skill = AgentSkill(
        id="gsuite_assistant",
        name="Google Workspace Personal Assistant",
        description="Reads Gmail and Google Calendar, summarizes, and highlights important items.",
        tags=["gsuite", "gmail", "calendar", "email", "schedule"],
        examples=[
            "Summarize unread emails",
            "Get today’s calendar events",
            "Find emails from my manager",
            "What’s on my plate today?",
        ],
    )

    agent_card = AgentCard(
        name="GSuite Assistant Agent",
        description="Provides Gmail + Calendar assistance via A2A.",
        url=f"http://{host}:{port}/",
        version="1.0.0",
        defaultInputModes=["text"],
        defaultOutputModes=["text"],
        capabilities=AgentCapabilities(streaming=False, pushNotifications=False),
        skills=[gsuite_skill],
    )

    try:
        # Create the actual ADK Agent
        adk_agent = create_workspace_agent()

        # Initialize the ADK Runner
        runner = Runner(
            app_name=agent_card.name,
            agent=adk_agent,
            artifact_service=InMemoryArtifactService(),
            session_service=InMemorySessionService(),
            memory_service=InMemoryMemoryService(),
        )

        # Instantiate the AgentExecutor with the runner
        agent_executor = GSuiteADKAgentExecutor(
            agent=adk_agent, agent_card=agent_card, runner=runner
        )

    except Exception as e:
        logger.error(f"❌ Failed to initialize GSuite Agent components: {e}", exc_info=True)
        return

    # Set up the A2A request handler
    request_handler = DefaultRequestHandler(
        agent_executor=agent_executor, task_store=InMemoryTaskStore()
    )

    # Create the A2A Starlette application
    a2a_app = A2AStarletteApplication(
        agent_card=agent_card, http_handler=request_handler
    )

    logger.info(f"🚀 Starting GSuite Agent server on http://{host}:{port}")
    logger.info(f"Agent Name: {agent_card.name}, Version: {agent_card.version}")
    for skill in agent_card.skills or []:
        logger.info(f"  Skill: {skill.name} (ID: {skill.id}, Tags: {skill.tags})")

    # Run the Uvicorn server
    uvicorn.run(a2a_app.build(), host=host, port=port)


if __name__ == "__main__":
    main()
