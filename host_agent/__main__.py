"""Host Agent A2A Service Entry Point."""

import logging
import os

import click
import uvicorn
from dotenv import load_dotenv

# A2A imports
from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentSkill

# ADK imports
from google.adk.artifacts import InMemoryArtifactService
from google.adk.memory.in_memory_memory_service import InMemoryMemoryService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

# Local Host Agent
from host_agent.agent import create_host_agent
from host_agent.agent_executor import HostADKAgentExecutor

# Load env vars
load_dotenv()

# Logging setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@click.command()
@click.option(
    "--host",
    default=os.getenv("A2A_HOST_HOST", "0.0.0.0"),
    show_default=True,
    help="Host for the Host agent server.",
)
@click.option(
    "--port",
    default=int(os.getenv("A2A_HOST_PORT", 8001)),
    show_default=True,
    type=int,
    help="Port for the Host agent server.",
)
def main(host: str, port: int) -> None:
    """Run the Host ADK Agent as an A2A service."""

    if not os.getenv("GOOGLE_API_KEY"):
        logger.warning("⚠️ GOOGLE_API_KEY not set — Host agent may fail to initialize.")

    # Define Host AgentCard
    orchestration_skill = AgentSkill(
        id="orchestrate_workflows",
        name="Orchestrate Multi-Agent Workflows",
        description="Coordinates GSuite (Gmail + Calendar) and Notion agents via A2A.",
        tags=["orchestration", "workflow", "multi-agent"],
        examples=[
            "Summarize unread emails and save to Notion",
            "Get today’s meetings and log them",
            "Plan my day with emails and calendar events",
        ],
    )

    agent_card = AgentCard(
        name="Host Agent Orchestrator",
        description="Master agent that orchestrates GSuite and Notion child agents using A2A.",
        url=f"http://{host}:{port}/",
        version="1.0.0",
        defaultInputModes=["text"],
        defaultOutputModes=["text"],
        capabilities=AgentCapabilities(streaming=False, pushNotifications=False),
        skills=[orchestration_skill],
    )

    try:
        adk_agent = create_host_agent()
        runner = Runner(
            app_name=agent_card.name,
            agent=adk_agent,
            artifact_service=InMemoryArtifactService(),
            session_service=InMemorySessionService(),
            memory_service=InMemoryMemoryService(),
        )

        agent_executor = HostADKAgentExecutor(
            agent=adk_agent, agent_card=agent_card, runner=runner
        )
    except Exception as e:
        logger.error(f"❌ Failed to initialize Host Agent: {e}", exc_info=True)
        return

    # A2A setup
    request_handler = DefaultRequestHandler(
        agent_executor=agent_executor, task_store=InMemoryTaskStore()
    )
    a2a_app = A2AStarletteApplication(agent_card=agent_card, http_handler=request_handler)

    # Logs
    logger.info(f"🌟 Starting Host Agent A2A Server at http://{host}:{port}")
    logger.info(f"Agent Name: {agent_card.name}, Version: {agent_card.version}")
    for skill in agent_card.skills or []:
        logger.info(f"  Skill: {skill.name} (ID: {skill.id}, Tags: {skill.tags})")

    # Run Uvicorn
    uvicorn.run(a2a_app.build(), host=host, port=port)


if __name__ == "__main__":
    main()
