# Vani-Jan Sahayak — 3-Minute YouTube Demo Script (Build for Bharat Round 2)

**Target Length:** 2 minutes 30 seconds (under the 3:00 hard cap)  
**Upload Setting:** YouTube Public or Unlisted (do NOT upload to Google Drive or Vimeo)

---

### 0:00 – 0:30 | Hook & Real Problem
- **Visual:** Start on `http://localhost:3000` (clean screen after `docker compose up`).
- **Say:** *"Over 85% of India's farmers are smallholders, and hundreds of millions of citizens miss welfare schemes—not because schemes don't exist, but because government portals are English-first and form-heavy. Meet Vani-Jan Sahayak: a voice-first welfare navigator where citizens simply speak in their own language."*

### 0:30 – 1:15 | Live Voice Interaction #1 (Zero-Key Mic / Regional Flow)
- **Visual:** Click the big terracotta **Mic Orb** (or dictate live using **Wispr Flow** / browser speech) and speak:
  *"I am an SC farmer from Telangana looking for crop investment subsidy schemes."*
- **Show:**
  1. Live waveform & transcript appearing automatically.
  2. Spoken voice reply playing automatically in <1 second (`Rythu Bima Scheme`, `PM-KISAN`, etc.).
  3. Structured Scheme Cards below showing State/Central badges, `₹` benefit amount, required documents, and separated clickable Official Portal links (never spoken aloud!).

### 1:15 – 1:50 | Multi-Turn Follow-Up & Error Resilience
- **Visual:** Click the **Follow-up mic / chip**: *"How do I apply for it?"*
- **Say:** *"Watch multi-turn coreference in action—the user didn't repeat the scheme name, yet Vani resolves 'it' from session memory and explains exact application steps and documents."*
- **Visual:** Briefly test a regional persona button (**UP Dairy Farmer · Hindi** or **Handloom Weaver · Tamil**) so the judge hears real multilingual Edge-TTS spoken audio + native script!

### 1:50 – 2:30 | Zero-Key Docker Portability & Reliability
- **Visual:** Expand **"Runtime Health & Optional API Key Status (`/health/deep`)"** at the bottom.
- **Show:** `1,925 schemes indexed`, `Zero-Key Offline Hybrid Mode` running with no `.env` secrets required, plus optional Cloud Accelerated hooks (`Groq Whisper/Qwen3`, `Qdrant Cloud`, `WhatsApp OGG PTT`, `Twilio Phone IVR`).
- **Say:** *"Clone the repo, run `docker compose up`, and open port 3000—it boots with zero secret keys and runs real end-to-end voice discovery across 1,925 Indian welfare schemes. Thank you!"*
