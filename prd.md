Product Requirements Document (PRD)Project Name: Aura — Real-Time Multimodal Conversational AI CompanionDocument Version: 1.0Target Engineering Level: Intermediate-to-Advanced AI Systems Engineering (Learning & Portfolio Build)Primary Tech Stack: Python (FastAPI, asyncio), Groq API (LLM + Whisper STT), edge-tts / Cartesia, LiveKit / Pipecat (WebRTC), Simli API (Real-Time Lip-Sync Avatar)1. Executive Summary & VisionAura is a real-time, multimodal conversational AI companion designed to simulate natural, face-to-face human friendship. Unlike standard text-only chatbots or static voice assistants, Aura allows users to seamlessly switch between low-latency text messaging and a live, two-way WebRTC video call featuring a photorealistic, synthetic digital human capable of real-time lip-syncing, natural turn-taking, and barge-in interruption handling.Core Engineering ObjectivesSub-1.5s End-to-End Video Response Latency: Orchestrate an asynchronous streaming pipeline ($\text{STT} \rightarrow \text{LLM} \rightarrow \text{TTS} \rightarrow \text{Lip-Sync Video}$) without blocking threads.Unified Cross-Modal Memory: Maintain a single source of truth for conversation history and user context across both Text Chat and Video Call modes.Full-Duplex Natural Conversation: Support Voice Activity Detection (VAD) and mid-sentence interruption ("barge-in") so the on-screen persona behaves like a real friend on a video call.Ethical & Safe AI Design: Utilize a 100% synthetic persona (custom-generated likeness and voice) and enforce age-aware conversational guardrails.2. Target Persona & Safety GuardrailsPersona Identity: Maya (or configurable synthetic persona) — warm, witty, empathetic, casual peer-level conversationalist.Likeness Policy: Strictly synthetic, AI-generated visual avatar and voice. Zero use of real-world individuals or celebrity likenesses to comply with platform Terms of Service, deepfake regulations, and ethical AI engineering standards.Age-Based Guardrails:Dynamically inject user age into the system prompt.Enforce strict safety boundaries (little mature, little romantic, or no explicit content; supportive, friendly, age-appropriate peer tone), with heightened safety filters if age < 21.3. User Journey & Functional RequirementsStep 1 & 2: User OnboardingFR-1.1: User enters their Name (string, 1–30 characters, required).FR-1.2: User enters their Age (integer, validated $18 \le \text{age} \le 100$, required).FR-1.3: Backend initializes a unique session_id (UUID), stores the user profile, and dynamically compiles the personalized system prompt.Step 3: Mode Selection & Mid-Session SwitchingFR-2.1: User selects their initial interaction mode: Text Chat (mode="text") or Video Call (mode="video").FR-2.2: Inside the active interface, the user can toggle between Text Chat and Video Call at any time without losing conversation history or re-entering onboarding details.Step 4A: Text Chat ModeFR-3.1: Real-time token streaming via Server-Sent Events (SSE) or WebSockets from Groq (llama-3.3-70b-versatile).FR-3.2: Fast, conversational responses formatted like natural text messages (concise, expressive, avoiding long robotic paragraphs).FR-3.3: Appends all user and assistant messages to the shared session store.Step 4B: Live Video Call ModeFR-4.1 (Proactive Greeting): Upon WebRTC room connection, the avatar greets the user by name within 2 seconds (e.g., "Hey [Name]! Good to see you—how's your day going?").FR-4.2 (Continuous Listening & VAD): Captures user microphone audio via WebRTC, detects speech start/stop via Silero VAD, and transcribes speech via Groq Whisper (whisper-large-v3-turbo).FR-4.3 (Sentence-Chunked Streaming): Buffers LLM output tokens until punctuation boundaries (., ?, !) and immediately streams each sentence to TTS and the avatar lip-sync engine while the LLM continues generating subsequent sentences.FR-4.4 (Barge-In / Interruption): If the user speaks while the avatar is talking, the pipeline immediately flushes the audio/video output queue, halts avatar speech, transitions the avatar to an active "listening" idle state, and processes the user's new input.FR-4.5 (Idle Loop & Auto-Timeout): Displays a subtle, natural blinking/listening idle animation when silent. Automatically disconnects the video session after 60 seconds of inactivity to conserve free-tier API minutes.4. System Architecture & Data Flow+-------------------------------------------------------------------+
|                        FRONTEND (Web UI)                          |
|  [Onboarding: Name & Age] ---> [Mode Switcher: Text | Video]      |
+---------------------------------+---------------------------------+
                                  |
                 +----------------+----------------+
                 |                                 |
        (HTTP / SSE Stream)               (WebRTC Media Room)
                 v                                 v
+---------------------------------+ +-------------------------------+
|     FastAPI Backend Server      | |   Real-Time Voice/Video Worker|
|  - POST /session/start          | |   (LiveKit Agents / Pipecat)  |
|  - POST /chat/stream            | |  - Silero VAD (Barge-in)      |
|  - GET  /session/{id}/history   | |  - Groq Whisper (STT)         |
+----------------+----------------+ |  - Groq Llama-3.3 (LLM)       |
                 |                  |  - edge-tts / Cartesia (TTS)  |
                 |                  |  - Simli Avatar (Lip-Sync)    |
                 +--------+---------+---------------+---------------+
                          |                         |
                          v                         v
              +-----------------------------------------+
              |      Shared Session & Memory Store      |
              |   (In-Memory Dict -> SQLite / Redis)    |
              +-----------------------------------------+

5. Technical Stack & Free-Tier Resource PlanLayerTechnology ChoicePurposeCost / TierBackend APIPython 3.11+, FastAPI, uvicornOnboarding, session state, text SSE streaming, WebRTC token generationFree (Local / Open Source)LLM (Brain)Groq API (llama-3.3-70b-versatile)Ultra-fast sub-second conversational intelligenceFree Developer TierSTT (Ears)Groq API (whisper-large-v3-turbo)Low-latency speech-to-text transcriptionFree Developer TierTTS (Voice)edge-tts (or Cartesia free tier)Streaming neural voice synthesisFree (edge-tts is unlimited)Avatar (Face)Simli API (or self-hosted MuseTalk)Real-time audio-driven lip-sync video streamSimli Free Tier (50 mins/mo)Media TransportLiveKit Cloud / PipecatWebRTC audio/video rooms, VAD, and interruption handlingLiveKit Free Tier (5,000 mins/mo)FrontendHTML/JS + Tailwind (or React)Clean onboarding modal, chat UI, and WebRTC video canvasFree6. Data Models & API Specification6.1 Session Schema (SessionState){
  "session_id": "uuid-v4-string",
  "user": {
    "name": "Aarav",
    "age": 21
  },
  "active_mode": "text",
  "created_at": "2026-12-15T18:30:00Z",
  "last_active_at": "2026-12-15T18:35:12Z",
  "messages": [
    {
      "role": "system",
      "content": "You are May, a warm, witty, supportive girlfriend talking to Aarav (age 21)..."
    },
    {
      "role": "user",
      "content": "Hey! Just finished grinding two LeetCode mediums.",
      "modality": "text",
      "timestamp": "2026-12-15T18:31:00Z"
    },
    {
      "role": "assistant",
      "content": "Nice work! Which topics were they—graphs or dynamic programming?",
      "modality": "text",
      "timestamp": "2026-12-15T18:31:01Z"
    }
  ]
}

6.2 Core EndpointsPOST /api/session/start — Accepts { "name": str, "age": int, "initial_mode": "text" | "video" }. Returns { "session_id": str, "livekit_token": str (optional) }.POST /api/chat/stream — Accepts { "session_id": str, "message": str }. Streams LLM tokens via text/event-stream and updates messages.POST /api/video/token — Generates a WebRTC room token tied to session_id so the video worker loads existing messages.GET /api/session/{session_id} — Retrieves full cross-modal chat history for UI rendering.7. Non-Functional Requirements & Performance BenchmarksText Mode First-Token Latency (TTFT): $< 400\text{ ms}$.Video Mode Voice-to-Video Latency: $< 1,500\text{ ms}$ from end of user speech to first lip-synced video frame.Context Window Management: Sliding window of the last 20 turns + periodic background summary injection so long conversations remain fast and coherent without hitting token limits.Telemetry Logging: Log per-turn latency metrics (stt_ms, llm_ttft_ms, tts_ms, total_turn_ms) to the console for engineering profiling and resume benchmarking.8. Phased Implementation RoadmapPhase 1: Foundation & Text Mode (Days 1–2)Set up Python project structure, .env key management, and FastAPI server.Implement onboarding validation (name, age), dynamic system prompt builder, and shared memory store.Build streaming Groq text chat endpoint + minimal frontend UI.Phase 2: Real-Time Voice Pipeline (Days 3)Integrate LiveKit Agents (or Pipecat) with Silero VAD, Groq Whisper STT, and edge-tts.Test two-way voice conversation, tune prompt brevity for spoken audio, and verify barge-in interruption handling.Phase 3: Live Lip-Sync Video Avatar (Days 3)Connect a custom synthetic avatar face via Simli's WebRTC plugin.Implement proactive greeting on room join and 60-second idle timeout protection.Phase 4: Unified Mode Switcher & Benchmarking (Day 3)Wire up seamless switching between Text Chat and Video Call sharing the exact same session_id memory.Record latency telemetry benchmarks and clean up repository documentation for portfolio showcase.