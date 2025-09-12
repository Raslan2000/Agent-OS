"""
Streamlit UI for the Host Agent using embedded ADK Runner pattern.

This UI runs the Host Agent locally (embedded runner) so you can chat with it.
It can read Gmail/Calendar and, ONLY IF YOU ASK, write summaries to Notion.
"""

import os
import sys
import asyncio
import traceback
import uuid
from typing import Any, Dict, List

# Make project imports work when running directly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import streamlit as st
from google.adk.sessions import InMemorySessionService
from google.adk.runners import Runner
from google.adk.artifacts import InMemoryArtifactService
from google.adk.memory.in_memory_memory_service import InMemoryMemoryService
from google.genai import types

from host_agent.agent import create_host_agent

APP_NAME = "host_agent_ui"
USER_ID = "streamlit_user"


# --- Runner (cached) ---
@st.cache_resource
def get_adk_runner() -> Runner:
    """Create a single Runner per Streamlit session."""
    st.write("🔧 Initializing Host Agent…")
    session_service = InMemorySessionService()
    host_agent = create_host_agent()
    return Runner(
        agent=host_agent,
        app_name=APP_NAME,
        session_service=session_service,
        artifact_service=InMemoryArtifactService(),
        memory_service=InMemoryMemoryService(),
    )


# --- Agent call ---
async def run_agent_logic(prompt: str, session_id: str) -> Dict[str, Any]:
    """Send a user prompt to the Host Agent and stream events."""
    try:
        runner = get_adk_runner()

        # Ensure a persistent ADK session exists for this Streamlit session
        if "adk_session_initialized" not in st.session_state:
            try:
                await runner.session_service.create_session(
                    app_name=APP_NAME,
                    user_id=USER_ID,
                    session_id=session_id,
                    state={},  # keep parity with your A2A runners
                )
            except Exception:
                pass
            st.session_state.adk_session_initialized = True

        tool_calls: List[Dict[str, Any]] = []
        tool_responses: List[Dict[str, Any]] = []
        final_response = ""

        async for event in runner.run_async(
            user_id=USER_ID,
            session_id=session_id,
            new_message=types.Content(role="user", parts=[types.Part(text=prompt)]),
        ):
            # Capture tool calls/responses if present
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.function_call:
                        tool_calls.append(
                            {
                                "name": part.function_call.name,
                                "args": part.function_call.args,
                            }
                        )
                    elif part.function_response:
                        tool_responses.append(
                            {
                                "name": part.function_response.name,
                                "response": part.function_response.response,
                            }
                        )

            # Final response
            if event.is_final_response():
                if event.content and event.content.parts:
                    final_response = "".join(
                        [p.text for p in event.content.parts if p.text]
                    )
                elif event.actions and event.actions.escalate:
                    final_response = (
                        f"Agent escalated: {event.error_message or 'No message.'}"
                    )
                break

        return {
            "final_response": final_response,
            "tool_calls": tool_calls,
            "tool_responses": tool_responses,
            "success": True,
        }

    except Exception as e:
        st.error(f"Error running agent: {str(e)}")
        traceback.print_exc()
        return {
            "final_response": f"An error occurred: {str(e)}",
            "tool_calls": [],
            "tool_responses": [],
            "success": False,
        }


# --- UI helpers ---
def initialize_session_state():
    if "session_id" not in st.session_state:
        st.session_state.session_id = f"session-{uuid.uuid4()}"
    if "conversation_history" not in st.session_state:
        st.session_state.conversation_history = []


def display_tool_calls(tool_calls: List[Dict[str, Any]]):
    if tool_calls:
        with st.expander(f"🛠️ Tool Calls ({len(tool_calls)})", expanded=False):
            for call in tool_calls:
                st.code(
                    f"Tool: {call['name']}\nArguments: {call['args']}",
                    language="python",
                )


def display_tool_responses(tool_responses: List[Dict[str, Any]]):
    if tool_responses:
        with st.expander(f"⚡ Tool Responses ({len(tool_responses)})", expanded=False):
            for resp in tool_responses:
                st.write(f"**{resp['name']}**")
                if isinstance(resp["response"], dict):
                    st.json(resp["response"])
                else:
                    st.text(str(resp["response"]))


# --- App ---
def main():
    st.set_page_config(page_title="Host Agent Assistant", page_icon="🤖", layout="wide")

    # Ensure runner is created once
    get_adk_runner()

    # Session state
    initialize_session_state()

    # Header
    st.title("🤖 Host Agent Assistant")
    st.markdown(
        "Ask about **Gmail** and **Calendar**, and I can summarize your day. "
        "I will **only write to Notion if you explicitly ask** (e.g., “save to Notion”)."
    )

    # Sidebar
    with st.sidebar:
        st.header("Session")
        st.text(f"ID: {st.session_state.session_id[:13]}…")
        st.info("🧠 Context persists during this session.")
        if st.button("🔄 New Session"):
            st.session_state.clear()
            st.rerun()

    # History
    for m in st.session_state.conversation_history:
        with st.chat_message(m["role"]):
            st.write(m["content"])
            if "tool_calls" in m:
                display_tool_calls(m["tool_calls"])
            if "tool_responses" in m:
                display_tool_responses(m["tool_responses"])

    # Input
    if prompt := st.chat_input("e.g., What’s on my plate today?"):
        st.session_state.conversation_history.append({"role": "user", "content": prompt})

        with st.chat_message("user"):
            st.write(prompt)

        with st.chat_message("assistant"):
            with st.spinner("🤔 Working…"):
                result = asyncio.run(
                    run_agent_logic(prompt, st.session_state.session_id)
                )

            if result["final_response"]:
                st.write(result["final_response"])
            display_tool_calls(result["tool_calls"])
            display_tool_responses(result["tool_responses"])

            st.session_state.conversation_history.append(
                {
                    "role": "assistant",
                    "content": result["final_response"],
                    "tool_calls": result["tool_calls"],
                    "tool_responses": result["tool_responses"],
                }
            )


if __name__ == "__main__":
    main()
