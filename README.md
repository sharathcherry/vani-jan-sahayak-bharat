# Vani-Jan Sahayak — Voice-First Welfare Helpline for Bharat

> **Built for Scaler × Wispr Flow — Build for Bharat (Round 2: Public Infrastructure & Civic Services)**

**Ask about 1,925+ Indian central and state government welfare schemes simply by speaking.** Vani-Jan Sahayak turns complex, English-only government PDFs and forms into fast, spoken guidance in the citizen's own language—over the Web Voice UI, WhatsApp voice notes, or a phone call.

---

## Quick Start (One Command, Zero Secret Keys Required)

The repository bundles a compressed catalog of **1,925 structured Indian central & state schemes** (`data/schemes_catalog.json.gz`) and a built-in local hybrid BM25 + metadata engine, so it boots and runs end-to-end **without a `.env` file or any API keys**.

```bash
docker compose up --build
```

Then open **[http://localhost:3000](http://localhost:3000)** in your browser.

### Local Python Run (Without Docker)

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 3000
```

---

## How the Voice-First Architecture Works

```text
Citizen Voice (Browser Mic / Wispr Flow / WhatsApp / Phone IVR)
   │
   ▼
[Voice & LID Layer] — app/speech.py
   ├─ Live Browser SpeechRecognition / Wispr Flow dictation (zero keys)
   ├─ Groq Whisper (whisper-large-v3 primary, whisper-large-v3-turbo fallback) when keyed
   └─ 3-layer Indian language resolution (12 Indian locales)
   │
   ▼
[Conversational Hybrid RAG] — app/rag.py + app/session.py
   ├─ Multi-turn coreference resolution ("How do I apply for it?")
   ├─ Typo-tolerant state & beneficiary extraction ("telengana" -> Telangana)
   ├─ Bundled 1,925-scheme BM25 + metadata hybrid search (Zero-Key Local Mode)
   ├─ 3-tier automatic filter relaxation (always pairing Central + State schemes)
   └─ Optional Qdrant Cloud + Groq (qwen/qwen3.8-27b) when keys are provided
   │
   ▼
[Spoken Output & Scheme Cards] — app/main.py + static/index.html
   ├─ Concise <75-word grounded answer (URLs & Markdown stripped for TTS)
   ├─ Free Microsoft Edge-TTS neural voices (with browser SpeechSynthesis fallback)
   ├─ MP3 voice responses (plus optional WhatsApp OGG Opus PTT when ffmpeg is available)
   └─ Structured Scheme Cards with required documents & clickable portal links
```

---

## Zero-Key Local Mode vs. Optional Cloud Acceleration

If optional keys are not configured, startup succeeds immediately and `/health/deep` plus the UI status drawer transparently report `"key not set"` while keeping the full voice-first search and audio flow operational:

| Environment Variable | Required? | Purpose | Behavior When Not Set |
|---|---|---|---|
| `PORT` | Optional | HTTP port (default `3000`) | Uses `3000` |
| `GROQ_API_KEY` | Optional | Groq Whisper STT + Qwen3/Llama LLM | Uses Browser Mic / Wispr Flow + local extractive grounded synthesis |
| `QDRANT_CLOUD_URL` / `QDRANT_CLOUD_API_KEY` | Optional | Qdrant Cloud vector search | Uses bundled 1,925-scheme local BM25 + metadata hybrid engine |
| `WISPR_API_KEY` / `SARVAM_API_KEY` | Optional | External voice/TTS APIs | Uses Web Speech / Wispr desktop dictation + free Edge-TTS |
| `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` | Optional | Twilio Voice IVR & WhatsApp | Endpoints stay live in zero-key simulation mode |
| `META_ACCESS_TOKEN` / `META_PHONE_NUMBER_ID` | Optional | Meta WhatsApp Cloud API | Webhook verification & inbound parsing stay live |

See [.env.example](.env.example) for the complete placeholder list.

---

## Key Endpoints

- `GET /` — Voice-first web application (Mic Orb, waveform, Wispr dictation box, 4 regional citizen demos, follow-up chips, scheme cards, system status drawer)
- `POST /api/query` — Voice transcript / Wispr dictation query -> grounded spoken answer + schemes + audio URL
- `POST /api/voice-query` — Raw microphone audio upload + transcript hint handler
- `GET /api/samples` & `POST /api/sample-voice/{sample_id}` — Instant regional citizen voice demos (`telugu_farmer`, `hindi_dairy`, `tamil_weaver`, `hinglish_student`)
- `POST /whatsapp` & `GET|POST /meta/webhook` — WhatsApp bot endpoints
- `POST /voice/incoming` & `POST /voice/answer` — Multi-turn Twilio Phone IVR
- `GET /health` & `GET /health/deep` — Health check & live dependency watchdog

---

## Running Tests

```bash
pytest -v
```
