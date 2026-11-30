"""Generate a 9-slide selectable-text Pitch Deck PDF via Playwright Chromium."""

from __future__ import annotations

from pathlib import Path
from playwright.sync_api import sync_playwright

HTML_DECK = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Vani-Jan Sahayak — Pitch Deck</title>
<style>
  @page {
    size: 13.333in 7.5in;
    margin: 0;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: "Segoe UI", Arial, sans-serif;
    color: #1A1916;
    background: #FBF8F3;
  }
  .slide {
    width: 13.333in;
    height: 7.5in;
    padding: 0.65in 0.8in;
    page-break-after: always;
    position: relative;
    background: #FBF8F3;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .slide:last-child { page-break-after: auto; }
  .slide.dark {
    background: #1A1916;
    color: #FBF8F3;
  }
  .kicker {
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #C84B31;
    margin-bottom: 10px;
  }
  .slide.dark .kicker { color: #F08A73; }
  h1 {
    font-family: Georgia, serif;
    font-size: 54px;
    line-height: 1.08;
    margin: 0 0 18px;
  }
  h2 {
    font-family: Georgia, serif;
    font-size: 36px;
    line-height: 1.15;
    margin: 0 0 18px;
  }
  h3 {
    font-size: 19px;
    margin: 0 0 8px;
    color: #1A1916;
  }
  .slide.dark h3 { color: #FBF8F3; }
  p, li {
    font-size: 16.5px;
    line-height: 1.48;
    color: #3E3A33;
    margin: 0 0 8px;
  }
  .slide.dark p, .slide.dark li { color: #DDD6CA; }
  .lead {
    font-size: 21px;
    max-width: 9.5in;
    color: #4D483F;
  }
  .slide.dark .lead { color: #E8E1D5; }
  .cols-2 {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 28px;
    margin-top: 10px;
  }
  .cols-3 {
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    gap: 20px;
    margin-top: 10px;
  }
  .card {
    background: #FFFFFF;
    border: 1px solid #E5DCCD;
    border-radius: 14px;
    padding: 22px 24px;
  }
  .card.accent {
    border-left: 5px solid #C84B31;
  }
  .card.emerald {
    border-left: 5px solid #1B6B4A;
  }
  .stat {
    font-family: Georgia, serif;
    font-size: 40px;
    font-weight: 700;
    color: #C84B31;
    margin-bottom: 6px;
  }
  .stat.emerald { color: #1B6B4A; }
  table {
    width: 100%;
    border-collapse: collapse;
    background: #FFFFFF;
    border: 1px solid #E5DCCD;
    border-radius: 12px;
    overflow: hidden;
    font-size: 14.5px;
  }
  th, td {
    padding: 12px 14px;
    text-align: left;
    border-bottom: 1px solid #E5DCCD;
    vertical-align: top;
  }
  th {
    background: #F3EDE2;
    font-weight: 700;
    color: #1A1916;
  }
  .footer {
    display: flex;
    justify-content: space-between;
    font-size: 12.5px;
    color: #787064;
    border-top: 1px solid #E5DCCD;
    padding-top: 10px;
  }
  .slide.dark .footer {
    color: #A8A095;
    border-top-color: #38352F;
  }
  ul { padding-left: 20px; margin: 6px 0; }
</style>
</head>
<body>

<!-- Slide 1 -->
<section class="slide dark">
  <div>
    <div class="kicker">Scaler × Wispr Flow · Build for Bharat · Round 2</div>
    <h1>Vani-Jan Sahayak</h1>
    <p class="lead">A zero-UI, multilingual voice helpline helping Indian citizens discover and apply for 1,925+ central and state government welfare schemes simply by speaking.</p>
  </div>
  <div class="cols-3">
    <div class="card" style="background:#262420;border-color:#3A3731;">
      <h3>Theme</h3>
      <p>Public infrastructure and civic services</p>
    </div>
    <div class="card" style="background:#262420;border-color:#3A3731;">
      <h3>Core Flow</h3>
      <p>Voice in (Regional / Hinglish / English) → Hybrid RAG → Grounded Voice Reply + Portal Links</p>
    </div>
    <div class="card" style="background:#262420;border-color:#3A3731;">
      <h3>Zero-Key Portability</h3>
      <p>Boots locally in one command via <code>docker compose up</code> with 1,925 bundled schemes</p>
    </div>
  </div>
  <div class="footer">
    <span>Vani-Jan Sahayak · Sharath Chandra</span>
    <span>Slide 1 / 9</span>
  </div>
</section>

<!-- Slide 2 -->
<section class="slide">
  <div>
    <div class="kicker">1 · Problem &amp; Solution</div>
    <h2>Why Eligible Citizens Miss Government Welfare</h2>
    <div class="cols-2">
      <div class="card accent">
        <h3>The Problem Today</h3>
        <ul>
          <li><strong>English-First, Text-Heavy Portals:</strong> Over 1,900 central and state schemes live across fragmented PDFs and multi-step dropdown web forms.</li>
          <li><strong>Literacy &amp; Keyboard Friction:</strong> Typing complex regional scripts on a basic phone is slow and error-prone for rural farmers, weavers, and seniors.</li>
          <li><strong>Middlemen &amp; Wasted Trips:</strong> Citizens lose half a day's wages visiting Common Service Centres (CSCs) or pay brokers just to learn which documents they lack.</li>
        </ul>
      </div>
      <div class="card emerald">
        <h3>Our Voice-First Solution</h3>
        <ul>
          <li><strong>Speak Naturally, Zero Forms:</strong> Citizens explain their situation aloud in Telugu, Hindi, Tamil, Kannada, Hinglish, or Indian English via Browser Mic, WhatsApp voice note, or phone call.</li>
          <li><strong>Grounded Hybrid Retrieval:</strong> Extracts state, occupation, and category metadata (tolerant of accents and typos) to query 1,925 verified schemes.</li>
          <li><strong>Actionable Spoken Guidance:</strong> Speaks back a concise under-75-word answer in the user's language while displaying required documents and clickable portal links separately.</li>
        </ul>
      </div>
    </div>
  </div>
  <div class="footer">
    <span>Problem &amp; Solution</span>
    <span>Slide 2 / 9</span>
  </div>
</section>

<!-- Slide 3 -->
<section class="slide">
  <div>
    <div class="kicker">1 · Problem &amp; Solution (End-to-End Voice Flow)</div>
    <h2>One Core Flow That Works End to End</h2>
    <div class="cols-2">
      <div class="card">
        <h3>Step-by-Step Citizen Experience</h3>
        <ul>
          <li><strong>1. Trigger:</strong> Citizen taps the oversized Voice Orb on web, sends a WhatsApp voice note, or calls the toll-free IVR number.</li>
          <li><strong>2. Speech Recognition:</strong> Wispr Flow dictation / Web Speech API (or Groq Whisper on telephony streams) transcribes speech and auto-detects language.</li>
          <li><strong>3. Hybrid Search + Relaxation:</strong> Parallel BM25 + metadata scoring always pairs State schemes with Central/National schemes across 3 automatic relaxation tiers.</li>
          <li><strong>4. Multi-Turn Follow-Up:</strong> Citizen asks "How do I apply for it?"—session coreference resolves the scheme and speaks exact documents &amp; steps.</li>
        </ul>
      </div>
      <div class="card">
        <h3>Error &amp; Edge-Case Handling</h3>
        <ul>
          <li><strong>Noise / Empty Audio:</strong> Never hallucinates—asks politely to speak closer to the mic or send short text.</li>
          <li><strong>Accents &amp; Phonetic Typos:</strong> Fuzzy state matching ("telengana" → Telangana) + welfare synonym expansion (kisan, bunkar, divyang).</li>
          <li><strong>Off-Topic / Prompt Injection:</strong> Guardrail rejects manipulation cleanly without inventing fake benefits.</li>
          <li><strong>URLs Never Read Aloud:</strong> Strips URLs/Markdown/emojis and expands ₹ amounts into spoken words before TTS; links stay clickable in text.</li>
        </ul>
      </div>
    </div>
  </div>
  <div class="footer">
    <span>End-to-End Voice Flow</span>
    <span>Slide 3 / 9</span>
  </div>
</section>

<!-- Slide 4 -->
<section class="slide">
  <div>
    <div class="kicker">2 · Who It Is For (Addressable Market)</div>
    <h2>Built for India's Next 500 Million Voice-First Citizens</h2>
    <div class="cols-3">
      <div class="card">
        <div class="stat">70–100M</div>
        <h3>Agricultural Households</h3>
        <p>Over 85% are small and marginal farmers (under 2 hectares) seeking PM-KISAN, crop insurance, KCC dairy loans, and state subsidies like Rythu Bima.</p>
      </div>
      <div class="card">
        <div class="stat emerald">500M+</div>
        <h3>WhatsApp Users in India</h3>
        <p>Deep rural smartphone and broadband penetration makes WhatsApp voice notes and simple mobile browsers immediately reachable without new app installs.</p>
      </div>
      <div class="card">
        <div class="stat">100K+</div>
        <h3>Year-1 Pilot Target</h3>
        <p>Initial regional focus across Telangana, Uttar Pradesh, and Tamil Nadu targeting SC/ST farmers, handloom weavers, senior pensioners, and first-gen students.</p>
      </div>
    </div>
    <div class="card" style="margin-top:18px;">
      <h3>TAM / SAM / SOM Framing</h3>
      <p><strong>TAM:</strong> 400M+ Indian adults eligible for central/state welfare schemes who prefer regional voice over English web forms. <strong>SAM:</strong> 150M+ rural/semi-urban citizens active on WhatsApp voice or basic mobile browsers across priority states. <strong>SOM (Year 1):</strong> 50,000–100,000 active citizens onboarded via Farmer Producer Organizations (FPOs), Common Service Centres (CSCs), and state helpline partnerships.</p>
    </div>
  </div>
  <div class="footer">
    <span>Who It Is For &amp; Market Sizing</span>
    <span>Slide 4 / 9</span>
  </div>
</section>

<!-- Slide 5 -->
<section class="slide">
  <div>
    <div class="kicker">3 · Architecture &amp; Technical Stack</div>
    <h2>Dual-Mode Architecture: Zero-Key Local + Cloud Accelerated</h2>
    <div class="cols-2">
      <div class="card">
        <h3>Built-In Zero-Key Core (Runs via Docker Compose)</h3>
        <ul>
          <li><strong>Web App &amp; API:</strong> FastAPI + Uvicorn serving a warm, accessible Voice UI at port 3000 with live waveform and 4 built-in regional citizen voice demos.</li>
          <li><strong>Bundled Knowledge Base:</strong> 1,925 structured Indian central &amp; state schemes (0.67 MB compressed JSON) with official portal links, eligibility rules, and document checklists.</li>
          <li><strong>Local Hybrid Search:</strong> BM25 lexical scoring + field-weighted metadata matching + 3-tier filter relaxation + L1 query cache + 12-turn disk-backed session memory.</li>
          <li><strong>Zero-Key Speech Output:</strong> Free Microsoft Edge-TTS neural voices across 12 Indian languages + browser Web Speech synthesis fallback.</li>
        </ul>
      </div>
      <div class="card">
        <h3>Optional Cloud Accelerated Upgrade</h3>
        <ul>
          <li><strong>Voice Input:</strong> Wispr Flow automatic language dictation + Groq Whisper (<code>whisper-large-v3-turbo</code>) for 250ms telephony audio transcription.</li>
          <li><strong>Vector Search &amp; Reranking:</strong> Qdrant Cloud HTTP/2 hybrid RRF (dense multilingual embeddings such as BGE-M3 / Qwen3-Embedding + BM25) + FlashRank / Qwen3-Reranker.</li>
          <li><strong>Single-Pass LLM Synthesis:</strong> Groq <code>qwen/qwen3.8-27b</code> (with <code>llama-3.1-8b-instant</code> / Amazon Bedrock Nova Lite failover) generating grounded native-script replies directly.</li>
          <li><strong>Telephony &amp; Messaging:</strong> Twilio Phone IVR, Twilio WhatsApp (OGG Opus PTT voice notes via ffmpeg), and Meta WhatsApp Business Cloud API.</li>
        </ul>
      </div>
    </div>
  </div>
  <div class="footer">
    <span>Technical Architecture</span>
    <span>Slide 5 / 9</span>
  </div>
</section>

<!-- Slide 6 -->
<section class="slide">
  <div>
    <div class="kicker">3 · What It Depends On (Cost &amp; Availability Risks)</div>
    <h2>Dependencies, Failure Modes &amp; Concrete Mitigations</h2>
    <table>
      <thead>
        <tr>
          <th>Dependency</th>
          <th>Role in Pipeline</th>
          <th>If It Gets Costly or Stops Working</th>
          <th>Our Mitigation Built into Prototype</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>Wispr Flow / Groq Whisper</strong></td>
          <td>Multilingual voice-to-text &amp; auto language ID</td>
          <td>API rate limits, pricing spikes, or partner-key unavailability</td>
          <td>Falls back to browser Web SpeechRecognition and self-hosted open-weight Whisper base without breaking the UI.</td>
        </tr>
        <tr>
          <td><strong>Groq Qwen3 / Bedrock LLMs</strong></td>
          <td>Cross-lingual normalization &amp; &lt;75-word native answer synthesis</td>
          <td>Per-token cost growth at scale or upstream API outage</td>
          <td>L1 normalized-query cache skips repeat LLM calls; offline extractive grounded synthesizer responds directly from verified fields.</td>
        </tr>
        <tr>
          <td><strong>Qdrant Cloud</strong></td>
          <td>Managed dense + sparse RRF vector retrieval</td>
          <td>Cluster quota limits or cloud network latency</td>
          <td>Bundled 1,925-scheme local BM25 + metadata hybrid index serves accurate matches in-process with zero external DB calls.</td>
        </tr>
        <tr>
          <td><strong>Edge-TTS / Sarvam AI / gTTS</strong></td>
          <td>Regional Indian neural speech synthesis</td>
          <td>Paid TTS cost per character or network block</td>
          <td>Tiered failover (Sarvam → free Edge-TTS → gTTS → browser SpeechSynthesis) plus hourly audio cache reuse.</td>
        </tr>
        <tr>
          <td><strong>Twilio / Meta WhatsApp</strong></td>
          <td>Phone IVR calls &amp; WhatsApp voice note delivery</td>
          <td>Per-conversation WhatsApp or PSTN carrier fees</td>
          <td>Meta Cloud API removes Twilio markup; web app at / gives zero-carrier-cost access to smartphone users and CSC operators.</td>
        </tr>
      </tbody>
    </table>
  </div>
  <div class="footer">
    <span>Dependencies &amp; Resilience</span>
    <span>Slide 6 / 9</span>
  </div>
</section>

<!-- Slide 7 -->
<section class="slide">
  <div>
    <div class="kicker">3 · Data &amp; Trust Risk</div>
    <h2>Biggest Product Risk: Outdated Scheme Rules &amp; Grounding</h2>
    <div class="cols-2">
      <div class="card accent">
        <h3>Why Accuracy Matters More Than Latency</h3>
        <p>Government scheme deadlines, income ceilings, and portal URLs change frequently. If an AI invents a benefit or quotes an expired rule, a daily-wage citizen loses money and trust after a wasted trip to a government office.</p>
      </div>
      <div class="card emerald">
        <h3>How We Safeguard Trust</h3>
        <ul>
          <li><strong>Context-Only Grounding:</strong> Every recommendation cites fields strictly from retrieved scheme JSON records—never free-form LLM memory.</li>
          <li><strong>Confidence Fallback:</strong> Low-match or off-topic queries route honestly to nearest CSC/MeeSeva centers and National Helpline 1800-11-1555.</li>
          <li><strong>Scheduled Data Sync:</strong> Automated diff pipeline against MyScheme and state gazettes keeps the 1,925-scheme catalog fresh, verified against 200-sample RAGAS benchmarks.</li>
        </ul>
      </div>
    </div>
  </div>
  <div class="footer">
    <span>Data Integrity &amp; Trust</span>
    <span>Slide 7 / 9</span>
  </div>
</section>

<!-- Slide 8 -->
<section class="slide">
  <div>
    <div class="kicker">4 · Launch Plan &amp; Go-To-Market</div>
    <h2>From District Pilots to Nationwide Voice Distribution</h2>
    <div class="cols-3">
      <div class="card">
        <h3>Phase 1 · Months 1–2<br />District Pilots</h3>
        <ul>
          <li>Partner with 10–15 Farmer Producer Organizations (FPOs) and village CSC/MeeSeva operators in Telangana &amp; UP.</li>
          <li>Deploy QR posters linking directly to the WhatsApp voice line and zero-install Web Voice UI.</li>
          <li>Measure 2-turn resolution rate and document readiness on real farmer visits.</li>
        </ul>
      </div>
      <div class="card">
        <h3>Phase 2 · Months 3–6<br />Regional NGO &amp; State Scale</h3>
        <ul>
          <li>Add Tamil Nadu, Maharashtra, and Odisha dialects with automated weekly MyScheme rule syncs.</li>
          <li>Co-distribute via rural microfinance SHGs, weaver cooperatives, and vernacular YouTube/radio creators.</li>
          <li>Migrate WhatsApp traffic to Meta Cloud API to eliminate intermediary per-message fees.</li>
        </ul>
      </div>
      <div class="card">
        <h3>Phase 3 · Months 6–12<br />B2G, CSR &amp; Sustainability</h3>
        <ul>
          <li><strong>Distribution Partners:</strong> State rural livelihood missions, CSR foundations, and agri-input networks sponsor toll-free voice minutes.</li>
          <li><strong>Operator Co-Pilot:</strong> Offer CSC VLEs a fast voice-assisted eligibility screening dashboard.</li>
          <li><strong>Target Economics:</strong> Keep per-query compute under ₹0.08 using L1 caching + open-weight models.</li>
        </ul>
      </div>
    </div>
  </div>
  <div class="footer">
    <span>Launch Plan &amp; Growth</span>
    <span>Slide 8 / 9</span>
  </div>
</section>

<!-- Slide 9 -->
<section class="slide dark">
  <div>
    <div class="kicker">Summary · Ready for Round 3 Finale</div>
    <h2>Verified Today. Built to Scale for Bharat.</h2>
    <div class="cols-2">
      <div class="card" style="background:#262420;border-color:#3A3731;">
        <h3>What Works Today (Round 2)</h3>
        <ul>
          <li>One-command <code>docker compose up</code> starts on port 3000 with zero secret keys.</li>
          <li>1,925 real central and state welfare schemes bundled and searchable in milliseconds.</li>
          <li>Voice-first UI, 4 regional citizen demos, multi-turn follow-ups, TTS playback, and WhatsApp/IVR endpoints verified by automated pytest tests.</li>
        </ul>
      </div>
      <div class="card" style="background:#262420;border-color:#3A3731;">
        <h3>Next for Finale (13 Dec)</h3>
        <ul>
          <li>Live Meta WhatsApp Business number + Wispr Flow real-time voice streaming integration.</li>
          <li>Automated MyScheme &amp; state gazette freshness crawler + voice form-filling assistant for top 50 schemes.</li>
          <li>Expanded multilingual dialect evaluation across 12 Indian languages.</li>
        </ul>
      </div>
    </div>
  </div>
  <div class="footer">
    <span>Vani-Jan Sahayak · Build for Bharat Round 2</span>
    <span>Slide 9 / 9</span>
  </div>
</section>

</body>
</html>
"""

out_dir = Path(__file__).resolve().parent
html_path = out_dir / "pitch_deck.html"
pdf_path = out_dir / "Vani-Jan_Sahayak_Pitch_Deck.pdf"
html_path.write_text(HTML_DECK, encoding="utf-8")

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.set_content(HTML_DECK, wait_until="networkidle")
    page.pdf(
        path=str(pdf_path),
        width="13.333in",
        height="7.5in",
        print_background=True,
        margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
    )
    browser.close()

print(f"Generated PDF: {pdf_path} ({pdf_path.stat().st_size / 1024:.1f} KB)")
