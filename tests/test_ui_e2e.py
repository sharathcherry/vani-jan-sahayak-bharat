"""End-to-end Playwright, responsive layout, and WCAG 2.2 AA accessibility tests
for the Vani-Jan Sahayak redesigned frontend.

Runs deterministically against an ephemeral-port Uvicorn server starting
`app.main:app` with `GROQ_API_KEY=""` (and Playwright route/device mocks for
listening, error, offline, and pagination states).
"""

from __future__ import annotations

import json
import os
import re
import socket
import struct
import threading
import time
import urllib.request
import wave
from pathlib import Path
from typing import Any

import pytest
import uvicorn
from playwright.sync_api import Browser, BrowserContext, Page, expect, sync_playwright

import app.config as app_config
import app.main as app_main
import app.rag as app_rag
import app.speech as app_speech


# ---------------------------------------------------------------------------
# Helpers: Tiny deterministic silent WAV for audio player verification
# ---------------------------------------------------------------------------

def _create_silent_wav(path: Path, duration_sec: float = 0.5, sample_rate: int = 8000) -> None:
    num_frames = int(duration_sec * sample_rate)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack("<h", 0) * num_frames)


# ---------------------------------------------------------------------------
# Ephemeral-port Uvicorn server & Playwright browser fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def live_server_url():
    """Start `app.main:app` on an ephemeral 127.0.0.1 port with GROQ_API_KEY=''."""
    prev_env_groq = os.environ.get("GROQ_API_KEY")
    prev_cfg_groq = app_config.GROQ_API_KEY
    prev_speech_groq = app_speech.GROQ_API_KEY
    prev_rag_groq = app_rag.GROQ_API_KEY
    prev_main_groq = app_main.GROQ_API_KEY
    prev_tts = app_main.synthesize_speech_async

    os.environ["GROQ_API_KEY"] = ""
    app_config.GROQ_API_KEY = ""
    app_speech.GROQ_API_KEY = ""
    app_rag.GROQ_API_KEY = ""
    app_main.GROQ_API_KEY = ""

    # Deterministic local silent WAV so HTMLAudioElement has real duration without network calls
    dummy_wav_name = "pytest_e2e_silence.wav"
    dummy_wav_path = app_config.AUDIO_CACHE_DIR / dummy_wav_name
    _create_silent_wav(dummy_wav_path)

    async def _fast_mock_tts(text: str, lang_code: str = "en-IN", *, as_ogg_ptt: bool = False) -> dict[str, Any]:
        if not text or not text.strip():
            return {"filename": "", "provider": "none"}
        return {"filename": dummy_wav_name, "provider": "mock_local_wav"}

    app_main.synthesize_speech_async = _fast_mock_tts

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(128)
    port = sock.getsockname()[1]
    base_url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(
        app_main.app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        access_log=False,
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()

    deadline = time.monotonic() + 20.0
    ready = False
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=1.0) as resp:
                if resp.status == 200:
                    ready = True
                    break
        except Exception:
            time.sleep(0.1)

    if not ready:
        server.should_exit = True
        thread.join(timeout=5)
        sock.close()
        raise RuntimeError(f"Ephemeral Uvicorn server failed to start on {base_url}")

    try:
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        try:
            sock.close()
        except OSError:
            pass
        dummy_wav_path.unlink(missing_ok=True)
        app_main.synthesize_speech_async = prev_tts
        app_config.GROQ_API_KEY = prev_cfg_groq
        app_speech.GROQ_API_KEY = prev_speech_groq
        app_rag.GROQ_API_KEY = prev_rag_groq
        app_main.GROQ_API_KEY = prev_main_groq
        if prev_env_groq is None:
            os.environ.pop("GROQ_API_KEY", None)
        else:
            os.environ["GROQ_API_KEY"] = prev_env_groq


@pytest.fixture(scope="module")
def pw_browser() -> Browser:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            yield browser
        finally:
            browser.close()


@pytest.fixture()
def ui_context(pw_browser: Browser) -> BrowserContext:
    context = pw_browser.new_context(viewport={"width": 1440, "height": 900})
    try:
        yield context
    finally:
        context.close()


@pytest.fixture()
def ui_page(ui_context: BrowserContext, live_server_url: str) -> Page:
    page = ui_context.new_page()
    page.goto(live_server_url, wait_until="domcontentloaded")
    page.locator("#sampleList > *").first.wait_for(state="attached", timeout=10000)
    return page


# ---------------------------------------------------------------------------
# In-browser WCAG 2.2 AA Contrast & Typography Audit JS
# ---------------------------------------------------------------------------

WCAG_CONTRAST_AUDIT_JS = r"""
() => {
  function parseColor(str) {
    if (!str || str === 'none' || str === 'transparent') return null;
    const m = str.match(/rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s*,\s*([\d.]+))?\s*\)/i);
    if (!m) return null;
    return {
      r: parseFloat(m[1]),
      g: parseFloat(m[2]),
      b: parseFloat(m[3]),
      a: m[4] !== undefined ? parseFloat(m[4]) : 1.0,
    };
  }

  function blend(fg, bg) {
    const a = fg.a;
    return {
      r: fg.r * a + bg.r * (1 - a),
      g: fg.g * a + bg.g * (1 - a),
      b: fg.b * a + bg.b * (1 - a),
      a: 1.0,
    };
  }

  function relLuminance(c) {
    const toLin = (v) => {
      const s = v / 255.0;
      return s <= 0.04045 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * toLin(c.r) + 0.7152 * toLin(c.g) + 0.0722 * toLin(c.b);
  }

  function contrastRatio(c1, c2) {
    const l1 = relLuminance(c1);
    const l2 = relLuminance(c2);
    const lighter = Math.max(l1, l2);
    const darker = Math.min(l1, l2);
    return (lighter + 0.05) / (darker + 0.05);
  }

  function isVisuallyHidden(el, style) {
    const rect = el.getBoundingClientRect();
    if (rect.width <= 1 && rect.height <= 1 && style.overflow === 'hidden') return true;
    if (style.clip === 'rect(0px, 0px, 0px, 0px)') return true;
    if (style.clipPath && style.clipPath.includes('inset(50%)')) return true;
    return false;
  }

  function isElementVisible(el) {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      if (cur.hasAttribute('hidden')) return false;
      const st = getComputedStyle(cur);
      if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0) {
        return false;
      }
      if (isVisuallyHidden(cur, st)) return false;
      cur = cur.parentElement;
    }
    const rect = el.getBoundingClientRect();
    return rect.width > 0.5 && rect.height > 0.5;
  }

  function resolveBg(el) {
    const layers = [];
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const bg = parseColor(getComputedStyle(cur).backgroundColor);
      if (bg && bg.a > 0) layers.push(bg);
      cur = cur.parentElement;
    }
    let acc = { r: 251, g: 248, b: 243, a: 1.0 }; // #FBF8F3 page fallback
    for (let i = layers.length - 1; i >= 0; i--) {
      acc = blend(layers[i], acc);
    }
    return acc;
  }

  const textFailures = [];
  const uiFailures = [];
  let checkedTextCount = 0;
  let checkedUiCount = 0;

  // 1. Check all visible elements with direct text content
  const all = Array.from(document.body.querySelectorAll('*'));
  for (const el of all) {
    if (!isElementVisible(el)) continue;
    const hasDirectText = Array.from(el.childNodes).some(
      (n) => n.nodeType === 3 && n.textContent.trim().length > 0
    );
    if (!hasDirectText) continue;

    const st = getComputedStyle(el);
    const fgRaw = parseColor(st.color);
    if (!fgRaw) continue;
    const bg = resolveBg(el);
    const fg = fgRaw.a < 1 ? blend(fgRaw, bg) : fgRaw;

    const fontSize = parseFloat(st.fontSize);
    const fontWeight = parseInt(st.fontWeight, 10) || 400;
    const isLarge = fontSize >= 24 || (fontSize >= 18.66 && fontWeight >= 700);
    const required = isLarge ? 3.0 : 4.5;
    const ratio = contrastRatio(fg, bg);
    checkedTextCount++;

    if (ratio < required - 0.05) {
      textFailures.push({
        tag: el.tagName,
        id: el.id || '',
        cls: el.className ? String(el.className).slice(0, 50) : '',
        text: el.textContent.trim().slice(0, 40),
        ratio: Number(ratio.toFixed(2)),
        required,
        fg: st.color,
        bg: `rgb(${Math.round(bg.r)}, ${Math.round(bg.g)}, ${Math.round(bg.b)})`,
        fontSize,
        fontWeight,
      });
    }
  }

  // 2. Check interactive borders (inputs/textareas/outlined buttons) and visible SVG icons >= 3:1
  const interactive = Array.from(
    document.body.querySelectorAll('button, a, input, textarea, select, [role="button"], [role="slider"]')
  );
  for (const el of interactive) {
    if (!isElementVisible(el)) continue;
    const st = getComputedStyle(el);
    const parentBg = el.parentElement ? resolveBg(el.parentElement) : { r: 251, g: 248, b: 243, a: 1.0 };
    const ownBg = resolveBg(el);

    // Input/textarea/select boundary contrast against parent/own background
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName)) {
      let boundaryRatio = 0;
      const bw = parseFloat(st.borderTopWidth) || 0;
      const bc = parseColor(st.borderTopColor);
      if (el.tagName === 'INPUT' && el.type === 'range') {
        const ac = parseColor(st.accentColor) || parseColor(st.color);
        if (ac && ac.a > 0) {
          const effAccent = ac.a < 1 ? blend(ac, parentBg) : ac;
          boundaryRatio = contrastRatio(effAccent, parentBg);
        }
      } else if (bw >= 1 && st.borderTopStyle !== 'none' && bc && bc.a > 0) {
        const effBorder = bc.a < 1 ? blend(bc, parentBg) : bc;
        boundaryRatio = contrastRatio(effBorder, parentBg);
      } else if (el.parentElement) {
        const pSt = getComputedStyle(el.parentElement);
        const pbw = parseFloat(pSt.borderTopWidth) || 0;
        const pbc = parseColor(pSt.borderTopColor);
        const outerBg = el.parentElement.parentElement ? resolveBg(el.parentElement.parentElement) : parentBg;
        if (pbw >= 1 && pSt.borderTopStyle !== 'none' && pbc && pbc.a > 0) {
          const effPBorder = pbc.a < 1 ? blend(pbc, outerBg) : pbc;
          boundaryRatio = contrastRatio(effPBorder, outerBg);
        } else {
          boundaryRatio = contrastRatio(ownBg, outerBg);
        }
      } else {
        boundaryRatio = contrastRatio(ownBg, parentBg);
      }
      checkedUiCount++;
      if (boundaryRatio < 2.95) {
        uiFailures.push({
          kind: 'input-border',
          tag: el.tagName,
          id: el.id || '',
          ratio: Number(boundaryRatio.toFixed(2)),
          required: 3.0,
        });
      }
    }

    // SVG icons inside interactive controls
    const svgs = Array.from(el.querySelectorAll('svg'));
    for (const svg of svgs) {
      if (!isElementVisible(svg)) continue;
      const svgSt = getComputedStyle(svg);
      const strokeC = parseColor(svgSt.stroke) || parseColor(svgSt.color);
      const fillC = parseColor(svgSt.fill);
      const iconColor = (strokeC && strokeC.a > 0) ? strokeC : fillC;
      if (!iconColor || iconColor.a === 0) continue;
      const effIcon = iconColor.a < 1 ? blend(iconColor, ownBg) : iconColor;
      const ratio = contrastRatio(effIcon, ownBg);
      checkedUiCount++;
      if (ratio < 2.95) {
        uiFailures.push({
          kind: 'icon',
          parentTag: el.tagName,
          parentId: el.id || '',
          ratio: Number(ratio.toFixed(2)),
          required: 3.0,
          iconColor: `rgb(${Math.round(effIcon.r)}, ${Math.round(effIcon.g)}, ${Math.round(effIcon.b)})`,
          bg: `rgb(${Math.round(ownBg.r)}, ${Math.round(ownBg.g)}, ${Math.round(ownBg.b)})`,
        });
      }
    }
  }

  return { checkedTextCount, checkedUiCount, textFailures, uiFailures };
}
"""


def _assert_wcag_contrast(page: Page, stage: str) -> None:
    report = page.evaluate(WCAG_CONTRAST_AUDIT_JS)
    assert report["checkedTextCount"] > 0, f"[{stage}] No visible text elements audited"
    assert not report["textFailures"], f"[{stage}] Text contrast failures: {report['textFailures']}"
    assert not report["uiFailures"], f"[{stage}] UI border/icon contrast failures: {report['uiFailures']}"


def _mock_five_schemes_payload(query: str = "SC farmer crop subsidy in Telangana", lang: str = "en-IN") -> dict[str, Any]:
    return {
        "query": query,
        "search_query": query,
        "detected_lang": lang,
        "answer": (
            "Based on your details, PM-KISAN and Rythu Bandhu provide direct income support to farmers. "
            "You can apply online through the official portal or visit your nearest agriculture office with your Aadhaar and land records."
        ),
        "profile": {
            "state": "Telangana",
            "category": "loan",
            "is_for_farmers": True,
            "is_for_sc_st": True,
        },
        "filter_tier": 1,
        "engine": "local_bm25_hybrid",
        "from_cache": False,
        "audio_url": "",
        "tts_provider": "browser_speech_synthesis",
        "schemes": [
            {
                "scheme_id": "s_1",
                "scheme_name": "Pradhan Mantri Kisan Samman Nidhi (PM-KISAN)",
                "state_or_ut": "Central",
                "scheme_category": "Agriculture",
                "ministry": "Ministry of Agriculture and Farmers Welfare",
                "benefit_details": {"benefit_type": "Cash", "max_amount_inr": 6000, "frequency": "Yearly"},
                "documents_required": ["Aadhaar Card", "Land Ownership Record", "Bank Passbook", "Mobile Number"],
                "official_links": ["https://pmkisan.gov.in"],
                "text_summary": "Direct income support of Rs. 6,000 per year to eligible farmer families.",
                "text_eligibility": "Small and marginal landholding farmer families across India.",
                "text_benefits": "Rs. 6,000 per year paid in three equal instalments.",
                "text_application": "Register at the PM-KISAN portal or nearest CSC with Aadhaar and land records.",
                "score": 18.5,
            },
            {
                "scheme_id": "s_2",
                "scheme_name": "Rythu Bima Farmer Group Life Insurance",
                "state_or_ut": "Telangana",
                "scheme_category": "Agriculture",
                "ministry": "Department of Agriculture, Telangana",
                "benefit_details": {"benefit_type": "Insurance", "max_amount_inr": 500000},
                "documents_required": ["Pattadar Passbook", "Aadhaar Card", "Nominee Details"],
                "official_links": [],  # Intentionally empty: UI must NOT invent a link
                "text_summary": "Life insurance cover of Rs. 5 lakh for enrolled farmers in Telangana.",
                "text_eligibility": "Telangana farmers aged 18 to 59 years holding land passbook.",
                "text_benefits": "Rs. 5,00,000 sum assured paid to nominee.",
                "text_application": "Submit Pattadar Passbook and nominee form to local Mandal Agriculture Officer.",
                "score": 15.2,
            },
            {
                "scheme_id": "s_3",
                "scheme_name": "Pradhan Mantri Fasal Bima Yojana",
                "state_or_ut": "Central",
                "scheme_category": "Agriculture",
                "ministry": "Ministry of Agriculture",
                "benefit_details": {"benefit_type": "Insurance", "subsidy_percentage": 98.0},
                "documents_required": ["Aadhaar Card", "Sowing Certificate", "Bank Account"],
                "official_links": ["https://pmfby.gov.in"],
                "text_summary": "Crop insurance against natural calamities and yield loss.",
                "text_eligibility": "All farmers growing notified crops in notified areas.",
                "text_benefits": "Comprehensive crop loss coverage with low farmer premium.",
                "text_application": "Enroll through bank, CSC, or PMFBY portal before cut-off date.",
                "score": 12.1,
            },
            {
                "scheme_id": "s_4",
                "scheme_name": "Kisan Credit Card (KCC) Crop Loan",
                "state_or_ut": "Central",
                "scheme_category": "Loan",
                "ministry": "Department of Financial Services",
                "benefit_details": {"benefit_type": "Loan", "max_amount_inr": 300000},
                "documents_required": ["ID Proof", "Land Record", "Passport Photo"],
                "official_links": ["https://www.myscheme.gov.in/schemes/kcc"],
                "text_summary": "Short-term affordable credit for cultivation expenses.",
                "text_eligibility": "Individual and joint cultivating farmers.",
                "text_benefits": "Interest subvention up to Rs. 3 lakh.",
                "text_application": "Apply at any regional rural or public sector bank branch.",
                "score": 10.4,
            },
            {
                "scheme_id": "s_5",
                "scheme_name": "National Food Security Mission Subsidy",
                "state_or_ut": "Central",
                "scheme_category": "Agriculture",
                "ministry": "Ministry of Agriculture",
                "benefit_details": {"benefit_type": "Subsidy", "subsidy_percentage": 50.0},
                "documents_required": ["Farmer ID", "Bank Details"],
                "official_links": [],
                "text_summary": "Seed and farm equipment assistance for small farmers.",
                "text_eligibility": "Small, marginal, and SC/ST farmers.",
                "text_benefits": "Up to 50% subsidy on certified seeds and tools.",
                "text_application": "Apply through District Agriculture Office.",
                "score": 8.7,
            },
        ],
    }


# ---------------------------------------------------------------------------
# 1. Shell, REMOVE rules, Light theme, Icons & Lazy-loading
# ---------------------------------------------------------------------------

def test_shell_remove_rules_light_theme_icons_and_lazy_about(ui_context: BrowserContext, live_server_url: str):
    requested_urls: list[str] = []
    page = ui_context.new_page()
    page.on("request", lambda req: requested_urls.append(req.url))

    page.goto(live_server_url, wait_until="networkidle")
    page.locator("#sampleList > *").first.wait_for(state="attached", timeout=10000)

    # Required regression anchors (tests/test_app.py compatibility)
    assert "Vani-Jan Sahayak" in page.title() or "Vani-Jan Sahayak" in page.content()
    expect(page.locator("#micOrb")).to_be_visible()
    expect(page.locator("#sampleMenuBtn")).to_be_visible()
    expect(page.locator("#sampleList")).to_be_hidden()

    # Lazy-load check: about.js MUST NOT be requested on initial load
    assert not any("about.js" in url for url in requested_urls), (
        f"about.js was eagerly loaded on initial page load: {requested_urls}"
    )

    # Header structure: sticky, ~64px, brand tile 'वा', 'Vani', 'Jan Sahayak', #langBtn, #aboutBtn, hidden #newChatBtn
    header_info = page.evaluate("""
        () => {
            const header = document.querySelector('header');
            const st = header ? getComputedStyle(header) : null;
            const rect = header ? header.getBoundingClientRect() : null;
            return {
                exists: !!header,
                position: st ? st.position : '',
                height: rect ? rect.height : 0,
                text: header ? header.innerText : '',
            };
        }
    """)
    assert header_info["exists"]
    assert header_info["position"] in ("sticky", "fixed")
    assert 56 <= header_info["height"] <= 72, f"Unexpected header height: {header_info['height']}"
    assert "वा" in header_info["text"]
    assert "Vani" in header_info["text"]
    expect(page.locator("#langBtn")).to_be_visible()
    expect(page.locator("#aboutBtn")).to_be_visible()
    expect(page.locator("#newChatBtn")).to_be_hidden()

    # REMOVE rules: none of these removed terms or elements may render in main flow
    visible_text = page.evaluate("() => document.body.innerText")
    lower_text = visible_text.lower()
    forbidden_substrings = [
        "wispr flow",
        "wispr",
        "neural",
        "retrieval",
        "whisper",
        "zero-key",
        "1925 schemes ready",
        "1,925 schemes ready",
        "instant voice sandbox",
        "farmer subsidies",
        "student scholarships",
        "dairy & livestock",
        "pensions & women",
        "auto language & accent aware",
        "try a citizen voice",
        "run voice demo",
    ]
    for term in forbidden_substrings:
        assert term not in lower_text, f"Removed term '{term}' found in idle page text"

    # No Privacy link in footer (no /privacy route exists)
    footer_links_text = page.evaluate(
        "() => Array.from(document.querySelectorAll('footer a')).map(a => a.innerText.toLowerCase())"
    )
    assert not any("privacy" in txt for txt in footer_links_text), "Footer must not render a dead Privacy link"
    assert "scheme details can change" in lower_text

    # No always-visible waveform canvas
    assert page.locator("canvas#waveform:visible").count() == 0

    # Enter hint must NOT be permanently visible before #queryBox focus
    enter_hint = page.locator("#enterHint")
    if enter_hint.count() > 0:
        expect(enter_hint).to_be_hidden()

    # No emojis used as icons in visible UI copy
    emoji_matches = re.findall(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", visible_text)
    assert not emoji_matches, f"Emoji icons found in visible text: {emoji_matches}"

    # Lucide <svg> icons present with stroke-width="1.75"
    svg_strokes = page.evaluate("""
        () => Array.from(document.querySelectorAll('svg')).map(svg => ({
            visible: svg.getBoundingClientRect().width > 0,
            strokeWidth: svg.getAttribute('stroke-width') || getComputedStyle(svg).strokeWidth,
        }))
    """)
    visible_svgs = [s for s in svg_strokes if s["visible"]]
    assert len(visible_svgs) >= 3, "Expected visible Lucide SVG icons in header/mic/composer/samples"
    assert all(str(s["strokeWidth"]).replace("px", "") == "1.75" for s in visible_svgs), (
        f"Expected stroke-width='1.75' on Lucide icons, got: {visible_svgs}"
    )

    # Single-column light theme (#FBF8F3 background, no dark gradient hero card, saffron mic only)
    theme_info = page.evaluate("""
        () => {
            const bodySt = getComputedStyle(document.body);
            const micSt = getComputedStyle(document.getElementById('micOrb'));
            const cardsWithDarkOrGradient = Array.from(document.querySelectorAll('main section, main article, main div'))
                .filter(el => el.getBoundingClientRect().height > 40 && el.getBoundingClientRect().width > 100)
                .filter(el => {
                    const st = getComputedStyle(el);
                    if (st.backgroundImage && st.backgroundImage.includes('gradient')) return true;
                    const m = st.backgroundColor.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?/);
                    if (!m) return false;
                    const a = m[4] !== undefined ? parseFloat(m[4]) : 1;
                    if (a < 0.2) return false;
                    const lum = (0.2126 * m[1] + 0.7152 * m[2] + 0.0722 * m[3]) / 255;
                    return lum < 0.25 && el.id !== 'micOrb';
                }).length;
            return {
                bodyBg: bodySt.backgroundColor,
                bodyBgImg: bodySt.backgroundImage,
                micBg: micSt.backgroundColor,
                cardsWithDarkOrGradient,
            };
        }
    """)
    assert theme_info["bodyBg"] == "rgb(251, 248, 243)", f"Expected #FBF8F3 bg, got {theme_info['bodyBg']}"
    assert theme_info["bodyBgImg"] == "none"
    assert theme_info["cardsWithDarkOrGradient"] == 0, "Found dark or gradient card on main flow"
    assert theme_info["micBg"] == "rgb(232, 89, 12)", f"Expected saffron #E8590C mic fill, got {theme_info['micBg']}"

    # Clicking #aboutBtn triggers lazy load of about.js
    page.locator("#aboutBtn").click()
    expect(page.locator("#aboutDrawer")).to_be_visible()
    assert any("about.js" in url for url in requested_urls), (
        f"about.js was not requested after clicking #aboutBtn: {requested_urls}"
    )


# ---------------------------------------------------------------------------
# 2. Above-the-fold, Sample Cards & Responsive No-Horizontal-Scroll
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("vp", [(1440, 800), (390, 800)])
def test_above_the_fold_elements_fit_viewport(ui_context: BrowserContext, live_server_url: str, vp: tuple[int, int]):
    page = ui_context.new_page()
    page.set_viewport_size({"width": vp[0], "height": vp[1]})
    page.goto(live_server_url, wait_until="domcontentloaded")
    page.locator("#sampleList > *").first.wait_for(state="attached", timeout=10000)

    for selector in ["h1", "#micOrb", "#queryBox"]:
        loc = page.locator(selector).first
        expect(loc).to_be_visible()
        box = loc.bounding_box()
        assert box is not None, f"No bounding box for {selector} at {vp}"
        assert box["y"] >= 0
        assert box["y"] + box["height"] <= vp[1] + 1, (
            f"{selector} bottom ({box['y'] + box['height']}) exceeds viewport height {vp[1]} at {vp}"
        )

    sample_trigger = page.locator("#sampleMenuBtn")
    expect(sample_trigger).to_be_visible()
    sample_box = sample_trigger.bounding_box()
    assert sample_box is not None
    assert sample_box["y"] + sample_box["height"] <= vp[1] + 1, (
        f"Sample dropdown trigger bottom ({sample_box['y'] + sample_box['height']}) exceeds fold {vp[1]} at {vp}"
    )


def test_sample_cards_height_and_lang_attributes(ui_page: Page):
    trigger = ui_page.locator("#sampleMenuBtn")
    menu = ui_page.locator("#sampleList")
    expect(trigger).to_have_attribute("aria-expanded", "false")
    expect(menu).to_be_hidden()

    # Click opens dropdown menu with 4 accessible menu items
    trigger.click()
    expect(trigger).to_have_attribute("aria-expanded", "true")
    expect(menu).to_be_visible()

    cards = menu.locator('[role="menuitem"]')
    assert cards.count() == 4
    for i in range(4):
        card = cards.nth(i)
        box = card.bounding_box()
        assert box is not None
        assert box["height"] <= 88.5, f"Sample card {i} height {box['height']} exceeds 88px"

        # Quote inside menu item must have a lang attribute
        has_lang = card.evaluate(
            "el => !!(el.getAttribute('lang') || el.querySelector('[lang]')?.getAttribute('lang'))"
        )
        assert has_lang, f"Sample card {i} missing lang attribute on native-script quote"

    # Keyboard ArrowDown + Escape closes dropdown and returns focus to #sampleMenuBtn
    trigger.focus()
    ui_page.keyboard.press("ArrowDown")
    assert ui_page.evaluate("() => document.activeElement?.getAttribute('role')") == "menuitem"
    ui_page.keyboard.press("Escape")
    expect(menu).to_be_hidden()
    expect(trigger).to_have_attribute("aria-expanded", "false")
    assert ui_page.evaluate("() => document.activeElement?.id") == "sampleMenuBtn"


@pytest.mark.parametrize(
    "vp",
    [
        (390, 844),
        (768, 1024),
        (1440, 900),
        (320, 640),
        (720, 450),   # 200% zoom equivalent of 1440x900
        (640, 480),   # 200% zoom equivalent of 1280x960
    ],
)
def test_zero_horizontal_overflow_across_viewports_and_zoom(
    ui_context: BrowserContext, live_server_url: str, vp: tuple[int, int]
):
    page = ui_context.new_page()
    page.set_viewport_size({"width": vp[0], "height": vp[1]})
    page.route("**/api/query", lambda route: route.fulfill(
        status=200,
        content_type="application/json",
        body=json.dumps(_mock_five_schemes_payload()),
    ))
    page.goto(live_server_url, wait_until="domcontentloaded")
    page.locator("#sampleList > *").first.wait_for(state="attached", timeout=10000)

    # Idle view overflow check
    idle_dims = page.evaluate(
        "() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth })"
    )
    assert idle_dims["sw"] <= idle_dims["cw"], (
        f"Horizontal overflow in idle view at {vp}: scrollWidth={idle_dims['sw']} > clientWidth={idle_dims['cw']}"
    )

    # Results view overflow check
    page.locator("#queryBox").fill("Telangana farmer subsidy")
    page.locator("#queryBox").press("Enter")
    expect(page.locator("#resultsSection")).to_be_visible()

    res_dims = page.evaluate(
        "() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth })"
    )
    assert res_dims["sw"] <= res_dims["cw"], (
        f"Horizontal overflow in results view at {vp}: scrollWidth={res_dims['sw']} > clientWidth={res_dims['cw']}"
    )


# ---------------------------------------------------------------------------
# 3. Typography, WCAG 2.2 AA Contrast & Touch Targets
# ---------------------------------------------------------------------------

def test_typography_scale_indic_line_height_and_lang(ui_page: Page):
    typo = ui_page.evaluate("""
        () => {
            const bodyFont = parseFloat(getComputedStyle(document.body).fontSize);
            const tooSmall = [];
            const indicIssues = [];
            const indicRe = /[\\u0900-\\u0DFF]/;

            for (const el of document.body.querySelectorAll('*')) {
                if (el.hasAttribute('hidden')) continue;
                const st = getComputedStyle(el);
                if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0) continue;
                const rect = el.getBoundingClientRect();
                if (rect.width <= 1 || rect.height <= 1) continue;
                if (st.clip === 'rect(0px, 0px, 0px, 0px)') continue;

                const hasDirectText = Array.from(el.childNodes).some(
                    n => n.nodeType === 3 && n.textContent.trim().length > 0
                );
                if (!hasDirectText) continue;

                const fs = parseFloat(st.fontSize);
                if (fs < 12.99) {
                    tooSmall.push({ tag: el.tagName, id: el.id, text: el.textContent.trim().slice(0, 30), fs });
                }

                if (indicRe.test(el.textContent)) {
                    const langOwner = el.closest('[lang]');
                    const hasNonHtmlLang = !!(langOwner && langOwner !== document.documentElement);
                    const lh = parseFloat(st.lineHeight);
                    if (!hasNonHtmlLang || isNaN(lh) || lh < fs * 1.59) {
                        indicIssues.push({
                            tag: el.tagName,
                            id: el.id,
                            text: el.textContent.trim().slice(0, 30),
                            lang: langOwner ? langOwner.getAttribute('lang') : null,
                            hasNonHtmlLang,
                            fs,
                            lh,
                            ratio: lh / fs,
                        });
                    }
                }
            }
            return { bodyFont, tooSmall, indicIssues };
        }
    """)
    assert typo["bodyFont"] == 18.0, f"Expected 18px body font size, got {typo['bodyFont']}"
    assert not typo["tooSmall"], f"Elements below 13px font size: {typo['tooSmall']}"
    assert not typo["indicIssues"], f"Indic-script lang/line-height violations: {typo['indicIssues']}"


def test_wcag_contrast_across_all_views(ui_page: Page):
    # 1. Idle view & sample dropdown open
    _assert_wcag_contrast(ui_page, "idle")
    ui_page.locator("#sampleMenuBtn").click()
    expect(ui_page.locator("#sampleList")).to_be_visible()
    _assert_wcag_contrast(ui_page, "samples-menu")
    ui_page.keyboard.press("Escape")

    # 2. Language popover open
    ui_page.locator("#langBtn").click()
    expect(ui_page.locator("#langPopover")).to_be_visible()
    _assert_wcag_contrast(ui_page, "language-popover")
    ui_page.keyboard.press("Escape")

    # 3. About drawer open
    ui_page.locator("#aboutBtn").click()
    expect(ui_page.locator("#aboutDrawer")).to_be_visible()
    _assert_wcag_contrast(ui_page, "about-drawer")
    ui_page.keyboard.press("Escape")

    # 4. Results view
    ui_page.route("**/api/query", lambda route: route.fulfill(
        status=200,
        content_type="application/json",
        body=json.dumps(_mock_five_schemes_payload()),
    ))
    ui_page.locator("#queryBox").fill("Telangana farmer subsidy")
    ui_page.locator("#queryBox").press("Enter")
    expect(ui_page.locator("#resultsSection")).to_be_visible()
    _assert_wcag_contrast(ui_page, "results")

    # 5. Error state
    ui_page.unroute("**/api/query")
    ui_page.route("**/api/query", lambda route: route.fulfill(status=500, body='{"detail":"err"}'))
    ui_page.locator("#queryBox").fill("Trigger error")
    ui_page.locator("#queryBox").press("Enter")
    expect(ui_page.locator("#stateCard")).to_be_visible()
    _assert_wcag_contrast(ui_page, "error-state")


def test_touch_target_sizes_and_gaps(ui_page: Page):
    def _check_targets(container_selectors: list[str], stage: str) -> None:
        violations = ui_page.evaluate(
            """
            (selectors) => {
                const bad = [];
                for (const sel of selectors) {
                    const root = document.querySelector(sel);
                    if (!root || root.hasAttribute('hidden')) continue;
                    const stRoot = getComputedStyle(root);
                    if (stRoot.display === 'none' || stRoot.visibility === 'hidden') continue;
                    const targets = root.matches('button, a, input, textarea, [role="button"]')
                        ? [root]
                        : Array.from(root.querySelectorAll('button, a, input, textarea, [role="button"]'));
                    for (const el of targets) {
                        if (el.hasAttribute('hidden')) continue;
                        const st = getComputedStyle(el);
                        if (st.display === 'none' || st.visibility === 'hidden') continue;
                        const r = el.getBoundingClientRect();
                        if (r.width === 0 && r.height === 0) continue;
                        if (r.width < 47.5 || r.height < 47.5) {
                            bad.push({ sel, tag: el.tagName, id: el.id, text: el.innerText.trim().slice(0, 25), w: r.width, h: r.height });
                        }
                    }
                }
                return bad;
            }
            """,
            container_selectors,
        )
        assert not violations, f"[{stage}] Touch targets smaller than 48x48px: {violations}"

    # Header, mic, composer, sample trigger & open menu on idle
    _check_targets(["header", "#micOrb", "#queryBox", "#askBtn", "#sampleMenuBtn"], "idle")
    ui_page.locator("#sampleMenuBtn").click()
    expect(ui_page.locator("#sampleList")).to_be_visible()
    _check_targets(["#sampleList"], "samples-menu")
    ui_page.keyboard.press("Escape")

    # Header sibling spacing >= 8px
    header_gap_ok = ui_page.evaluate("""
        () => {
            const btns = Array.from(document.querySelectorAll('header button')).filter(b => {
                const r = b.getBoundingClientRect();
                return r.width > 0 && getComputedStyle(b).display !== 'none';
            }).sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left);
            for (let i = 1; i < btns.length; i++) {
                const gap = btns[i].getBoundingClientRect().left - btns[i - 1].getBoundingClientRect().right;
                if (gap < 7.5) return { ok: false, gap };
            }
            return { ok: true };
        }
    """)
    assert header_gap_ok["ok"], f"Header button gap < 8px: {header_gap_ok}"

    # Language popover targets
    ui_page.locator("#langBtn").click()
    expect(ui_page.locator("#langPopover")).to_be_visible()
    _check_targets(["#langPopover"], "language-popover")
    ui_page.keyboard.press("Escape")

    # About drawer targets
    ui_page.locator("#aboutBtn").click()
    expect(ui_page.locator("#aboutDrawer")).to_be_visible()
    _check_targets(["#aboutDrawer"], "about-drawer")
    ui_page.keyboard.press("Escape")

    # Results view targets
    ui_page.route("**/api/query", lambda route: route.fulfill(
        status=200,
        content_type="application/json",
        body=json.dumps(_mock_five_schemes_payload()),
    ))
    ui_page.locator("#queryBox").fill("Telangana farmer")
    ui_page.locator("#queryBox").press("Enter")
    expect(ui_page.locator("#resultsSection")).to_be_visible()
    expect_targets = ["header", "#questionBubble", "#audioPlayer", "#schemesList", "#helpfulSection"]
    _check_targets(expect_targets, "results")


# ---------------------------------------------------------------------------
# 4. Language Picker (12 languages + Auto-detect + Esc focus restoration)
# ---------------------------------------------------------------------------

def test_language_picker_12_languages_switching_and_esc_focus(ui_page: Page):
    lang_btn = ui_page.locator("#langBtn")
    popover = ui_page.locator("#langPopover")

    expect(lang_btn).to_be_visible()
    lang_btn.click()
    expect(popover).to_be_visible()

    pop_text = popover.inner_text()
    assert "Auto-detect" in pop_text

    # All 12 Indian languages in native script + English name (including Assamese as-IN)
    expected_languages = [
        ("Indian English", "English"),
        ("Hindi", "हि"),
        ("Telugu", "తెలుగు"),
        ("Tamil", "தமிழ்"),
        ("Kannada", "ಕನ್ನಡ"),
        ("Malayalam", "മലയാളം"),
        ("Marathi", "मराठी"),
        ("Bengali", "বাংলা"),
        ("Gujarati", "ગુજરાતી"),
        ("Punjabi", "ਪੰਜਾਬੀ"),
        ("Odia", "ଓଡ଼ିଆ"),
        ("Assamese", "অসমীয়া"),
    ]
    for eng_name, native_marker in expected_languages:
        assert eng_name in pop_text, f"Missing language '{eng_name}' in language picker"
        assert native_marker in pop_text, f"Missing native script '{native_marker}' for '{eng_name}'"

    # Check native script options don't clip horizontally
    clipped = popover.evaluate("""
        (el) => Array.from(el.querySelectorAll('button, [role="option"]'))
            .filter(b => b.scrollWidth > b.clientWidth + 2)
            .map(b => b.innerText)
    """)
    assert not clipped, f"Clipped language picker items: {clipped}"

    # Esc closes popover and returns focus to #langBtn
    ui_page.keyboard.press("Escape")
    expect(popover).to_be_hidden()
    assert ui_page.evaluate("() => document.activeElement?.id") == "langBtn"

    # Switch to Hindi (hi-IN)
    en_h1 = ui_page.locator("h1").inner_text()
    en_mic_label = ui_page.locator("#micLabel").inner_text()

    lang_btn.click()
    expect(popover).to_be_visible()
    popover.locator('[data-lang="hi-IN"], button:has-text("Hindi")').first.click()
    expect(popover).to_be_hidden()

    hi_h1 = ui_page.locator("h1").inner_text()
    hi_mic_label = ui_page.locator("#micLabel").inner_text()
    assert hi_h1 != en_h1 and re.search(r"[\u0900-\u097F]", hi_h1), f"Expected Hindi H1, got: {hi_h1}"
    assert hi_mic_label != en_mic_label
    assert ui_page.evaluate("() => document.documentElement.lang").startswith("hi")

    # Switch to Telugu (te-IN)
    lang_btn.click()
    expect(popover).to_be_visible()
    popover.locator('[data-lang="te-IN"], button:has-text("Telugu")').first.click()
    expect(popover).to_be_hidden()

    te_h1 = ui_page.locator("h1").inner_text()
    assert te_h1 != hi_h1 and re.search(r"[\u0C00-\u0C7F]", te_h1), f"Expected Telugu H1, got: {te_h1}"
    assert ui_page.evaluate("() => document.documentElement.lang").startswith("te")


# ---------------------------------------------------------------------------
# 5. About Drawer (Lazy-loaded, Focus-trapped, Esc returns focus)
# ---------------------------------------------------------------------------

def test_about_drawer_focus_trap_content_and_esc(ui_page: Page):
    about_btn = ui_page.locator("#aboutBtn")
    drawer = ui_page.locator("#aboutDrawer")

    about_btn.click()
    expect(drawer).to_be_visible()

    drawer_text = drawer.inner_text()
    assert "How Vani works" in drawer_text
    for step in ("Listen", "Check", "Speak back"):
        assert step in drawer_text, f"Missing step '{step}' in About drawer"

    # Facts row: scheme count (1,925 or 1925) & language count (12)
    assert "1,925" in drawer_text or "1925" in drawer_text
    assert "12" in drawer_text

    # Focus trap: focus must stay inside #aboutDrawer across repeated Tab / Shift+Tab
    inside_start = ui_page.evaluate(
        "() => document.getElementById('aboutDrawer').contains(document.activeElement)"
    )
    assert inside_start, "Focus did not move into #aboutDrawer upon opening"

    for _ in range(8):
        ui_page.keyboard.press("Tab")
        still_inside = ui_page.evaluate(
            "() => document.getElementById('aboutDrawer').contains(document.activeElement)"
        )
        assert still_inside, "Tab escaped #aboutDrawer focus trap"

    ui_page.keyboard.press("Shift+Tab")
    still_inside_shift = ui_page.evaluate(
        "() => document.getElementById('aboutDrawer').contains(document.activeElement)"
    )
    assert still_inside_shift, "Shift+Tab escaped #aboutDrawer focus trap"

    # Esc closes drawer and returns focus to #aboutBtn
    ui_page.keyboard.press("Escape")
    expect(drawer).to_be_hidden()
    assert ui_page.evaluate("() => document.activeElement?.id") == "aboutBtn"


# ---------------------------------------------------------------------------
# 6. Keyboard-only Q&A, Processing Skeletons, Results, Audio, & New Chat
# ---------------------------------------------------------------------------

def test_keyboard_only_qa_processing_results_and_new_chat(ui_page: Page):
    # Hold /api/query briefly to verify processing skeletons
    held_routes = []
    ui_page.route("**/api/query", lambda route: held_routes.append(route))

    # Tab to #queryBox using keyboard only
    reached_query_box = False
    for _ in range(20):
        ui_page.keyboard.press("Tab")
        if ui_page.evaluate("() => document.activeElement?.id") == "queryBox":
            reached_query_box = True
            break
    assert reached_query_box, "Could not reach #queryBox via keyboard Tab"

    # Enter hint should become visible when #queryBox is focused on desktop
    if ui_page.locator("#enterHint").count() > 0:
        expect(ui_page.locator("#enterHint")).to_be_visible()

    # Type query and press Enter
    ui_page.keyboard.type("I am an SC farmer in Telangana looking for crop subsidy")
    ui_page.keyboard.press("Enter")

    # Wait until fetch is intercepted and processing state renders
    ui_page.wait_for_function("() => true")
    deadline = time.monotonic() + 5.0
    while not held_routes and time.monotonic() < deadline:
        ui_page.wait_for_timeout(50)
    assert len(held_routes) == 1, "Expected /api/query request after pressing Enter"

    # Processing state: mic shows Understanding… and skeletons appear
    expect(ui_page.locator("#micLabel")).to_contain_text("Understanding")
    skeleton_count = ui_page.locator('[aria-busy="true"], .skeleton, .skeleton-card').count()
    assert skeleton_count >= 1, "Expected skeleton result cards during processing state"

    # Fulfill with 5-scheme payload (including empty official_links on 2 schemes)
    payload = _mock_five_schemes_payload("I am an SC farmer in Telangana looking for crop subsidy")
    held_routes[0].fulfill(
        status=200,
        content_type="application/json",
        body=json.dumps(payload),
    )

    # Results view visible; #newChatBtn visible; #liveAnnouncer updated
    expect(ui_page.locator("#resultsSection")).to_be_visible()
    expect(ui_page.locator("#newChatBtn")).to_be_visible()

    announcer_text = ui_page.locator("#liveAnnouncer").inner_text().strip()
    assert announcer_text != "", "Expected #liveAnnouncer aria-live='polite' update on results"

    # 1. Question bubble: transcript, detected tag, Edit, Wrong language?
    q_bubble = ui_page.locator("#questionBubble")
    expect(q_bubble).to_be_visible()
    assert "SC farmer in Telangana" in q_bubble.inner_text()
    expect(q_bubble.get_by_role("button", name=re.compile(r"edit", re.I))).to_be_visible()
    expect(q_bubble.get_by_role("button", name=re.compile(r"wrong language", re.I))).to_be_visible()

    # 2. Answer card + audio controls (play/pause, seek bar, 1x/0.75x, replay)
    answer_card = ui_page.locator("#answerCard")
    expect(answer_card).to_be_visible()
    assert "PM-KISAN" in answer_card.inner_text()

    player = ui_page.locator("#audioPlayer")
    expect(player).to_be_visible()
    expect(player.locator('input[type="range"], [role="slider"]').first).to_be_visible()
    speed_btn = player.get_by_role("button", name=re.compile(r"1x|0\.75x", re.I)).first
    expect(speed_btn).to_be_visible()
    speed_before = speed_btn.inner_text().strip()
    speed_btn.click()
    speed_after = speed_btn.inner_text().strip()
    assert speed_before != speed_after, f"Expected speed toggle between 1x and 0.75x, stayed '{speed_before}'"

    # 3. Schemes for you: top 3 shown initially + Show 2 more button
    schemes_list = ui_page.locator("#schemesList")
    expect(schemes_list).to_be_visible()
    initial_cards = schemes_list.locator("article, .scheme-card")
    assert initial_cards.count() == 3, f"Expected top 3 scheme cards initially, got {initial_cards.count()}"

    show_more = ui_page.locator("#showMoreBtn")
    expect(show_more).to_be_visible()
    assert "2" in show_more.inner_text()
    show_more.click()
    assert initial_cards.count() == 5, f"Expected 5 scheme cards after Show more, got {initial_cards.count()}"

    # Verify card contents & strict anti-hallucination rules
    first_card_text = initial_cards.nth(0).inner_text()
    assert "Central" in first_card_text
    assert "Strong match" in first_card_text or "Possible match" in first_card_text
    assert "verified on" not in first_card_text.lower(), "Must not fabricate 'verified on' date when API lacks it"
    expect(initial_cards.nth(0).locator("a:has-text('Apply on official site')")).to_be_visible()

    # Expand 'Why' toggle on first card
    why_btn = initial_cards.nth(0).get_by_role("button", name=re.compile(r"why", re.I)).first
    why_btn.click()
    assert "Telangana" in initial_cards.nth(0).inner_text() or "Farmer" in initial_cards.nth(0).inner_text()

    # Second card has official_links: [] -> MUST NOT show 'Apply on official site' or invent myscheme link
    second_card = initial_cards.nth(1)
    assert second_card.locator("a:has-text('Apply on official site')").count() == 0
    assert "myscheme.gov.in" not in second_card.inner_html().lower()

    # 4. Was this helpful?
    helpful = ui_page.locator("#helpfulSection")
    expect(helpful).to_be_visible()
    assert "Was this helpful?" in helpful.inner_text()
    assert helpful.locator("button").count() >= 2

    # 5. Docked composer mic button (~56px)
    mic_box = ui_page.locator("#micOrb").bounding_box()
    assert mic_box is not None and 48 <= mic_box["width"] <= 64

    # Edit button restores query into #queryBox and focuses it
    q_bubble.get_by_role("button", name=re.compile(r"edit", re.I)).click()
    assert "SC farmer in Telangana" in ui_page.locator("#queryBox").input_value()
    assert ui_page.evaluate("() => document.activeElement?.id") == "queryBox"

    # Wrong language? opens language picker and re-runs query on selection
    ui_page.unroute("**/api/query")
    rerun_payloads: list[dict[str, Any]] = []

    def _capture_rerun(route):
        rerun_payloads.append(route.request.post_data_json)
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(_mock_five_schemes_payload(lang="hi-IN")),
        )

    ui_page.route("**/api/query", _capture_rerun)
    q_bubble.get_by_role("button", name=re.compile(r"wrong language", re.I)).click()
    expect(ui_page.locator("#langPopover")).to_be_visible()
    with ui_page.expect_response("**/api/query"):
        ui_page.locator('#langPopover [data-lang="hi-IN"], #langPopover button:has-text("Hindi")').first.click()
    assert len(rerun_payloads) == 1 and rerun_payloads[0].get("lang") == "hi-IN"

    # New chat returns to idle view and hides #newChatBtn
    ui_page.locator("#newChatBtn").click()
    expect(ui_page.locator("#newChatBtn")).to_be_hidden()
    expect(ui_page.locator("#resultsSection")).to_be_hidden()
    expect(ui_page.locator("h1")).to_be_visible()


def test_real_backend_query_and_sample_voice_pipeline(ui_page: Page):
    # Real /api/sample-voice/telugu_farmer pipeline via Try a sample dropdown
    ui_page.locator("#sampleMenuBtn").click()
    expect(ui_page.locator("#sampleList")).to_be_visible()
    ui_page.locator("#sampleList > *").first.click()
    expect(ui_page.locator("#sampleList")).to_be_hidden()
    expect(ui_page.locator("#resultsSection")).to_be_visible(timeout=15000)
    expect(ui_page.locator("#schemesList article, #schemesList .scheme-card").first).to_be_visible()
    expect(ui_page.locator("#newChatBtn")).to_be_visible()


# ---------------------------------------------------------------------------
# 7. Listening State (mocked MediaRecorder + SpeechRecognition + Reduced Motion)
# ---------------------------------------------------------------------------

MOCK_AUDIO_CAPTURE_INIT_JS = """
(() => {
  const fakeTrack = { stop() {}, kind: 'audio' };
  const fakeStream = { getTracks: () => [fakeTrack] };
  Object.defineProperty(navigator, 'mediaDevices', {
    configurable: true,
    value: {
      getUserMedia: async () => fakeStream,
    },
  });

  window.AudioContext = class FakeAudioContext {
    createMediaStreamSource() { return { connect() {} }; }
    createAnalyser() {
      return {
        fftSize: 128,
        frequencyBinCount: 16,
        getByteFrequencyData(arr) { arr.fill(96); },
      };
    }
    close() { return Promise.resolve(); }
  };
  window.webkitAudioContext = window.AudioContext;

  window.MediaRecorder = class FakeMediaRecorder {
    constructor() {
      this.state = 'inactive';
      this.ondataavailable = null;
      this.onstop = null;
    }
    start() { this.state = 'recording'; }
    stop() {
      this.state = 'inactive';
      if (this.ondataavailable) {
        this.ondataavailable({ data: new Blob([new Uint8Array(128)], { type: 'audio/webm' }) });
      }
      if (this.onstop) {
        setTimeout(() => this.onstop(), 10);
      }
    }
  };

  window.SpeechRecognition = class FakeSpeechRecognition {
    constructor() {
      this.lang = 'en-IN';
      this.interimResults = true;
      this.continuous = true;
      this.onresult = null;
      this.onend = null;
      this.onerror = null;
    }
    start() {
      setTimeout(() => {
        if (this.onresult) {
          this.onresult({
            results: [{ 0: { transcript: 'Telangana farmer' }, isFinal: false }],
          });
        }
      }, 30);
    }
    stop() {
      if (this.onend) this.onend();
    }
  };
  window.webkitSpeechRecognition = window.SpeechRecognition;
})();
"""


@pytest.mark.parametrize("reduced_motion", ["no-preference", "reduce"])
def test_listening_state_aria_live_transcript_and_reduced_motion(
    pw_browser: Browser, live_server_url: str, reduced_motion: str
):
    ctx = pw_browser.new_context(
        viewport={"width": 1440, "height": 900},
        reduced_motion=reduced_motion,
    )
    try:
        page = ctx.new_page()
        page.add_init_script(MOCK_AUDIO_CAPTURE_INIT_JS)
        page.route("**/api/voice-query", lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(_mock_five_schemes_payload("Telangana farmer")),
        ))
        page.goto(live_server_url, wait_until="domcontentloaded")
        page.locator("#sampleList > *").first.wait_for(state="attached", timeout=10000)

        mic = page.locator("#micOrb")
        expect(mic).to_have_attribute("aria-pressed", "false")
        initial_label = (mic.get_attribute("aria-label") or "").lower()
        assert "start" in initial_label

        # Start listening
        mic.click()
        expect(mic).to_have_attribute("aria-pressed", "true")
        active_label = (mic.get_attribute("aria-label") or "").lower()
        assert "stop" in active_label and active_label != initial_label

        expect(page.locator("#micLabel")).to_contain_text("Listening")
        expect(page.locator("#micLabel")).to_contain_text(re.compile(r"\d+:\d{2}"))
        expect(page.locator("#liveTranscript")).to_contain_text("Telangana farmer")
        expect(page.locator("#queryBox")).to_be_disabled()

        if reduced_motion == "reduce":
            anim_name = mic.evaluate("el => getComputedStyle(el).animationName")
            assert anim_name in ("none", ""), f"Expected static ring under reduced-motion, got animation: {anim_name}"

        # Stop listening -> submits voice query and shows results
        mic.click()
        expect(page.locator("#resultsSection")).to_be_visible()
    finally:
        ctx.close()


# ---------------------------------------------------------------------------
# 8. Five Designed Error & Status States
# ---------------------------------------------------------------------------

def test_state_mic_blocked(ui_context: BrowserContext, live_server_url: str):
    page = ui_context.new_page()
    page.add_init_script("""
        (() => {
            delete window.SpeechRecognition;
            delete window.webkitSpeechRecognition;
            Object.defineProperty(navigator, 'mediaDevices', {
                configurable: true,
                value: {
                    getUserMedia: async () => {
                        throw new DOMException('Permission denied', 'NotAllowedError');
                    },
                },
            });
        })();
    """)
    page.goto(live_server_url, wait_until="domcontentloaded")
    page.locator("#sampleList > *").first.wait_for(state="attached", timeout=10000)

    page.locator("#micOrb").click()
    state_card = page.locator("#stateCard")
    expect(state_card).to_be_visible()
    assert "Vani can't hear you yet. Allow the microphone in your browser, or type below." in state_card.inner_text()

    how_btn = state_card.get_by_role("button", name=re.compile(r"how to allow", re.I))
    expect(how_btn).to_be_visible()
    how_btn.click()
    expect(page.locator("#queryBox")).to_be_enabled()
    assert page.evaluate("() => document.activeElement?.id") == "queryBox"


def test_state_nothing_heard(ui_context: BrowserContext, live_server_url: str):
    page = ui_context.new_page()
    # Mock mic without SpeechRecognition so /api/voice-query runs with empty transcript
    page.add_init_script("""
        (() => {
            delete window.SpeechRecognition;
            delete window.webkitSpeechRecognition;
            const fakeTrack = { stop() {}, kind: 'audio' };
            Object.defineProperty(navigator, 'mediaDevices', {
                configurable: true,
                value: { getUserMedia: async () => ({ getTracks: () => [fakeTrack] }) },
            });
            window.AudioContext = class {
                createMediaStreamSource() { return { connect() {} }; }
                createAnalyser() { return { fftSize: 128, frequencyBinCount: 8, getByteFrequencyData() {} }; }
                close() { return Promise.resolve(); }
            };
            window.MediaRecorder = class {
                start() {}
                stop() {
                    if (this.ondataavailable) this.ondataavailable({ data: new Blob([new Uint8Array(64)], { type: 'audio/webm' }) });
                    if (this.onstop) setTimeout(() => this.onstop(), 10);
                }
            };
        })();
    """)
    page.route("**/api/voice-query", lambda route: route.fulfill(
        status=200,
        content_type="application/json",
        body=json.dumps({
            "query": "",
            "detected_lang": "en-IN",
            "stt_provider": "empty_audio",
            "key_not_set": False,
            "answer": "",
            "schemes": [],
            "audio_url": "",
        }),
    ))
    page.goto(live_server_url, wait_until="domcontentloaded")
    page.locator("#sampleList > *").first.wait_for(state="attached", timeout=10000)

    page.locator("#micOrb").click()
    expect(page.locator("#micOrb")).to_have_attribute("aria-pressed", "true")
    page.locator("#micOrb").click()

    state_card = page.locator("#stateCard")
    expect(state_card).to_be_visible()
    assert "We didn't catch that. Try again, closer to the phone." in state_card.inner_text()
    expect(state_card.get_by_role("button", name=re.compile(r"try again", re.I))).to_be_visible()


def test_state_no_match(ui_page: Page):
    ui_page.route("**/api/query", lambda route: route.fulfill(
        status=200,
        content_type="application/json",
        body=json.dumps({
            "query": "xyzzyx unmatched request",
            "detected_lang": "en-IN",
            "answer": "No matching welfare scheme found.",
            "schemes": [],
            "profile": {},
            "filter_tier": 0,
            "audio_url": "",
        }),
    ))
    ui_page.locator("#queryBox").fill("xyzzyx unmatched request")
    ui_page.locator("#queryBox").press("Enter")

    state_card = ui_page.locator("#stateCard")
    expect(state_card).to_be_visible()
    assert "No scheme matched yet." in state_card.inner_text()
    chips = state_card.locator("button")
    assert 1 <= chips.count() <= 2, f"Expected 1-2 follow-up chips on no match, got {chips.count()}"


def test_state_server_error_and_retry(ui_page: Page):
    calls = {"count": 0}

    def _route_handler(route):
        calls["count"] += 1
        if calls["count"] == 1:
            route.fulfill(status=500, content_type="application/json", body='{"detail":"Server failure"}')
        else:
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(_mock_five_schemes_payload("Telangana farmer")),
            )

    ui_page.route("**/api/query", _route_handler)
    ui_page.locator("#queryBox").fill("Telangana farmer")
    ui_page.locator("#queryBox").press("Enter")

    state_card = ui_page.locator("#stateCard")
    expect(state_card).to_be_visible()
    assert "Something went wrong on our side." in state_card.inner_text()

    retry_btn = state_card.get_by_role("button", name=re.compile(r"try again", re.I))
    expect(retry_btn).to_be_visible()
    retry_btn.click()

    expect(ui_page.locator("#resultsSection")).to_be_visible()
    assert calls["count"] == 2


def test_state_offline(ui_context: BrowserContext, ui_page: Page):
    ui_context.set_offline(True)
    ui_page.evaluate("() => window.dispatchEvent(new Event('offline'))")

    state_card = ui_page.locator("#stateCard")
    expect(state_card).to_be_visible()
    assert "You're offline. Reconnect to ask Vani." in state_card.inner_text()
    expect(ui_page.locator("#queryBox")).to_be_disabled()

    ui_context.set_offline(False)
    ui_page.evaluate("() => window.dispatchEvent(new Event('online'))")
    expect(ui_page.locator("#queryBox")).to_be_enabled()


def test_send_button_click_in_docked_results_mode(ui_page: Page):
    """Clicking #askBtn with a pointer while #queryBox is focused on desktop must submit."""
    ui_page.set_viewport_size({"width": 1440, "height": 900})
    queries_seen: list[str] = []

    def _route_handler(route):
        payload = json.loads(route.request.post_data or "{}")
        queries_seen.append(payload.get("query", ""))
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(_mock_five_schemes_payload(payload.get("query", ""))),
        )

    ui_page.route("**/api/query", _route_handler)

    # First query switches layout to docked results mode
    ui_page.locator("#queryBox").fill("Telangana farmer subsidy")
    ui_page.locator("#queryBox").press("Enter")
    expect(ui_page.locator("#resultsSection")).to_be_visible()

    # Focus + fill in docked desktop mode shows #enterHint; clicking #askBtn must still submit
    ui_page.locator("#queryBox").click()
    ui_page.locator("#queryBox").fill("student scholarship Telangana")
    expect(ui_page.locator("#enterHint")).to_be_visible()
    ui_page.locator("#askBtn").click()

    deadline = time.monotonic() + 5.0
    while len(queries_seen) < 2 and time.monotonic() < deadline:
        ui_page.wait_for_timeout(50)

    assert queries_seen == ["Telangana farmer subsidy", "student scholarship Telangana"]
    expect(ui_page.locator("#questionBubble")).to_contain_text("student scholarship Telangana")
    expect(ui_page.locator("#enterHint")).to_be_hidden()
