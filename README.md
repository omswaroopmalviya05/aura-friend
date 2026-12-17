# Aura (May) — Real-Time Multimodal Conversational AI Companion

Aura is a dual-mode conversational AI companion (**May**) built in Python, supporting both **Text Chat** and **Voice/Video Call** modes with a shared session memory. It pairs fast LLM streaming and speech transcription via **Groq**, natural voice synthesis via **Edge TTS**, and synthetic avatar lip-sync video rendering via **Simli** using non-celebrity synthetic personas.

## Features

* **Dual-Mode Interaction:** Switch seamlessly between **Text Chat** and **Video Call** while preserving unified conversation history and user session state (name, age, and active mode).
* **Streaming LLM Responses:** Real-time token streaming using Groq (`openai/gpt-oss-120b`) with Time-to-First-Token (TTFT) telemetry logging.
* **Voice-to-Voice & Lip-Synced Video Replies:** Transcribes recorded microphone audio with Groq Whisper (`whisper-large-v3-turbo`), synthesizes speech with `edge-tts` (`en-US-AvaNeural`), converts audio to 16 kHz mono PCM16 via PyAV, and renders lip-synced avatar video clips through Simli (`SimliClient`) with automatic audio fallback.
* **Ethical Persona Design:** Uses synthetic avatar faces (such as Simli's preset personas) rather than real or celebrity likenesses.

## Project Structure

```text
aura-friend/
├── app.py                  # Streamlit UI, onboarding, mode switcher, and chat/call views
├── backend/
│   ├── __init__.py
│   ├── llm_service.py      # Groq LLM/STT, Edge TTS synthesis, and Simli video rendering
│   ├── memory.py           # Session state and unified cross-modal conversation memory
│   └── prompts.py          # System instructions and persona prompts for May
├── prd.md                  # Product requirements and architecture notes
├── requirements.txt        # Python dependencies
└── .gitignore              # Ignores .venv, secrets, and local environment files
