import os
from dotenv import load_dotenv
import streamlit as st
from backend.llm_service import (
    generate_avatar_video,
    generate_tts_audio,
    stream_chat_completion,
    transcribe_audio_bytes,
)
from backend.memory import (
    add_message,
    get_llm_context,
    init_session_state,
    start_user_session,
)

load_dotenv()

st.set_page_config(
    page_title="Aura — Real-Time Multimodal AI Companion",
    page_icon="✨",
    layout="centered",
)

init_session_state()


def render_onboarding() -> None:
    """Steps 1–3: Name, Age, and Initial Mode Selection."""
    st.title("✨ Meet Aura (May)")
    st.caption("Real-time multimodal conversational companion — Text & Live Face-to-Face Call")

    with st.form("onboarding_form"):
        name = st.text_input("1. What is your name?", max_chars=30, placeholder="Enter your name...")
        age = st.number_input("2. How old are you?", min_value=18, max_value=100, value=21, step=1)
        mode_choice = st.radio(
            "3. How would you like to connect first?",
            options=["text", "video"],
            format_func=lambda m: "💬 Text Chat" if m == "text" else "📹 Video Call",
            horizontal=True,
        )
        submitted = st.form_submit_button("Start Talking →", use_container_width=True)

        if submitted:
            if not name.strip():
                st.error("Please enter your name to begin.")
            else:
                start_user_session(name=name, age=age, initial_mode=mode_choice)
                st.rerun()


def render_top_bar() -> None:
    """Header with user info, cross-modal switcher, and reset button."""
    col1, col2, col3 = st.columns([2, 2, 1])
    with col1:
        st.markdown(f"**May** • Chatting with **{st.session_state.user_name}**")
        st.caption(f"Session: `{st.session_state.session_id[:8]}`")

    with col2:
        new_mode = st.segmented_control(
            "Mode",
            options=["text", "video"],
            default=st.session_state.active_mode,
            format_func=lambda m: "💬 Text" if m == "text" else "📹 Video Call",
            label_visibility="collapsed",
        )
        if new_mode and new_mode != st.session_state.active_mode:
            st.session_state.active_mode = new_mode
            st.rerun()

    with col3:
        if st.button("Reset", use_container_width=True):
            st.session_state.onboarded = False
            st.session_state.messages = []
            st.session_state.pop("last_audio_hash", None)
            st.rerun()

    st.divider()


def render_text_mode() -> None:
    """Step 4A: Streaming Text Chat sharing unified session memory."""
    if not st.session_state.messages:
        greeting = f"Hey {st.session_state.user_name}! Good to meet you 😊 How's your day going so far?"
        add_message("assistant", greeting, modality="text")

    for msg in st.session_state.messages:
        badge = "📹" if msg["modality"] == "video" else "💬"
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            st.caption(f"{badge} {msg['modality']} mode")

    if prompt := st.chat_input(f"Message May as {st.session_state.user_name}..."):
        add_message("user", prompt, modality="text")
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            context = get_llm_context()
            full_reply = st.write_stream(stream_chat_completion(context))
        add_message("assistant", str(full_reply), modality="text")


def render_video_mode() -> None:
    """Step 4B: Live Call Interface with Simli Lip-Synced Video Replies."""
    st.subheader("📹 Live Call with May")

    # Proactive first-turn greeting on call start
    if not st.session_state.messages:
        greeting = f"Hey {st.session_state.user_name}! Good to see you—how is your day going?"
        add_message("assistant", greeting, modality="video")
        st.info(f"**May:** {greeting}")
        with st.spinner("Rendering May's greeting video..."):
            try:
                video_path = generate_avatar_video(greeting)
                st.video(video_path, autoplay=True)
            except Exception as e:
                st.warning(f"Simli video skipped ({e}). Playing voice instead:")
                try:
                    greeting_audio = generate_tts_audio(greeting)
                    st.audio(greeting_audio, format="audio/mp3", autoplay=True)
                except Exception as tts_err:
                    st.error(f"Audio playback error: {tts_err}")

    st.markdown("### 🎙️ Speak to May")
    audio_val = st.audio_input("Record your voice message (auto-sends when you stop recording)")

    if audio_val is not None:
        audio_bytes = audio_val.getvalue()
        audio_hash = hash(audio_bytes)
        if st.session_state.get("last_audio_hash") != audio_hash:
            st.session_state.last_audio_hash = audio_hash

            with st.spinner("Listening & thinking..."):
                user_text = transcribe_audio_bytes(audio_bytes)

            if user_text:
                add_message("user", user_text, modality="video")
                st.chat_message("user").markdown(f"🎙️ {user_text}")

                context = get_llm_context()
                reply_text = "".join(stream_chat_completion(context))
                add_message("assistant", reply_text, modality="video")

                st.chat_message("assistant").markdown(f"🔊 {reply_text}")
                with st.spinner("Rendering May's lip-synced video..."):
                    try:
                        video_path = generate_avatar_video(reply_text)
                        st.video(video_path, autoplay=True)
                    except Exception as e:
                        st.error(f"Simli video error: {e}")
                        reply_audio = generate_tts_audio(reply_text)
                        st.audio(reply_audio, format="audio/mp3", autoplay=True)
            else:
                st.warning("Could not catch any speech—try speaking a bit closer to the mic.")

    with st.expander("Shared Conversation History (Synced with Text Chat)"):
        for msg in st.session_state.messages[-8:]:
            speaker = st.session_state.user_name if msg["role"] == "user" else "May"
            st.markdown(f"**{speaker}** *({msg['modality']})*: {msg['content']}")


# --- Main Router ---
if not st.session_state.onboarded:
    render_onboarding()
else:
    render_top_bar()
    if st.session_state.active_mode == "text":
        render_text_mode()
    else:
        render_video_mode()