import { iconSvg } from "/static/js/icons.js?v=20261130g";
import { LANGUAGES, t, getLanguageInfo } from "/static/js/strings.js?v=20261130g";
import { fetchDeepHealth, fetchSamples, postQuery, postVoiceQuery, postSampleVoice } from "/static/js/api.js?v=20261130g";
import { VoiceRecorder, AnswerAudioController, formatDuration } from "/static/js/audio.js?v=20261130g";

const NATIONAL_LABELS = new Set([
  "central", "all", "all india", "all states", "national", "pan-india", "pan india", "india"
]);

const GROUP_LABELS = [
  ["is_for_farmers", "farmers"],
  ["is_for_women", "women"],
  ["is_for_students", "students"],
  ["is_for_sc_st", "SC/ST"],
  ["is_for_disabled", "persons with disability"],
];

const state = {
  sessionId: "web_" + Math.random().toString(36).slice(2, 10),
  selectedLang: "",
  hasAsked: false,
  mode: "idle", // idle | listening | processing | results | error
  healthData: null,
  samples: [],
  lastRequest: null,
  lastResponse: null,
  lastQueryText: "",
  lastQueryOrigin: "typed", // typed | voice | sample
  reQueryOnLangPick: false,
  langTriggerEl: null,
  aboutModule: null,
};

// DOM references
const mainContent = document.getElementById("mainContent");
const liveAnnouncer = document.getElementById("liveAnnouncer");
const heroSection = document.getElementById("heroSection");
const heroTitle = document.getElementById("heroTitle");
const heroSub = document.getElementById("heroSub");

const langBtn = document.getElementById("langBtn");
const langBtnIcon = document.getElementById("langBtnIcon");
const langBtnText = document.getElementById("langBtnText");
const langBtnChevron = document.getElementById("langBtnChevron");
const langPopover = document.getElementById("langPopover");
const langPopoverTitle = document.getElementById("langPopoverTitle");
const closeLangBtn = document.getElementById("closeLangBtn");
const langGrid = document.getElementById("langGrid");
const langBackdrop = document.getElementById("langBackdrop");

const aboutBtn = document.getElementById("aboutBtn");
const newChatBtn = document.getElementById("newChatBtn");
const newChatIcon = document.getElementById("newChatIcon");
const newChatText = document.getElementById("newChatText");

const composerSection = document.getElementById("composerSection");
const micRingWrap = document.querySelector(".mic-ring-wrap");
const micOrb = document.getElementById("micOrb");
const micLabel = document.getElementById("micLabel");
const micLabelText = document.getElementById("micLabelText");
const micTimer = document.getElementById("micTimer");
const liveTranscriptEl = document.getElementById("liveTranscript");
const queryForm = document.getElementById("queryForm");
const queryBox = document.getElementById("queryBox");
const askBtn = document.getElementById("askBtn");
const enterHint = document.getElementById("enterHint");

const sampleSection = document.getElementById("sampleSection");
const sampleMenuBtn = document.getElementById("sampleMenuBtn");
const sampleBtnIcon = document.getElementById("sampleBtnIcon");
const sampleHeading = document.getElementById("sampleHeading");
const sampleBtnChevron = document.getElementById("sampleBtnChevron");
const sampleList = document.getElementById("sampleList");

const processingSkeletons = document.getElementById("processingSkeletons");
const resultsSection = document.getElementById("resultsSection");
const questionBubble = document.getElementById("questionBubble");
const understoodBar = document.getElementById("understoodBar");
const answerMeta = document.getElementById("answerMeta");
const answerText = document.getElementById("answerText");
const audioPlayerEl = document.getElementById("audioPlayer");
const audioPlayBtn = document.getElementById("audioPlayBtn");
const audioSeek = document.getElementById("audioSeek");
const audioTime = document.getElementById("audioTime");
const audioEngineNote = document.getElementById("audioEngineNote");
const audioSpeedBtn = document.getElementById("audioSpeedBtn");
const audioReplayBtn = document.getElementById("audioReplayBtn");
const audioEl = document.getElementById("audioEl");

const schemesSection = document.getElementById("schemesSection");
const schemesHeading = document.getElementById("schemesHeading");
const schemesCount = document.getElementById("schemesCount");
const schemesList = document.getElementById("schemesList");
const showMoreBtn = document.getElementById("showMoreBtn");

const helpfulSection = document.getElementById("helpfulSection");
const helpfulPrompt = document.getElementById("helpfulPrompt");
const helpfulYesBtn = document.getElementById("helpfulYesBtn");
const helpfulNoBtn = document.getElementById("helpfulNoBtn");
const helpfulThanks = document.getElementById("helpfulThanks");

const stateCard = document.getElementById("stateCard");
const footerNote = document.getElementById("footerNote");

function uiLang() {
  return state.selectedLang || "en-IN";
}

function announce(msg) {
  if (!msg) return;
  liveAnnouncer.textContent = "";
  window.setTimeout(() => {
    liveAnnouncer.textContent = msg;
  }, 30);
}

function escapeHtml(str) {
  return String(str ?? "").replace(/[&<>"']/g, (m) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[m]));
}

function safeUrl(url) {
  const str = String(url || "").trim();
  return /^https?:\/\//i.test(str) ? str : "";
}

function smartTrim(text, maxChars = 110) {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  if (clean.length <= maxChars) return clean;
  const slice = clean.slice(0, maxChars);
  const lastSpace = slice.lastIndexOf(" ");
  return (lastSpace > 16 ? slice.slice(0, lastSpace) : slice).replace(/[,;:\-]+$/, "") + "…";
}

function normalizeLevelBadge(stateOrUt, lang) {
  const raw = String(stateOrUt || "").trim();
  if (!raw || NATIONAL_LABELS.has(raw.toLowerCase())) {
    return t("centralBadge", lang);
  }
  return raw;
}

function formatBenefitLine(scheme) {
  const bd = scheme.benefit_details || {};
  if (bd.max_amount_inr) {
    const amt = Number(bd.max_amount_inr).toLocaleString("en-IN");
    const freq = bd.frequency && !/no specific/i.test(bd.frequency) ? ` (${bd.frequency})` : "";
    return `Up to ₹${amt}${freq}`;
  }
  if (bd.subsidy_percentage) {
    return `${bd.subsidy_percentage}% subsidy`;
  }
  const fallback = (scheme.text_benefits || scheme.text_summary || "")
    .replace(/^Under the [^:]+scheme:\s*/i, "")
    .trim();
  return fallback ? smartTrim(fallback, 110) : "";
}

function buildWhyFacts(scheme, profile, filterTier, lang) {
  const facts = [];
  const schemeLevel = normalizeLevelBadge(scheme.state_or_ut, lang);
  if (profile && profile.state) {
    if (scheme.state_or_ut && scheme.state_or_ut.toLowerCase() === profile.state.toLowerCase()) {
      facts.push(t("whyMatchedState", lang, { value: profile.state }));
    } else if (schemeLevel === t("centralBadge", lang)) {
      facts.push(t("whyMatchedCentral", lang));
    }
  } else if (schemeLevel === t("centralBadge", lang)) {
    facts.push(t("whyMatchedCentral", lang));
  }

  if (profile && profile.category) {
    facts.push(t("whyMatchedCategory", lang, { value: profile.category }));
  } else if (scheme.scheme_category && filterTier <= 2) {
    facts.push(t("whyMatchedCategory", lang, { value: scheme.scheme_category }));
  }

  if (profile) {
    for (const [flag, label] of GROUP_LABELS) {
      if (profile[flag]) {
        facts.push(t("whyMatchedGroup", lang, { value: label }));
      }
    }
  }

  if (!facts.length && scheme.scheme_category) {
    facts.push(scheme.scheme_category);
  }
  return facts;
}

function formatApplicationParts(textApp) {
  const raw = String(textApp || "").trim();
  if (!raw) return [];
  return raw
    .split(/(?=(?:Application mode:|Documents required:|Application steps:|This scheme is available in:))/i)
    .map((part) => part.trim())
    .filter(Boolean);
}

// Audio & Mic Setup
const audioController = new AnswerAudioController(audioEl, {
  onStateChange: (info) => {
    const lang = uiLang();
    audioPlayBtn.innerHTML = iconSvg(info.playing ? "pause" : "play", { size: 20 });
    audioPlayBtn.setAttribute("aria-label", info.playing ? t("pauseAnswer", lang) : t("playAnswer", lang));
    audioPlayBtn.setAttribute("aria-pressed", String(info.playing));
    const speedLabel = info.playbackRate === 0.75 ? "0.75x" : "1x";
  audioSpeedBtn.textContent = speedLabel;
  audioSpeedBtn.setAttribute("aria-label", `${t("playbackSpeed", uiLang())} ${speedLabel}`);

    if (info.hasSrc && info.duration > 0) {
      audioSeek.disabled = false;
      const pct = Math.round((info.currentTime / info.duration) * 100);
      audioSeek.value = String(pct);
      audioSeek.setAttribute("aria-valuetext", `${formatDuration(info.currentTime)} of ${formatDuration(info.duration)}`);
      audioTime.textContent = `${formatDuration(info.currentTime)} / ${formatDuration(info.duration)}`;
      audioEngineNote.hidden = true;
    } else if (info.hasSrc) {
      audioSeek.disabled = true;
      audioSeek.value = "0";
      audioTime.textContent = "0:00";
      audioEngineNote.hidden = true;
    } else {
      audioSeek.disabled = true;
      audioSeek.value = "0";
      audioTime.textContent = "0:00";
      audioEngineNote.textContent = t("browserSpeech", lang);
      audioEngineNote.hidden = false;
    }
  },
});

const recorder = new VoiceRecorder({
  onLevel: (level) => {
    document.documentElement.style.setProperty("--mic-level", level.toFixed(3));
  },
  onTick: (formatted) => {
    micTimer.textContent = formatted;
  },
  onTranscript: (text) => {
    if (text) {
      liveTranscriptEl.textContent = text;
      liveTranscriptEl.hidden = false;
    }
  },
  onComplete: async ({ audioBlob, transcriptHint }) => {
    setComposerInputsDisabled(false);
    micRingWrap.classList.remove("is-listening");
    micOrb.classList.remove("is-listening");
    micOrb.setAttribute("aria-pressed", "false");
    micOrb.setAttribute("aria-label", t("startRecording", uiLang()));
    micTimer.hidden = true;

    const hasAudio = audioBlob && audioBlob.size >= 64;
    const hasHint = Boolean((transcriptHint || "").trim());

    if (!hasAudio && !hasHint) {
      showErrorState("nothingHeard");
      return;
    }

    await runVoicePipeline({ audioBlob, transcriptHint });
  },
  onBlocked: () => {
    setComposerInputsDisabled(false);
    micRingWrap.classList.remove("is-listening");
    micOrb.classList.remove("is-listening");
    micOrb.setAttribute("aria-pressed", "false");
    micOrb.setAttribute("aria-label", t("startRecording", uiLang()));
    micTimer.hidden = true;
    showErrorState("micBlocked");
    queryBox.focus();
  },
});

function setComposerInputsDisabled(disabled) {
  queryBox.disabled = disabled || !navigator.onLine;
  updateSendButtonState();
}

function updateSendButtonState() {
  const hasText = queryBox.value.trim().length > 0;
  const offline = !navigator.onLine;
  askBtn.disabled = !hasText || offline || state.mode === "processing" || state.mode === "listening";
  askBtn.classList.toggle("has-text", hasText && !offline);
}

function autoResizeTextarea() {
  queryBox.style.height = "auto";
  queryBox.style.height = `${Math.min(112, Math.max(48, queryBox.scrollHeight))}px`;
}

function applyLocaleStrings() {
  const lang = uiLang();
  document.documentElement.lang = state.selectedLang || "en";
  const selectedInfo = getLanguageInfo(state.selectedLang);

  langBtnText.textContent = selectedInfo ? selectedInfo.native : t("autoDetect", lang);
  langBtn.setAttribute("aria-label", t("langButtonLabel", lang));
  langPopoverTitle.textContent = t("chooseLanguageTitle", lang);
  closeLangBtn.setAttribute("aria-label", t("close", lang));
  aboutBtn.textContent = t("about", lang);
  newChatText.textContent = t("newChat", lang);
  newChatBtn.setAttribute("aria-label", t("newChat", lang));

  heroTitle.textContent = t("heroTitle", lang);
  heroSub.textContent = t("heroSub", lang);
  queryBox.placeholder = t("inputPlaceholder", lang);
  queryBox.setAttribute("aria-label", t("inputPlaceholder", lang));
  askBtn.setAttribute("aria-label", t("sendQuestion", lang));
  enterHint.textContent = t("enterToSend", lang);
  sampleHeading.textContent = t("trySample", lang);
  footerNote.textContent = t("footerNote", lang);

  if (state.mode === "listening") {
    micLabelText.textContent = t("listeningLabel", lang);
    micOrb.setAttribute("aria-label", t("stopRecording", lang));
  } else if (state.mode === "processing") {
    micLabelText.textContent = t("processingLabel", lang);
    micOrb.setAttribute("aria-label", t("startRecording", lang));
  } else {
    micLabelText.textContent = t("tapToSpeak", lang);
    micOrb.setAttribute("aria-label", t("startRecording", lang));
  }

  const curSpeed = audioSpeedBtn.textContent.trim() || "1x";
  audioSpeedBtn.setAttribute("aria-label", `${t("playbackSpeed", lang)} ${curSpeed}`);
  audioReplayBtn.setAttribute("aria-label", t("replayAnswer", lang));
  audioSeek.setAttribute("aria-label", t("seekAudio", lang));
  helpfulPrompt.textContent = t("helpfulPrompt", lang);
  helpfulYesBtn.setAttribute("aria-label", t("helpfulYes", lang));
  helpfulNoBtn.setAttribute("aria-label", t("helpfulNo", lang));
  schemesHeading.textContent = t("schemesHeading", lang);

  renderLanguageGrid();
  if (state.samples.length) {
    renderSamples();
  }
  if (state.lastResponse && state.mode === "results") {
    renderResults(state.lastResponse, { preserveAudio: true });
  }
}

function hydrateStaticIcons() {
  langBtnIcon.innerHTML = iconSvg("globe", { size: 18 });
  langBtnChevron.innerHTML = iconSvg("chevron-down", { size: 16 });
  closeLangBtn.innerHTML = iconSvg("x", { size: 20 });
  newChatIcon.innerHTML = iconSvg("message-square-plus", { size: 18 });
  sampleBtnIcon.innerHTML = iconSvg("play", { size: 16 });
  sampleBtnChevron.innerHTML = iconSvg("chevron-down", { size: 16 });
  audioPlayBtn.innerHTML = iconSvg("play", { size: 20 });
  audioReplayBtn.innerHTML = iconSvg("rotate-ccw", { size: 18 });
  helpfulYesBtn.innerHTML = `${iconSvg("thumbs-up", { size: 18 })}<span>${t("helpfulYes", uiLang())}</span>`;
  helpfulNoBtn.innerHTML = `${iconSvg("thumbs-down", { size: 18 })}<span>${t("helpfulNo", uiLang())}</span>`;
}

function setMicVisualState(mode) {
  const lang = uiLang();
  micRingWrap.classList.remove("is-listening", "is-processing");
  micOrb.classList.remove("is-listening");

  if (mode === "listening") {
    micRingWrap.classList.add("is-listening");
    micOrb.classList.add("is-listening");
    micOrb.setAttribute("aria-pressed", "true");
    micOrb.setAttribute("aria-label", t("stopRecording", lang));
    micOrb.innerHTML = iconSvg("square", { size: 26 });
    micLabelText.textContent = t("listeningLabel", lang);
    micTimer.textContent = "0:00";
    micTimer.hidden = false;
  } else if (mode === "processing") {
    micRingWrap.classList.add("is-processing");
    micOrb.setAttribute("aria-pressed", "false");
    micOrb.setAttribute("aria-label", t("startRecording", lang));
    micOrb.innerHTML = iconSvg("mic", { size: state.hasAsked ? 24 : 32 });
    micLabelText.textContent = t("processingLabel", lang);
    micTimer.hidden = true;
  } else {
    micOrb.setAttribute("aria-pressed", "false");
    micOrb.setAttribute("aria-label", t("startRecording", lang));
    micOrb.innerHTML = iconSvg("mic", { size: state.hasAsked ? 24 : 32 });
    micLabelText.textContent = t("tapToSpeak", lang);
    micTimer.hidden = true;
  }
}

function updateLayoutChrome() {
  mainContent.classList.toggle("is-results-mode", state.hasAsked);
  composerSection.classList.toggle("is-docked", state.hasAsked);
  heroSection.hidden = state.hasAsked;
  sampleSection.hidden = state.hasAsked;
  if (state.hasAsked) {
    closeSampleMenu({ restoreFocus: false });
  }
  newChatBtn.hidden = !state.hasAsked;
}

function enterProcessingState() {
  state.mode = "processing";
  state.hasAsked = true;
  updateLayoutChrome();
  setMicVisualState("processing");
  stateCard.hidden = true;
  resultsSection.hidden = true;
  processingSkeletons.hidden = false;
  liveTranscriptEl.hidden = true;
  enterHint.hidden = true;
  setComposerInputsDisabled(true);
  announce(t("processingLabel", uiLang()));
}

function showErrorState(kind) {
  const lang = uiLang();
  state.mode = "error";
  processingSkeletons.hidden = true;
  setMicVisualState("idle");
  setComposerInputsDisabled(false);

  if (kind !== "noMatch") {
    // Keep idle hero if user has not successfully asked yet
    updateLayoutChrome();
  }

  stateCard.className = "state-card";
  if (kind === "serverError") stateCard.classList.add("is-danger");
  if (kind === "micBlocked" || kind === "offline") stateCard.classList.add("is-warning");

  if (kind === "micBlocked") {
    const stepsHtml = t("allowSteps", lang).map((s) => `<li>${escapeHtml(s)}</li>`).join("");
    stateCard.innerHTML = `
      <div class="state-row">
        <span class="state-icon">${iconSvg("mic-off", { size: 24 })}</span>
        <p class="state-text">${escapeHtml(t("micBlockedText", lang))}</p>
      </div>
      <div class="state-actions">
        <button type="button" id="howToAllowBtn" class="outlined-btn" aria-expanded="false">${escapeHtml(t("howToAllow", lang))}</button>
      </div>
      <ol id="allowStepsList" class="allow-steps" hidden>${stepsHtml}</ol>
    `;
    const btn = stateCard.querySelector("#howToAllowBtn");
    const list = stateCard.querySelector("#allowStepsList");
    btn?.addEventListener("click", () => {
      const open = !list.hidden;
      list.hidden = open;
      btn.setAttribute("aria-expanded", String(!open));
      queryBox.focus();
    });
    announce(t("micBlockedText", lang));
    queryBox.focus();
  } else if (kind === "nothingHeard") {
    stateCard.innerHTML = `
      <div class="state-row">
        <span class="state-icon">${iconSvg("mic", { size: 24 })}</span>
        <p class="state-text">${escapeHtml(t("nothingHeardText", lang))}</p>
      </div>
      <div class="state-actions">
        <button type="button" id="retryActionBtn" class="outlined-btn">${escapeHtml(t("tryAgain", lang))}</button>
      </div>
    `;
    stateCard.querySelector("#retryActionBtn")?.addEventListener("click", () => {
      stateCard.hidden = true;
      toggleMic();
    });
    announce(t("nothingHeardText", lang));
  } else if (kind === "noMatch") {
    stateCard.innerHTML = `
      <div class="state-row">
        <span class="state-icon">${iconSvg("search-x", { size: 24 })}</span>
        <p class="state-text">${escapeHtml(t("noMatchText", lang))}</p>
      </div>
      <div class="state-actions">
        <button type="button" class="outlined-btn" data-chip="state">${escapeHtml(t("chipState", lang))}</button>
        <button type="button" class="outlined-btn" data-chip="category">${escapeHtml(t("chipCategory", lang))}</button>
      </div>
    `;
    stateCard.querySelectorAll("[data-chip]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const type = btn.getAttribute("data-chip");
        const base = state.lastQueryText ? `${state.lastQueryText} ` : "";
        queryBox.value = type === "state" ? `${base}in ` : `${base}for `;
        autoResizeTextarea();
        updateSendButtonState();
        queryBox.focus();
      });
    });
    announce(t("noMatchText", lang));
  } else if (kind === "serverError") {
    stateCard.innerHTML = `
      <div class="state-row">
        <span class="state-icon">${iconSvg("alert-circle", { size: 24 })}</span>
        <p class="state-text">${escapeHtml(t("serverErrorText", lang))}</p>
      </div>
      <div class="state-actions">
        <button type="button" id="retryLastBtn" class="outlined-btn">${escapeHtml(t("tryAgain", lang))}</button>
      </div>
    `;
    stateCard.querySelector("#retryLastBtn")?.addEventListener("click", retryLastRequest);
    announce(t("serverErrorText", lang));
  } else if (kind === "offline") {
    stateCard.innerHTML = `
      <div class="state-row">
        <span class="state-icon">${iconSvg("wifi-off", { size: 24 })}</span>
        <p class="state-text">${escapeHtml(t("offlineText", lang))}</p>
      </div>
    `;
    micOrb.disabled = true;
    setComposerInputsDisabled(true);
    announce(t("offlineText", lang));
  }

  stateCard.hidden = false;
}

function buildSchemeCard(scheme, idx, profile, filterTier, lang) {
  const levelBadge = normalizeLevelBadge(scheme.state_or_ut, lang);
  const isStrong =
    filterTier === 1 ||
    (filterTier === 2 && idx === 0) ||
    (idx === 0 && (scheme.score || 0) >= 5);
  const benefitLine = formatBenefitLine(scheme);
  const whyFacts = buildWhyFacts(scheme, profile, filterTier, lang);
  const docs = Array.isArray(scheme.documents_required) ? scheme.documents_required.filter(Boolean) : [];
  const applyParts = formatApplicationParts(scheme.text_application);
  const officialUrl = (scheme.official_links || []).map(safeUrl).find(Boolean) || "";
  const ministry = String(scheme.ministry || "").trim();

  const whyId = `why-panel-${idx}`;
  const applyId = `apply-panel-${idx}`;
  const extraDocsId = `extra-docs-${idx}`;

  const card = document.createElement("article");
  card.className = "scheme-card";

  const firstDocs = docs.slice(0, 3);
  const extraDocs = docs.slice(3);

  const shareTextLines = [
    scheme.scheme_name,
    benefitLine ? `Benefit: ${benefitLine}` : "",
    docs.length ? `Documents: ${docs.join(", ")}` : "",
    officialUrl ? `Link: ${officialUrl}` : "",
  ].filter(Boolean);
  const waHref = `https://wa.me/?text=${encodeURIComponent(shareTextLines.join("\n"))}`;

  card.innerHTML = `
    <div class="scheme-badges">
      <span class="neutral-tag">${escapeHtml(levelBadge)}</span>
      <span class="match-pill ${isStrong ? "is-strong" : "is-possible"}">${escapeHtml(
        isStrong ? t("strongMatch", lang) : t("possibleMatch", lang)
      )}</span>
      ${
        whyFacts.length
          ? `<button type="button" class="inline-action-btn why-toggle" aria-expanded="false" aria-controls="${whyId}">${iconSvg("info", { size: 16 })}<span>${escapeHtml(t("whyMatch", lang))}</span></button>`
          : ""
      }
    </div>
    <h3 class="scheme-title">${escapeHtml(scheme.scheme_name)}</h3>
    ${benefitLine ? `<p class="scheme-benefit">${escapeHtml(benefitLine)}</p>` : ""}
    ${
      whyFacts.length
        ? `<div id="${whyId}" class="why-panel" hidden><ul class="why-list">${whyFacts.map((f) => `<li>${escapeHtml(f)}</li>`).join("")}</ul></div>`
        : ""
    }
    ${
      docs.length
        ? `<div class="scheme-block">
            <h4 class="scheme-block-title">${escapeHtml(t("docsTitle", lang))}</h4>
            <ul class="docs-list">
              ${firstDocs.map((d) => `<li>${iconSvg("check", { size: 18 })}<span>${escapeHtml(d)}</span></li>`).join("")}
            </ul>
            ${
              extraDocs.length
                ? `<ul id="${extraDocsId}" class="docs-list" hidden>
                    ${extraDocs.map((d) => `<li>${iconSvg("check", { size: 18 })}<span>${escapeHtml(d)}</span></li>`).join("")}
                  </ul>
                  <button type="button" class="inline-action-btn docs-more-btn" aria-expanded="false" aria-controls="${extraDocsId}">${escapeHtml(t("showAllDocs", lang, { n: extraDocs.length }))}</button>`
                : ""
            }
            <div class="docs-tools">
              <a class="inline-action-btn" href="${escapeHtml(waHref)}" target="_blank" rel="noopener noreferrer">
                ${iconSvg("share-2", { size: 18 })}
                <span>${escapeHtml(t("shareWhatsApp", lang))}</span>
              </a>
              <button type="button" class="inline-action-btn print-checklist-btn">
                ${iconSvg("printer", { size: 18 })}
                <span>${escapeHtml(t("printChecklist", lang))}</span>
              </button>
            </div>
          </div>`
        : ""
    }
    ${
      applyParts.length
        ? `<div class="scheme-block">
            <button type="button" class="inline-action-btn apply-toggle" aria-expanded="false" aria-controls="${applyId}">
              <span>${escapeHtml(t("applyStepsTitle", lang))}</span>
              ${iconSvg("chevron-down", { size: 18 })}
            </button>
            <div id="${applyId}" class="apply-panel" hidden>
              ${applyParts.map((p) => `<p>${escapeHtml(p)}</p>`).join("")}
            </div>
          </div>`
        : ""
    }
    ${
      officialUrl || ministry
        ? `<div class="scheme-footer">
            ${
              officialUrl
                ? `<a class="outlined-btn" href="${escapeHtml(officialUrl)}" target="_blank" rel="noopener noreferrer">
                    <span>${escapeHtml(t("applyOfficial", lang))}</span>
                    ${iconSvg("external-link", { size: 18 })}
                  </a>`
                : `<span></span>`
            }
            ${ministry ? `<p class="scheme-source">${escapeHtml(t("sourceLabel", lang))}: ${escapeHtml(ministry)}</p>` : ""}
          </div>`
        : ""
    }
  `;

  const whyBtn = card.querySelector(".why-toggle");
  const whyPanel = card.querySelector(`#${whyId}`);
  whyBtn?.addEventListener("click", () => {
    const nextOpen = whyPanel.hidden;
    whyPanel.hidden = !nextOpen;
    whyBtn.setAttribute("aria-expanded", String(nextOpen));
  });

  const docsMoreBtn = card.querySelector(".docs-more-btn");
  const extraDocsList = card.querySelector(`#${extraDocsId}`);
  docsMoreBtn?.addEventListener("click", () => {
    const nextOpen = extraDocsList.hidden;
    extraDocsList.hidden = !nextOpen;
    docsMoreBtn.setAttribute("aria-expanded", String(nextOpen));
    docsMoreBtn.textContent = nextOpen
      ? t("hideExtraDocs", lang)
      : t("showAllDocs", lang, { n: extraDocs.length });
  });

  const applyBtn = card.querySelector(".apply-toggle");
  const applyPanel = card.querySelector(`#${applyId}`);
  applyBtn?.addEventListener("click", () => {
    const nextOpen = applyPanel.hidden;
    applyPanel.hidden = !nextOpen;
    applyBtn.setAttribute("aria-expanded", String(nextOpen));
  });

  const printBtn = card.querySelector(".print-checklist-btn");
  printBtn?.addEventListener("click", () => {
    document.querySelectorAll(".scheme-card.is-print-target").forEach((el) => el.classList.remove("is-print-target"));
    card.classList.add("is-print-target");
    document.body.classList.add("print-single-scheme");
    const cleanup = () => {
      document.body.classList.remove("print-single-scheme");
      card.classList.remove("is-print-target");
      window.removeEventListener("afterprint", cleanup);
    };
    window.addEventListener("afterprint", cleanup);
    window.print();
  });

  return card;
}

function renderUnderstoodBar(profile, lang) {
  understoodBar.innerHTML = "";
  if (!profile || profile.guardrail) {
    understoodBar.hidden = true;
    return;
  }

  // Strictly only fields returned by the API (state, category, focus)
  const fields = [];
  if (profile.state) fields.push({ key: "state", label: t("understoodState", lang), value: profile.state });
  if (profile.category) fields.push({ key: "category", label: t("understoodCategory", lang), value: profile.category });
  if (profile.focus) fields.push({ key: "focus", label: t("understoodFocus", lang), value: profile.focus });

  if (!fields.length) {
    understoodBar.hidden = true;
    return;
  }

  const prefix = document.createElement("span");
  prefix.className = "understood-label";
  prefix.textContent = `${t("understoodAs", lang)}:`;
  understoodBar.appendChild(prefix);

  fields.forEach((field) => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "understood-chip";
    chip.innerHTML = `<span>${escapeHtml(field.label)}: <strong>${escapeHtml(field.value)}</strong></span>${iconSvg("pencil", { size: 15 })}`;
    chip.addEventListener("click", () => {
      const form = document.createElement("form");
      form.className = "understood-edit-form";
      form.innerHTML = `
        <input type="text" class="understood-edit-input" value="${escapeHtml(field.value)}" aria-label="${escapeHtml(field.label)}" />
        <button type="submit" class="outlined-btn">${escapeHtml(t("sendQuestion", lang))}</button>
      `;
      const input = form.querySelector("input");
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const nextVal = input.value.trim();
        const oldVal = String(field.value);
        let refined = state.lastQueryText || "";
        if (refined.toLowerCase().includes(oldVal.toLowerCase())) {
          const re = new RegExp(oldVal.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "i");
          refined = refined.replace(re, nextVal).replace(/\s+/g, " ").trim();
        } else if (nextVal) {
          refined = `${refined} ${nextVal}`.trim();
        }
        if (refined) {
          submitTextQuery(refined);
        }
      });
      chip.replaceWith(form);
      input?.focus();
    });
    understoodBar.appendChild(chip);
  });

  understoodBar.hidden = false;
}

function renderResults(data, { preserveAudio = false } = {}) {
  const lang = uiLang();
  state.mode = "results";
  state.hasAsked = true;
  state.lastResponse = data;
  if (data.query) {
    state.lastQueryText = data.query;
  }

  updateLayoutChrome();
  processingSkeletons.hidden = true;
  setMicVisualState("idle");
  setComposerInputsDisabled(false);

  // Question bubble
  const detectedCode = data.detected_lang || state.selectedLang || "en-IN";
  const detectedInfo = getLanguageInfo(detectedCode);
  const langName = detectedInfo ? detectedInfo.english : detectedCode;
  const tagSuffix = state.selectedLang ? t("selectedTag", lang) : t("detectedTag", lang);
  const qText = data.query || state.lastQueryText || "";

  questionBubble.innerHTML = `
    <div class="question-bubble">
      ${qText ? `<p class="question-text" lang="${escapeHtml(detectedCode)}">${escapeHtml(qText)}</p>` : ""}
      <div class="question-footer">
        <span class="neutral-tag">${escapeHtml(langName)} · ${escapeHtml(tagSuffix)}</span>
        <div class="question-actions">
          ${qText ? `<button type="button" id="editQuestionBtn" class="inline-action-btn">${escapeHtml(t("editQuestion", lang))}</button>` : ""}
          <button type="button" id="wrongLangBtn" class="inline-action-btn">${escapeHtml(t("wrongLanguage", lang))}</button>
        </div>
      </div>
    </div>
  `;

  questionBubble.querySelector("#editQuestionBtn")?.addEventListener("click", () => {
    queryBox.value = qText;
    autoResizeTextarea();
    updateSendButtonState();
    queryBox.focus();
  });

  const wrongLangBtn = questionBubble.querySelector("#wrongLangBtn");
  wrongLangBtn?.addEventListener("click", () => {
    openLangPopover({ trigger: wrongLangBtn, reQueryOnPick: true });
  });

  renderUnderstoodBar(data.profile, lang);

  // Answer card
  const rawAnswer = String(data.answer || "");
  const offlinePrefixMatch = rawAnswer.match(/^\[([^\]]+)\s+—\s+offline mode\]\s*/i);
  const displayAnswer = offlinePrefixMatch ? rawAnswer.slice(offlinePrefixMatch[0].length) : rawAnswer;

  if (offlinePrefixMatch) {
    answerMeta.innerHTML = `<span class="neutral-tag">${escapeHtml(t("offlineAnswerTag", lang))}</span>`;
    answerMeta.hidden = false;
  } else {
    answerMeta.innerHTML = "";
    answerMeta.hidden = true;
  }

  answerText.textContent = displayAnswer;
  answerText.setAttribute("lang", detectedCode);

  const hasAudio = Boolean(data.audio_url) || ("speechSynthesis" in window && Boolean(displayAnswer));
  audioPlayerEl.hidden = !hasAudio;
  if (!preserveAudio && hasAudio) {
    audioController.load({
      audioUrl: data.audio_url || "",
      text: displayAnswer,
      lang: detectedCode,
      autoplay: true,
    });
  }

  // Schemes
  const schemes = Array.isArray(data.schemes) ? data.schemes : [];
  schemesList.innerHTML = "";

  if (!schemes.length) {
    schemesSection.hidden = true;
    helpfulSection.hidden = true;
    resultsSection.hidden = false;
    showErrorState("noMatch");
    return;
  }

  stateCard.hidden = true;
  schemesCount.textContent = String(schemes.length);

  const initialCount = Math.min(3, schemes.length);
  for (let i = 0; i < initialCount; i += 1) {
    schemesList.appendChild(buildSchemeCard(schemes[i], i, data.profile, data.filter_tier, lang));
  }

  const remaining = schemes.length - initialCount;
  if (remaining > 0) {
    showMoreBtn.textContent = t("showMore", lang, { n: remaining });
    showMoreBtn.hidden = false;
    showMoreBtn.onclick = () => {
      for (let i = initialCount; i < schemes.length; i += 1) {
        schemesList.appendChild(buildSchemeCard(schemes[i], i, data.profile, data.filter_tier, lang));
      }
      showMoreBtn.hidden = true;
    };
  } else {
    showMoreBtn.hidden = true;
  }

  schemesSection.hidden = false;

  // Helpful feedback reset
  helpfulYesBtn.setAttribute("aria-pressed", "false");
  helpfulNoBtn.setAttribute("aria-pressed", "false");
  helpfulYesBtn.innerHTML = `${iconSvg("thumbs-up", { size: 18 })}<span>${t("helpfulYes", lang)}</span>`;
  helpfulNoBtn.innerHTML = `${iconSvg("thumbs-down", { size: 18 })}<span>${t("helpfulNo", lang)}</span>`;
  helpfulThanks.hidden = true;
  helpfulSection.hidden = false;

  resultsSection.hidden = false;
  announce(displayAnswer);
}

async function submitTextQuery(explicitText) {
  const q = (explicitText !== undefined ? explicitText : queryBox.value).trim();
  if (!q || !navigator.onLine) return;

  state.lastQueryText = q;
  state.lastQueryOrigin = "typed";
  state.lastRequest = { type: "query", payload: { query: q, lang: state.selectedLang } };

  queryBox.value = "";
  autoResizeTextarea();
  enterProcessingState();

  try {
    const data = await postQuery({
      query: q,
      lang: state.selectedLang,
      sessionId: state.sessionId,
      speakReply: true,
    });
    renderResults(data);
  } catch (_) {
    showErrorState("serverError");
  }
}

async function runVoicePipeline({ audioBlob, transcriptHint }) {
  state.lastQueryText = (transcriptHint || "").trim();
  state.lastQueryOrigin = "voice";
  state.lastRequest = {
    type: "voice",
    payload: { audioBlob, transcriptHint, lang: state.selectedLang },
  };

  enterProcessingState();

  try {
    const data = await postVoiceQuery({
      audioBlob,
      lang: state.selectedLang,
      sessionId: state.sessionId,
      transcriptHint: transcriptHint || "",
    });
    if (!data.query && (!data.schemes || !data.schemes.length)) {
      if (state.hasAsked && state.lastResponse) {
        resultsSection.hidden = false;
      }
      processingSkeletons.hidden = true;
      setMicVisualState("idle");
      setComposerInputsDisabled(false);
      showErrorState("nothingHeard");
      return;
    }
    renderResults(data);
  } catch (_) {
    showErrorState("serverError");
  }
}

async function runSample(sampleId) {
  if (!navigator.onLine) {
    showErrorState("offline");
    return;
  }
  const sample = state.samples.find((s) => s.id === sampleId);
  state.lastQueryText = sample ? sample.spoken_text : "";
  state.lastQueryOrigin = "sample";
  state.lastRequest = { type: "sample", payload: { sampleId } };

  enterProcessingState();

  try {
    const data = await postSampleVoice(sampleId, state.sessionId);
    renderResults(data);
  } catch (_) {
    showErrorState("serverError");
  }
}

async function retryLastRequest() {
  if (!state.lastRequest) return;
  if (state.lastRequest.type === "query") {
    await submitTextQuery(state.lastRequest.payload.query);
  } else if (state.lastRequest.type === "sample") {
    await runSample(state.lastRequest.payload.sampleId);
  } else if (state.lastRequest.type === "voice") {
    await runVoicePipeline(state.lastRequest.payload);
  }
}

function openSampleMenu({ focusIndex = -1 } = {}) {
  if (!state.samples.length) return;
  sampleList.hidden = false;
  sampleMenuBtn.setAttribute("aria-expanded", "true");
  if (focusIndex >= 0) {
    const items = sampleList.querySelectorAll('[role="menuitem"]');
    items[Math.min(focusIndex, items.length - 1)]?.focus();
  }
}

function closeSampleMenu({ restoreFocus = false } = {}) {
  if (sampleList.hidden) return;
  sampleList.hidden = true;
  sampleMenuBtn.setAttribute("aria-expanded", "false");
  if (restoreFocus) {
    sampleMenuBtn.focus();
  }
}

function renderSamples() {
  const lang = uiLang();
  sampleList.innerHTML = "";
  state.samples.forEach((sample) => {
    const langInfo = getLanguageInfo(sample.lang);
    const langLabel = langInfo ? langInfo.english : sample.lang;

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "sample-card";
    btn.setAttribute("role", "menuitem");
    btn.setAttribute("aria-label", `${t("playSample", lang)}: ${sample.label}`);
    btn.innerHTML = `
      <span class="sample-card-body">
        <span class="sample-meta">
          <span class="sample-title">${escapeHtml(sample.label)}</span>
          <span class="neutral-tag">${escapeHtml(langLabel)}</span>
        </span>
        <span class="sample-quote" lang="${escapeHtml(sample.lang)}">“${escapeHtml(sample.spoken_text)}”</span>
      </span>
      <span class="sample-play" aria-hidden="true">${iconSvg("play", { size: 18 })}</span>
    `;
    btn.addEventListener("click", () => {
      closeSampleMenu({ restoreFocus: false });
      runSample(sample.id);
    });
    sampleList.appendChild(btn);
  });
}

function renderLanguageGrid() {
  const lang = uiLang();
  langGrid.innerHTML = "";

  const autoBtn = document.createElement("button");
  autoBtn.type = "button";
  autoBtn.className = "lang-option is-auto";
  autoBtn.setAttribute("role", "option");
  autoBtn.setAttribute("aria-selected", String(state.selectedLang === ""));
  autoBtn.innerHTML = `
    <span class="lang-native">${escapeHtml(t("autoDetect", lang))}</span>
    <span class="lang-english">${escapeHtml(t("autoDetectDesc", lang))}</span>
  `;
  autoBtn.addEventListener("click", () => selectLanguage(""));
  langGrid.appendChild(autoBtn);

  LANGUAGES.forEach((item) => {
    const opt = document.createElement("button");
    opt.type = "button";
    opt.className = "lang-option";
    opt.setAttribute("role", "option");
    opt.setAttribute("aria-selected", String(state.selectedLang === item.code));
    opt.innerHTML = `
      <span class="lang-native" lang="${escapeHtml(item.code)}">${escapeHtml(item.native)}</span>
      <span class="lang-english">${escapeHtml(item.english)}</span>
    `;
    opt.addEventListener("click", () => selectLanguage(item.code));
    langGrid.appendChild(opt);
  });
}

function selectLanguage(code) {
  const shouldReRun = state.reQueryOnLangPick && Boolean(state.lastQueryText);
  state.selectedLang = code;
  closeLangPopover({ restoreFocus: !shouldReRun });
  applyLocaleStrings();

  if (shouldReRun) {
    submitTextQuery(state.lastQueryText);
  }
}

function openLangPopover({ trigger = langBtn, reQueryOnPick = false } = {}) {
  state.langTriggerEl = trigger;
  state.reQueryOnLangPick = reQueryOnPick;
  renderLanguageGrid();
  langPopover.hidden = false;
  langBackdrop.hidden = false;
  langBtn.setAttribute("aria-expanded", "true");
  const selectedEl = langGrid.querySelector('[aria-selected="true"]') || closeLangBtn;
  selectedEl?.focus();
}

function closeLangPopover({ restoreFocus = true } = {}) {
  if (langPopover.hidden) return;
  langPopover.hidden = true;
  langBackdrop.hidden = true;
  langBtn.setAttribute("aria-expanded", "false");
  state.reQueryOnLangPick = false;
  if (restoreFocus && state.langTriggerEl && typeof state.langTriggerEl.focus === "function") {
    state.langTriggerEl.focus();
  }
  state.langTriggerEl = null;
}

function toggleMic() {
  if (!navigator.onLine) {
    showErrorState("offline");
    return;
  }
  if (state.mode === "processing") return;

  if (recorder.isRecording) {
    recorder.stop();
    return;
  }

  audioController.stop();
  stateCard.hidden = true;
  state.mode = "listening";
  liveTranscriptEl.textContent = "";
  liveTranscriptEl.hidden = true;
  setMicVisualState("listening");
  setComposerInputsDisabled(true);
  announce(t("listeningLabel", uiLang()));
  recorder.start(state.selectedLang);
}

function resetConversation() {
  recorder.cancel();
  audioController.stop();
  state.sessionId = "web_" + Math.random().toString(36).slice(2, 10);
  state.hasAsked = false;
  state.mode = "idle";
  state.lastRequest = null;
  state.lastResponse = null;
  state.lastQueryText = "";

  queryBox.value = "";
  autoResizeTextarea();
  liveTranscriptEl.hidden = true;
  processingSkeletons.hidden = true;
  resultsSection.hidden = true;
  stateCard.hidden = true;

  updateLayoutChrome();
  closeSampleMenu({ restoreFocus: false });
  setMicVisualState("idle");
  setComposerInputsDisabled(false);
  micOrb.focus();
}

// Event wiring
micOrb.addEventListener("click", toggleMic);

queryForm.addEventListener("submit", (e) => {
  e.preventDefault();
  submitTextQuery();
});

queryBox.addEventListener("input", () => {
  autoResizeTextarea();
  updateSendButtonState();
});

queryBox.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    submitTextQuery();
  }
});

askBtn.addEventListener("mousedown", (e) => {
  // Keep #queryBox focused across mousedown->mouseup so #enterHint does not
  // collapse and shift a bottom-docked #askBtn out from under the cursor.
  if (!askBtn.disabled) {
    e.preventDefault();
  }
});

queryBox.addEventListener("focus", () => {
  if (window.matchMedia("(min-width: 768px)").matches) {
    enterHint.hidden = false;
  }
});

queryBox.addEventListener("blur", () => {
  enterHint.hidden = true;
});

langBtn.addEventListener("click", () => {
  if (langPopover.hidden) {
    openLangPopover({ trigger: langBtn, reQueryOnPick: false });
  } else {
    closeLangPopover({ restoreFocus: true });
  }
});

closeLangBtn.addEventListener("click", () => closeLangPopover({ restoreFocus: true }));
langBackdrop.addEventListener("click", () => closeLangPopover({ restoreFocus: true }));

document.addEventListener("click", (e) => {
  if (!sampleList.hidden && !sampleSection.contains(e.target)) {
    closeSampleMenu({ restoreFocus: false });
  }
});

sampleMenuBtn.addEventListener("click", () => {
  if (sampleList.hidden) {
    openSampleMenu();
  } else {
    closeSampleMenu({ restoreFocus: false });
  }
});

sampleMenuBtn.addEventListener("keydown", (e) => {
  const items = sampleList.querySelectorAll('[role="menuitem"]');
  if (e.key === "ArrowDown") {
    e.preventDefault();
    openSampleMenu({ focusIndex: 0 });
  } else if (e.key === "ArrowUp" && items.length) {
    e.preventDefault();
    openSampleMenu({ focusIndex: items.length - 1 });
  }
});

sampleList.addEventListener("keydown", (e) => {
  const items = Array.from(sampleList.querySelectorAll('[role="menuitem"]'));
  if (!items.length) return;
  const idx = items.indexOf(document.activeElement);
  if (e.key === "Escape") {
    e.preventDefault();
    closeSampleMenu({ restoreFocus: true });
  } else if (e.key === "ArrowDown") {
    e.preventDefault();
    items[(idx + 1) % items.length].focus();
  } else if (e.key === "ArrowUp") {
    e.preventDefault();
    items[(idx - 1 + items.length) % items.length].focus();
  } else if (e.key === "Home") {
    e.preventDefault();
    items[0].focus();
  } else if (e.key === "End") {
    e.preventDefault();
    items[items.length - 1].focus();
  }
});

document.addEventListener("keydown", (e) => {
  if (!sampleList.hidden && e.key === "Escape") {
    e.preventDefault();
    closeSampleMenu({ restoreFocus: true });
    return;
  }
  if (!langPopover.hidden) {
    if (e.key === "Escape") {
      e.preventDefault();
      closeLangPopover({ restoreFocus: true });
    } else if (e.key === "Tab") {
      const focusables = Array.from(langPopover.querySelectorAll("button:not([disabled])"));
      if (!focusables.length) return;
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  }
});

aboutBtn.addEventListener("click", async () => {
  if (!state.aboutModule) {
    state.aboutModule = await import("/static/js/about.js?v=20261130g");
  }
  state.aboutModule.openAboutDrawer({
    lang: uiLang(),
    healthData: state.healthData,
    trigger: aboutBtn,
  });
});

newChatBtn.addEventListener("click", resetConversation);

audioPlayBtn.addEventListener("click", () => audioController.togglePlay());
audioReplayBtn.addEventListener("click", () => audioController.replay());
audioSpeedBtn.addEventListener("click", () => audioController.toggleSpeed());
audioSeek.addEventListener("input", () => {
  audioController.seekRatio(Number(audioSeek.value) / 100);
});

function handleHelpfulClick(isYes) {
  helpfulYesBtn.setAttribute("aria-pressed", String(isYes));
  helpfulNoBtn.setAttribute("aria-pressed", String(!isYes));
  helpfulThanks.textContent = t("helpfulThanks", uiLang());
  helpfulThanks.hidden = false;
  announce(t("helpfulThanks", uiLang()));
}

helpfulYesBtn.addEventListener("click", () => handleHelpfulClick(true));
helpfulNoBtn.addEventListener("click", () => handleHelpfulClick(false));

window.addEventListener("online", () => {
  micOrb.disabled = false;
  setComposerInputsDisabled(false);
  if (state.mode === "error" && stateCard.querySelector(".state-text")?.textContent === t("offlineText", uiLang())) {
    stateCard.hidden = true;
    state.mode = state.lastResponse ? "results" : "idle";
  }
});

window.addEventListener("offline", () => {
  showErrorState("offline");
});

async function bootstrap() {
  hydrateStaticIcons();
  applyLocaleStrings();
  updateSendButtonState();

  if (!navigator.onLine) {
    showErrorState("offline");
    return;
  }

  try {
    const [healthRes, samplesRes] = await Promise.all([
      fetchDeepHealth().catch(() => null),
      fetchSamples().catch(() => null),
    ]);
    if (healthRes) {
      state.healthData = healthRes;
    }
    if (samplesRes && Array.isArray(samplesRes.samples)) {
      state.samples = samplesRes.samples;
      renderSamples();
    }
  } catch (_) {
    // Non-fatal on startup; user can still speak or type
  }
}

bootstrap();
