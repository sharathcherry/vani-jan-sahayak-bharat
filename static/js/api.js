// Backend API client module — preserves exact routes, request bodies, and response fields.

async function requestJson(url, options = {}) {
  const res = await fetch(url, options);
  if (!res.ok) {
    const err = new Error(`HTTP ${res.status}`);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

export function fetchDeepHealth() {
  return requestJson("/health/deep");
}

export function fetchSamples() {
  return requestJson("/api/samples");
}

export function postQuery({ query, lang = "", sessionId = "web_citizen", speakReply = true }) {
  return requestJson("/api/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query,
      lang,
      session_id: sessionId,
      speak_reply: speakReply,
    }),
  });
}

export function postVoiceQuery({ audioBlob, lang = "", sessionId = "web_citizen", transcriptHint = "" }) {
  const fd = new FormData();
  if (audioBlob) {
    fd.append("audio", audioBlob, "voice.webm");
  }
  fd.append("lang", lang);
  fd.append("session_id", sessionId);
  fd.append("transcript_hint", transcriptHint);
  return requestJson("/api/voice-query", {
    method: "POST",
    body: fd,
  });
}

export function postSampleVoice(sampleId, sessionId = "sample_demo") {
  const url = `/api/sample-voice/${encodeURIComponent(sampleId)}?session_id=${encodeURIComponent(sessionId)}`;
  return requestJson(url, { method: "POST" });
}
