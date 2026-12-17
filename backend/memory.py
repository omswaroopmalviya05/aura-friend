import uuid
from datetime import datetime, timezone
import streamlit as st
from backend.prompts import build_system_prompt

MAX_HISTORY_TURNS = 20  # Keeps last 20 messages for low latency


def init_session_state() -> None:
    """Initializes default session keys in Streamlit state."""
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    if "onboarded" not in st.session_state:
        st.session_state.onboarded = False
    if "user_name" not in st.session_state:
        st.session_state.user_name = ""
    if "user_age" not in st.session_state:
        st.session_state.user_age = 21
    if "active_mode" not in st.session_state:
        st.session_state.active_mode = "text"
    if "messages" not in st.session_state:
        st.session_state.messages = []


def start_user_session(name: str, age: int, initial_mode: str) -> None:
    """Saves onboarding profile and resets conversation state."""
    st.session_state.session_id = str(uuid.uuid4())
    st.session_state.user_name = name.strip()
    st.session_state.user_age = int(age)
    st.session_state.active_mode = initial_mode
    st.session_state.messages = []
    st.session_state.onboarded = True


def add_message(role: str, content: str, modality: str) -> None:
    """Appends a message to unified cross-modal history."""
    st.session_state.messages.append(
        {
            "role": role,
            "content": content,
            "modality": modality,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


def get_llm_context() -> list[dict[str, str]]:
    """Builds the Groq-compatible messages array with dynamic system prompt + sliding window."""
    system_prompt = build_system_prompt(
        name=st.session_state.user_name,
        age=st.session_state.user_age,
        mode=st.session_state.active_mode,
    )
    recent_messages = st.session_state.messages[-MAX_HISTORY_TURNS:]
    formatted = [{"role": "system", "content": system_prompt}]
    for msg in recent_messages:
        formatted.append({"role": msg["role"], "content": msg["content"]})
    return formatted