"""Generate a 10-slide Civic Editorial Pitch Deck PDF for Vani-Jan Sahayak.

Combines:
- Real catalog analytics rendered via Matplotlib directly from data/schemes_catalog.json.gz
- Live UI screenshots captured from the running Vani-Jan Sahayak web app (or ephemeral local server)
- Selectable vector PDF typography (Fraunces + Plus Jakarta Sans + JetBrains Mono + Indic Noto Sans)
- 16:9 viewport-fitted slides (13.333in x 7.5in) matching the #FBF8F3 / #14213D / #E8590C brand system
"""

from __future__ import annotations

import base64
import collections
import gzip
import io
import json
import os
import socket
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent
CATALOG_PATH = ROOT_DIR / "data" / "schemes_catalog.json.gz"
PDF_PATH = ROOT_DIR / "Vani-Jan_Sahayak_Pitch_Deck.pdf"

# Brand tokens synchronized with static/css/tokens.css
BG_IVORY = "#FBF8F3"
SURFACE_WHITE = "#FFFFFF"
NAVY_INK = "#14213D"
MUTED_SLATE = "#5B6475"
BORDER_SAND = "#E7E1D6"
TERRACOTTA = "#E8590C"
TERRACOTTA_DEEP = "#C2410C"
TERRACOTTA_SOFT = "#FFF1E8"
EMERALD = "#166534"
EMERALD_SOFT = "#E7F5EC"
AMBER = "#D97706"


def load_catalog_stats() -> dict[str, Any]:
    """Compute real counts from the bundled 1,925-scheme gzipped JSON catalog."""
    with gzip.open(CATALOG_PATH, "rt", encoding="utf-8") as gz:
        schemes: list[dict[str, Any]] = json.load(gz)

    total = len(schemes)
    levels = collections.Counter(s.get("scheme_level") or "Other" for s in schemes)
    categories = collections.Counter(s.get("scheme_category") or "Other" for s in schemes)

    docs_count = sum(1 for s in schemes if s.get("documents_required"))
    links_count = sum(1 for s in schemes if s.get("official_links"))

    online_only = offline_only = hybrid_mode = other_mode = 0
    for s in schemes:
        modes = [str(m).lower() for m in (s.get("application_mode") or [])]
        has_on = any("online" in m for m in modes)
        has_off = any("offline" in m or "manual" in m or "plain paper" in m for m in modes)
        if has_on and has_off:
            hybrid_mode += 1
        elif has_on:
            online_only += 1
        elif has_off:
            offline_only += 1
        else:
            other_mode += 1

    beneficiaries = {
        "Students": sum(1 for s in schemes if s.get("is_for_students")),
        "Women & Girls": sum(1 for s in schemes if s.get("is_for_women")),
        "SC / ST Citizens": sum(1 for s in schemes if s.get("is_for_sc_st")),
        "Disabled / Divyang": sum(1 for s in schemes if s.get("is_for_disabled")),
        "Farmers": sum(1 for s in schemes if s.get("is_for_farmers")),
    }

    distinct_states = len({s.get("state_or_ut") for s in schemes if s.get("state_or_ut")})

    return {
        "total": total,
        "levels": dict(levels),
        "top_categories": categories.most_common(7),
        "docs_count": docs_count,
        "links_count": links_count,
        "online_only": online_only,
        "offline_only": offline_only,
        "hybrid_mode": hybrid_mode,
        "other_mode": other_mode,
        "beneficiaries": beneficiaries,
        "distinct_states": distinct_states,
    }


def _fig_to_data_uri(fig: plt.Figure) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=240, facecolor=fig.get_facecolor(), bbox_inches="tight", pad_inches=0.1)
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def build_problem_chart_uri(stats: dict[str, Any]) -> str:
    """Matplotlib figure: Federal Fragmentation + Application Reality across 1,925 schemes."""
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Segoe UI", "Arial"]

    fig = plt.figure(figsize=(6.4, 4.65), facecolor=SURFACE_WHITE)
    gs = fig.add_gridspec(2, 1, height_ratios=[1.0, 1.9], hspace=0.50)

    total = stats["total"]
    state_cnt = stats["levels"].get("State", 0)
    central_cnt = stats["levels"].get("Central", 0)
    ut_cnt = stats["levels"].get("UT", 0)

    # Panel 1: 100% Horizontal stacked bar of scheme levels
    ax1 = fig.add_subplot(gs[0])
    ax1.set_facecolor(SURFACE_WHITE)
    ax1.barh([0], [state_cnt], color=NAVY_INK, height=0.56, edgecolor=SURFACE_WHITE, linewidth=1.8)
    ax1.barh([0], [central_cnt], left=[state_cnt], color=TERRACOTTA, height=0.56, edgecolor=SURFACE_WHITE, linewidth=1.8)
    ax1.barh([0], [ut_cnt], left=[state_cnt + central_cnt], color=AMBER, height=0.56, edgecolor=SURFACE_WHITE, linewidth=1.8)

    ax1.text(state_cnt / 2, 0, f"State: {state_cnt:,}\n({state_cnt/total*100:.1f}%)", ha="center", va="center", color="white", fontsize=8.8, fontweight="bold")
    ax1.text(state_cnt + central_cnt / 2, 0, f"Central: {central_cnt}\n({central_cnt/total*100:.1f}%)", ha="center", va="center", color="white", fontsize=8.3, fontweight="bold")
    ax1.text(state_cnt + central_cnt + ut_cnt / 2, 0, f"UT: {ut_cnt}\n({ut_cnt/total*100:.1f}%)", ha="center", va="center", color="white", fontsize=7.9, fontweight="bold")

    ax1.set_xlim(0, total)
    ax1.set_ylim(-0.46, 0.52)
    ax1.axis("off")
    ax1.set_title(
        f"1. Jurisdiction Split Across {stats['distinct_states']} State / UT / Central Tags ({total:,} Schemes)",
        loc="left",
        fontsize=10.2,
        fontweight="bold",
        color=NAVY_INK,
        pad=8,
    )

    # Panel 2: Citizen Barriers & Application Reality
    ax2 = fig.add_subplot(gs[1])
    ax2.set_facecolor(SURFACE_WHITE)
    labels = [
        "Offline / Paper-Only",
        "Online-Only Mode",
        "Direct Portal URL Listed",
        "Require Doc Checklist",
    ]
    values = [
        stats["offline_only"],
        stats["online_only"],
        stats["links_count"],
        stats["docs_count"],
    ]
    colors = [TERRACOTTA, "#64748B", "#334155", NAVY_INK]

    bars = ax2.barh(labels, values, color=colors, height=0.56)
    for bar, val in zip(bars, values):
        pct = val / total * 100
        ax2.text(
            val + 28,
            bar.get_y() + bar.get_height() / 2,
            f"{val:,}  ({pct:.1f}%)",
            va="center",
            ha="left",
            fontsize=8.8,
            fontweight="bold",
            color=NAVY_INK if val != stats["offline_only"] else TERRACOTTA_DEEP,
        )

    ax2.set_xlim(0, total * 1.24)
    ax2.set_xticks([0, 500, 1000, 1500, total])
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.spines["bottom"].set_color(BORDER_SAND)
    ax2.spines["left"].set_color(BORDER_SAND)
    ax2.tick_params(axis="y", labelsize=8.8, colors=NAVY_INK, length=0)
    ax2.tick_params(axis="x", labelsize=8, colors=MUTED_SLATE)
    ax2.xaxis.grid(True, linestyle="--", alpha=0.45, color=BORDER_SAND)
    ax2.set_axisbelow(True)
    ax2.set_title(
        f"2. Citizen Reality: Offline Forms & Document Heavy (n = {total:,})",
        loc="left",
        fontsize=10.2,
        fontweight="bold",
        color=NAVY_INK,
        pad=8,
    )

    return _fig_to_data_uri(fig)


def build_coverage_chart_uri(stats: dict[str, Any]) -> str:
    """Matplotlib figure: Beneficiary Segments & Top Categories across 1,925 schemes."""
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Segoe UI", "Arial"]

    fig = plt.figure(figsize=(6.0, 4.75), facecolor=SURFACE_WHITE)
    gs = fig.add_gridspec(2, 1, height_ratios=[1.0, 1.3], hspace=0.45)

    # Top panel: Citizen Groups
    ax1 = fig.add_subplot(gs[0])
    ax1.set_facecolor(SURFACE_WHITE)
    ben_items = list(stats["beneficiaries"].items())[::-1]
    b_labels = [k for k, _ in ben_items]
    b_vals = [v for _, v in ben_items]
    b_colors = [TERRACOTTA if lbl == "Farmers" else "#334155" for lbl in b_labels]
    b_colors[-1] = NAVY_INK

    bars1 = ax1.barh(b_labels, b_vals, color=b_colors, height=0.58)
    for bar, val in zip(bars1, b_vals):
        ax1.text(val + 14, bar.get_y() + bar.get_height() / 2, f"{val:,}", va="center", ha="left", fontsize=8.7, fontweight="bold", color=NAVY_INK)
    ax1.set_xlim(0, max(b_vals) * 1.18)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.spines["bottom"].set_color(BORDER_SAND)
    ax1.spines["left"].set_color(BORDER_SAND)
    ax1.tick_params(axis="y", labelsize=8.7, colors=NAVY_INK, length=0)
    ax1.tick_params(axis="x", labelsize=7.8, colors=MUTED_SLATE)
    ax1.xaxis.grid(True, linestyle="--", alpha=0.45, color=BORDER_SAND)
    ax1.set_axisbelow(True)
    ax1.set_title("Targeted Citizen Segments (Multi-Tag Eligible)", loc="left", fontsize=10.0, fontweight="bold", color=NAVY_INK, pad=6)

    # Bottom panel: Top 7 Welfare Categories
    ax2 = fig.add_subplot(gs[1])
    ax2.set_facecolor(SURFACE_WHITE)
    cats = stats["top_categories"][::-1]
    c_labels = [k for k, _ in cats]
    c_vals = [v for _, v in cats]
    c_colors = [TERRACOTTA if k == "Subsidy" else "#475569" for k in c_labels]
    if "Scholarship" in c_labels:
        c_colors[c_labels.index("Scholarship")] = NAVY_INK

    bars2 = ax2.barh(c_labels, c_vals, color=c_colors, height=0.6)
    for bar, val in zip(bars2, c_vals):
        ax2.text(val + 14, bar.get_y() + bar.get_height() / 2, f"{val:,}", va="center", ha="left", fontsize=8.7, fontweight="bold", color=NAVY_INK)
    ax2.set_xlim(0, max(c_vals) * 1.18)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.spines["bottom"].set_color(BORDER_SAND)
    ax2.spines["left"].set_color(BORDER_SAND)
    ax2.tick_params(axis="y", labelsize=8.7, colors=NAVY_INK, length=0)
    ax2.tick_params(axis="x", labelsize=7.8, colors=MUTED_SLATE)
    ax2.xaxis.grid(True, linestyle="--", alpha=0.45, color=BORDER_SAND)
    ax2.set_axisbelow(True)
    ax2.set_title("Top Scheme Categories in Bundled Catalog", loc="left", fontsize=10.0, fontweight="bold", color=NAVY_INK, pad=6)

    return _fig_to_data_uri(fig)


def _is_server_alive(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/health", timeout=1.2) as r:
            return r.status == 200
    except Exception:
        return False


def _start_ephemeral_server() -> tuple[str, Any, threading.Thread, socket.socket]:
    import uvicorn
    import app.main as app_main

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(64)
    port = sock.getsockname()[1]
    base_url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(app_main.app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()

    deadline = time.monotonic() + 20.0
    while time.monotonic() < deadline:
        if _is_server_alive(base_url):
            return base_url, server, thread, sock
        time.sleep(0.1)
    raise RuntimeError("Failed to boot ephemeral Vani-Jan Sahayak server for screenshot capture")


def capture_ui_screenshots(playwright_ctx: Any) -> dict[str, str]:
    """Capture live screenshots of the redesigned UI cleanly into base64 data URIs."""
    external_url = os.getenv("VANI_DECK_URL", "http://127.0.0.1:3000").rstrip("/")
    server_handle = None
    if _is_server_alive(external_url):
        base_url = external_url
    else:
        base_url, server, thread, sock = _start_ephemeral_server()
        server_handle = (server, thread, sock)

    browser = playwright_ctx.chromium.launch()
    shots: dict[str, str] = {}
    try:
        # 1. Desktop Idle (1280x780)
        p_idle = browser.new_page(viewport={"width": 1280, "height": 780}, device_scale_factor=2)
        p_idle.goto(base_url, wait_until="networkidle")
        p_idle.wait_for_timeout(250)
        shots["desktop_idle"] = "data:image/png;base64," + base64.b64encode(p_idle.screenshot(type="png")).decode("ascii")

        # 2. Desktop Samples Open (tall enough for all 4 citizen rows to display cleanly)
        p_idle.set_viewport_size({"width": 1280, "height": 1060})
        p_idle.click("#sampleMenuBtn")
        p_idle.wait_for_timeout(350)
        box = p_idle.locator("#sampleList").bounding_box()
        if box:
            clip = {
                "x": max(0, box["x"] - 10),
                "y": max(0, box["y"] - 6),
                "width": box["width"] + 20,
                "height": box["height"] + 12,
            }
            shots["samples_crop"] = "data:image/png;base64," + base64.b64encode(
                p_idle.screenshot(type="png", clip=clip)
            ).decode("ascii")
        p_idle.close()

        # 3. Desktop Results (1280x1180 so header, chips, audio player & first full scheme card clear the sticky bar)
        p_res = browser.new_page(viewport={"width": 1280, "height": 1180}, device_scale_factor=2)
        p_res.goto(base_url, wait_until="networkidle")
        p_res.fill("#queryBox", "I am an SC farmer in Telangana looking for crop subsidy")
        p_res.click("#askBtn")
        p_res.wait_for_selector("#resultsSection:not([hidden])", timeout=20000)
        p_res.wait_for_selector("#schemesList .scheme-card", timeout=20000)
        p_res.wait_for_timeout(450)
        shots["desktop_results"] = "data:image/png;base64," + base64.b64encode(p_res.screenshot(type="png")).decode("ascii")
        p_res.close()

        # 4. Mobile Results (390x844 full viewport)
        p_mob = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        p_mob.goto(base_url, wait_until="networkidle")
        p_mob.fill("#queryBox", "I am an SC farmer in Telangana looking for crop subsidy")
        p_mob.click("#askBtn")
        p_mob.wait_for_selector("#resultsSection:not([hidden])", timeout=20000)
        p_mob.wait_for_selector("#schemesList .scheme-card", timeout=20000)
        p_mob.wait_for_timeout(450)
        shots["mobile_results"] = "data:image/png;base64," + base64.b64encode(p_mob.screenshot(type="png")).decode("ascii")
        p_mob.close()
    finally:
        browser.close()
        if server_handle is not None:
            server, thread, sock = server_handle
            server.should_exit = True
            thread.join(timeout=5)
            try:
                sock.close()
            except OSError:
                pass

    return shots


def build_html_deck(stats: dict[str, Any], charts: dict[str, str], shots: dict[str, str]) -> str:
    """Assemble the 10-slide Civic Editorial HTML deck."""
    total_fmt = f"{stats['total']:,}"
    state_fmt = f"{stats['levels'].get('State', 0):,}"
    central_fmt = f"{stats['levels'].get('Central', 0):,}"
    ut_fmt = f"{stats['levels'].get('UT', 0):,}"
    offline_fmt = f"{stats['offline_only']:,}"
    docs_pct = f"{stats['docs_count'] / stats['total'] * 100:.1f}%"

    lattice_dark = (
        "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='72' height='72' viewBox='0 0 72 72' fill='none'%3E"
        "%3Ccircle cx='36' cy='36' r='22' stroke='%23273A66' stroke-width='0.95'/%3E"
        "%3Cpath d='M36 0v14M36 58v14M0 36h14M58 36h14' stroke='%23273A66' stroke-width='0.95'/%3E"
        "%3Cpath d='M36 22L50 36 36 50 22 36Z' stroke='%23273A66' stroke-width='0.85'/%3E"
        "%3Ccircle cx='0' cy='0' r='12' stroke='%23273A66' stroke-width='0.85'/%3E"
        "%3Ccircle cx='72' cy='0' r='12' stroke='%23273A66' stroke-width='0.85'/%3E"
        "%3Ccircle cx='0' cy='72' r='12' stroke='%23273A66' stroke-width='0.85'/%3E"
        "%3Ccircle cx='72' cy='72' r='12' stroke='%23273A66' stroke-width='0.85'/%3E"
        "%3C/svg%3E\")"
    )
    lattice_light = (
        "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='72' height='72' viewBox='0 0 72 72' fill='none'%3E"
        "%3Ccircle cx='36' cy='36' r='22' stroke='%23E3DAC9' stroke-width='0.85'/%3E"
        "%3Cpath d='M36 0v14M36 58v14M0 36h14M58 36h14' stroke='%23E3DAC9' stroke-width='0.85'/%3E"
        "%3Cpath d='M36 22L50 36 36 50 22 36Z' stroke='%23E3DAC9' stroke-width='0.75'/%3E"
        "%3C/svg%3E\")"
    )

    arrow_svg = (
        '<svg class="flow-arrow" width="18" height="18" viewBox="0 0 24 24" fill="none" '
        'stroke="#E8590C" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg>'
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Vani-Jan Sahayak — Pitch Deck</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link
  rel="stylesheet"
  href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=JetBrains+Mono:wght@400;500;600&family=Noto+Sans+Devanagari:wght@500;600;700&family=Noto+Sans+Tamil:wght@400;600&family=Noto+Sans+Telugu:wght@400;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap"
/>
<style>
  @page {{
    size: 13.333in 7.5in;
    margin: 0;
  }}
  :root {{
    --bg: {BG_IVORY};
    --surface: {SURFACE_WHITE};
    --sand: #F3EDE2;
    --ink: {NAVY_INK};
    --muted: {MUTED_SLATE};
    --line: {BORDER_SAND};
    --accent: {TERRACOTTA};
    --accent-deep: {TERRACOTTA_DEEP};
    --accent-soft: {TERRACOTTA_SOFT};
    --emerald: {EMERALD};
    --emerald-soft: {EMERALD_SOFT};
    --font-display: "Fraunces", Georgia, serif;
    --font-sans: "Plus Jakarta Sans", "Noto Sans Devanagari", "Noto Sans Telugu", "Noto Sans Tamil", "Segoe UI", sans-serif;
    --font-mono: "JetBrains Mono", "Cascadia Mono", Consolas, monospace;
  }}
  * {{
    box-sizing: border-box;
  }}
  html, body {{
    margin: 0;
    padding: 0;
    background: var(--bg);
    color: var(--ink);
    font-family: var(--font-sans);
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}
  .slide {{
    width: 1280px;
    height: 720px;
    padding: 36px 52px 24px 52px;
    position: relative;
    overflow: hidden;
    background: var(--bg);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    page-break-after: always;
    break-after: page;
  }}
  .slide:last-child {{
    page-break-after: auto;
    break-after: auto;
  }}
  .slide::before {{
    content: "";
    position: absolute;
    top: 0;
    right: 0;
    width: 72px;
    height: 100%;
    background-image: {lattice_light};
    background-repeat: repeat;
    opacity: 0.65;
    pointer-events: none;
  }}

  /* Cover Slide */
  .slide.cover {{
    background: var(--ink);
    color: #FBF8F3;
    padding: 38px 54px 26px 54px;
  }}
  .slide.cover::before {{
    width: 288px;
    background-image: {lattice_dark};
    opacity: 0.9;
  }}
  .cover-top {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    position: relative;
    z-index: 2;
  }}
  .brand-lockup {{
    display: inline-flex;
    align-items: center;
    gap: 12px;
  }}
  .brand-tile {{
    width: 40px;
    height: 40px;
    border-radius: 10px;
    background: var(--accent);
    color: #FFFFFF;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-family: "Noto Sans Devanagari", sans-serif;
    font-size: 20px;
    font-weight: 700;
  }}
  .brand-word {{
    font-weight: 700;
    font-size: 16.5px;
    letter-spacing: -0.01em;
    color: #FBF8F3;
  }}
  .brand-sub {{
    font-size: 13px;
    color: #CBD5E1;
    font-weight: 500;
  }}
  .event-pill {{
    background: rgba(20, 33, 61, 0.88);
    border: 1px solid rgba(255, 255, 255, 0.24);
    border-radius: 999px;
    padding: 7px 14px;
    font-size: 11.5px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #FDBA74;
  }}
  .cover-main {{
    position: relative;
    z-index: 2;
    max-width: 840px;
    margin-top: 6px;
  }}
  .cover-kicker {{
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #FDBA74;
    margin-bottom: 12px;
  }}
  .cover-title {{
    font-family: var(--font-display);
    font-size: 62px;
    line-height: 1.04;
    letter-spacing: -0.025em;
    margin: 0 0 16px 0;
    color: #FFFFFF;
  }}
  .cover-lead {{
    font-size: 20px;
    line-height: 1.48;
    color: #E2E8F0;
    margin: 0 0 22px 0;
    max-width: 740px;
  }}
  .pill-row {{
    display: flex;
    flex-wrap: nowrap;
    gap: 9px;
  }}
  .dark-pill {{
    background: rgba(255, 255, 255, 0.09);
    border: 1px solid rgba(255, 255, 255, 0.18);
    border-radius: 999px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 500;
    color: #F8FAFC;
    white-space: nowrap;
  }}
  .dark-pill strong {{
    color: #FDBA74;
  }}
  .cover-specs {{
    position: relative;
    z-index: 2;
    display: grid;
    grid-template-columns: 1.15fr 1fr 1fr;
    gap: 18px;
    border-top: 1px solid rgba(255, 255, 255, 0.16);
    padding-top: 18px;
  }}
  .spec-item {{
    background: #1B2B4E;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 12px;
    padding: 15px 17px;
  }}
  .spec-tag {{
    font-family: var(--font-mono);
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #FDBA74;
    margin-bottom: 6px;
  }}
  .spec-item p {{
    margin: 0;
    font-size: 13.5px;
    line-height: 1.46;
    color: #E2E8F0;
  }}

  /* Shared Header & Footer */
  .slide-head {{
    position: relative;
    z-index: 2;
    margin-bottom: 14px;
    padding-right: 36px;
  }}
  .kicker-row {{
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 5px;
  }}
  .kicker {{
    font-family: var(--font-mono);
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--accent-deep);
  }}
  .kicker-line {{
    height: 1px;
    width: 36px;
    background: var(--accent);
    opacity: 0.65;
  }}
  h2 {{
    font-family: var(--font-display);
    font-size: 31px;
    line-height: 1.14;
    letter-spacing: -0.02em;
    margin: 0;
    color: var(--ink);
  }}
  .slide-body {{
    position: relative;
    z-index: 2;
    flex: 1 1 auto;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 0;
    padding-top: 4px;
    padding-right: 26px;
  }}
  .footer {{
    position: relative;
    z-index: 2;
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 11.5px;
    color: var(--muted);
    border-top: 1px solid var(--line);
    padding-top: 9px;
    margin-top: 12px;
    padding-right: 26px;
  }}
  .slide.cover .footer {{
    color: #CBD5E1;
    border-top-color: rgba(255, 255, 255, 0.16);
    padding-right: 0;
  }}
  .page-num {{
    font-family: var(--font-mono);
    font-weight: 600;
  }}

  /* Crisp Elevated Cards (no corner-pinch stripes!) */
  .card {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 18px 20px;
    position: relative;
    box-shadow: 0 1px 2px rgba(20, 33, 61, 0.04), 0 6px 18px rgba(20, 33, 61, 0.04);
  }}
  .accent-rule {{
    width: 36px;
    height: 3.5px;
    border-radius: 999px;
    margin-bottom: 10px;
  }}
  .accent-rule.terracotta {{ background: var(--accent); }}
  .accent-rule.navy {{ background: var(--ink); }}
  .accent-rule.emerald {{ background: var(--emerald); }}

  .card h3 {{
    font-size: 16.5px;
    font-weight: 700;
    margin: 0 0 6px 0;
    color: var(--ink);
  }}
  .card p {{
    margin: 0;
    font-size: 13.6px;
    line-height: 1.48;
    color: #334155;
  }}
  code {{
    font-family: var(--font-mono);
    font-size: 0.87em;
    background: #F1ECE3;
    color: var(--ink);
    padding: 1px 6px;
    border-radius: 5px;
    white-space: nowrap;
  }}
  .dark-code code,
  .slide.cover code,
  .telemetry-bar code,
  .finale-band code {{
    background: rgba(255, 255, 255, 0.14);
    color: #FDBA74;
  }}

  /* Badges */
  .badge {{
    display: inline-block;
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    padding: 3.5px 9px;
    border-radius: 999px;
    margin-bottom: 8px;
  }}
  .badge-accent {{ background: var(--accent-soft); color: var(--accent-deep); }}
  .badge-navy {{ background: #E9EDF5; color: var(--ink); }}
  .badge-emerald {{ background: var(--emerald-soft); color: var(--emerald); }}

  /* Slide 2: Problem */
  .grid-problem {{
    display: grid;
    grid-template-columns: 0.92fr 1.18fr;
    gap: 24px;
    height: 100%;
    align-items: stretch;
  }}
  .problem-left {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    height: 100%;
  }}
  .stat-pair {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }}
  .stat-tile {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 14px 16px;
    box-shadow: 0 1px 2px rgba(20, 33, 61, 0.04);
  }}
  .stat-num {{
    font-family: var(--font-display);
    font-size: 34px;
    font-weight: 700;
    line-height: 1.04;
    color: var(--accent);
    margin-bottom: 5px;
  }}
  .stat-num.navy {{ color: var(--ink); }}
  .stat-desc {{
    font-size: 12.2px;
    line-height: 1.4;
    color: var(--muted);
  }}
  .numbered-list {{
    display: flex;
    flex-direction: column;
    gap: 11px;
  }}
  .numbered-item {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 13px 15px;
    display: flex;
    gap: 12px;
    align-items: flex-start;
    box-shadow: 0 1px 2px rgba(20, 33, 61, 0.03);
  }}
  .num-dot {{
    width: 24px;
    height: 24px;
    border-radius: 999px;
    background: var(--ink);
    color: #FFFFFF;
    font-family: var(--font-mono);
    font-size: 11.5px;
    font-weight: 700;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    margin-top: 2px;
  }}
  .num-dot.accent {{ background: var(--accent); }}
  .numbered-item h4 {{
    margin: 0 0 3px 0;
    font-size: 14.5px;
    font-weight: 700;
    color: var(--ink);
  }}
  .numbered-item p {{
    margin: 0;
    font-size: 12.8px;
    line-height: 1.46;
    color: #334155;
  }}

  .chart-card {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 14px 16px 11px 16px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    height: 100%;
    box-shadow: 0 1px 2px rgba(20, 33, 61, 0.04), 0 6px 18px rgba(20, 33, 61, 0.04);
  }}
  .chart-card img {{
    width: 100%;
    flex: 1 1 auto;
    max-height: 465px;
    object-fit: contain;
    display: block;
  }}
  .chart-note {{
    font-size: 11.2px;
    color: var(--muted);
    border-top: 1px solid var(--line);
    padding-top: 8px;
    margin-top: 6px;
  }}

  /* Slide 3: Solution + Dual Device Showcase */
  .grid-solution {{
    display: grid;
    grid-template-columns: 0.88fr 1.12fr;
    gap: 24px;
    height: 100%;
    align-items: stretch;
  }}
  .stack-cards {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    height: 100%;
  }}
  .device-stage {{
    position: relative;
    height: 100%;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .browser-frame {{
    width: 86%;
    background: var(--surface);
    border: 1px solid #D8CFC0;
    border-radius: 14px;
    overflow: hidden;
    box-shadow: 0 14px 34px rgba(20, 33, 61, 0.12);
  }}
  .browser-bar {{
    height: 28px;
    background: #F3EDE2;
    border-bottom: 1px solid var(--line);
    display: flex;
    align-items: center;
    padding: 0 12px;
    gap: 6px;
  }}
  .dot {{ width: 8px; height: 8px; border-radius: 999px; background: #CBD5E1; }}
  .dot.r {{ background: #F87171; }}
  .dot.y {{ background: #FBBF24; }}
  .dot.g {{ background: #34D399; }}
  .url-pill {{
    margin-left: 10px;
    font-family: var(--font-mono);
    font-size: 10.5px;
    color: var(--muted);
    background: #FFFFFF;
    padding: 2px 10px;
    border-radius: 999px;
    border: 1px solid var(--line);
  }}
  .browser-frame img {{
    width: 100%;
    height: 392px;
    object-fit: cover;
    object-position: top center;
    display: block;
  }}
  .phone-frame {{
    position: absolute;
    right: 0;
    bottom: 2px;
    width: 194px;
    background: #14213D;
    border-radius: 24px;
    padding: 7px;
    box-shadow: 0 18px 36px rgba(20, 33, 61, 0.25);
    border: 1px solid rgba(255, 255, 255, 0.18);
  }}
  .phone-screen {{
    border-radius: 18px;
    overflow: hidden;
    background: var(--bg);
  }}
  .phone-screen img {{
    width: 100%;
    height: 390px;
    object-fit: contain;
    background: var(--bg);
    display: block;
  }}
  .stage-caption {{
    width: 63%;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 11px;
    padding: 11px 14px;
    font-size: 12.2px;
    line-height: 1.44;
    color: var(--ink);
    box-shadow: 0 4px 12px rgba(20, 33, 61, 0.05);
  }}

  /* Slide 4: End-to-End Flow */
  .flow-row {{
    display: flex;
    align-items: stretch;
    gap: 8px;
  }}
  .flow-step {{
    flex: 1 1 0;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 18px 17px 16px 17px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: 0 1px 2px rgba(20, 33, 61, 0.04);
  }}
  .flow-arrow-wrap {{
    display: flex;
    align-items: center;
    justify-content: center;
    flex: 0 0 18px;
  }}
  .step-num {{
    font-family: var(--font-mono);
    font-size: 10.5px;
    font-weight: 700;
    color: var(--accent-deep);
    margin-bottom: 6px;
  }}
  .flow-step h3 {{
    font-size: 16px;
    margin: 0 0 7px 0;
    color: var(--ink);
  }}
  .flow-step p {{
    font-size: 12.8px;
    line-height: 1.46;
    color: #334155;
    margin: 0 0 12px 0;
  }}
  .step-meta {{
    font-family: var(--font-mono);
    font-size: 10.5px;
    color: var(--ink);
    background: var(--sand);
    padding: 4px 8px;
    border-radius: 6px;
    align-self: flex-start;
  }}
  .edge-heading {{
    font-family: var(--font-mono);
    font-size: 11.5px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink);
    margin: 2px 0 8px 0;
  }}
  .edge-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 14px;
  }}
  .edge-card {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 13px;
    padding: 16px 16px;
    box-shadow: 0 1px 2px rgba(20, 33, 61, 0.03);
  }}
  .edge-card h4 {{
    font-size: 14.5px;
    margin: 0 0 6px 0;
    color: var(--ink);
  }}
  .edge-card p {{
    font-size: 12.6px;
    line-height: 1.46;
    color: #334155;
    margin: 0;
  }}

  /* Slide 5: Users & TAM/SAM/SOM */
  .grid-users {{
    display: grid;
    grid-template-columns: 1.03fr 0.97fr;
    gap: 22px;
    height: 100%;
    align-items: stretch;
  }}
  .users-right {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    height: 100%;
  }}
  .persona-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    flex: 1 1 auto;
    margin-bottom: 12px;
  }}
  .persona-card {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 13px;
    padding: 15px 15px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    box-shadow: 0 1px 2px rgba(20, 33, 61, 0.03);
  }}
  .persona-card h4 {{
    font-size: 14.5px;
    margin: 0 0 5px 0;
    color: var(--ink);
  }}
  .persona-card p {{
    font-size: 12.5px;
    line-height: 1.44;
    color: #334155;
    margin: 0;
  }}
  .tam-bar {{
    background: var(--ink);
    color: #FFFFFF;
    border-radius: 13px;
    padding: 15px 17px;
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
  }}
  .tam-col {{
    border-right: 1px solid rgba(255, 255, 255, 0.16);
    padding-right: 10px;
  }}
  .tam-col:last-child {{
    border-right: none;
    padding-right: 0;
  }}
  .tam-lbl {{
    font-family: var(--font-mono);
    font-size: 10.5px;
    color: #FDBA74;
    font-weight: 600;
    letter-spacing: 0.06em;
  }}
  .tam-val {{
    font-family: var(--font-display);
    font-size: 24px;
    font-weight: 700;
    color: #FFFFFF;
    margin: 3px 0;
  }}
  .tam-sub {{
    font-size: 11.4px;
    line-height: 1.38;
    color: #CBD5E1;
  }}

  /* Slide 6: Live Walkthrough */
  .grid-walkthrough {{
    display: grid;
    grid-template-columns: 1.22fr 0.78fr;
    gap: 20px;
    height: 100%;
    align-items: stretch;
  }}
  .results-frame {{
    background: var(--bg);
    border: 1px solid #D8CFC0;
    border-radius: 14px;
    overflow: hidden;
    box-shadow: 0 12px 28px rgba(20, 33, 61, 0.1);
    display: flex;
    flex-direction: column;
    height: 100%;
  }}
  .results-frame img.main-shot {{
    width: 100%;
    flex: 1 1 auto;
    height: 492px;
    object-fit: contain;
    background: var(--bg);
    display: block;
  }}
  .right-walk {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    height: 100%;
    gap: 10px;
  }}
  .samples-card {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 10px 12px;
    box-shadow: 0 1px 2px rgba(20, 33, 61, 0.04);
  }}
  .samples-card-title {{
    font-family: var(--font-mono);
    font-size: 10.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--accent-deep);
    margin-bottom: 6px;
  }}
  .samples-card img {{
    width: 100%;
    height: 192px;
    object-fit: contain;
    background: var(--bg);
    border-radius: 8px;
    border: 1px solid var(--line);
    display: block;
  }}

  /* Slide 7: Technical Architecture */
  .arch-cols {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px;
    flex: 1 1 auto;
  }}
  .arch-card {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 19px 21px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: 0 1px 2px rgba(20, 33, 61, 0.04);
  }}
  .arch-card.cloud {{
    background: #FFFBF7;
    border-color: #F4D8C6;
  }}
  .arch-card h3 {{
    font-size: 17px;
    margin: 0 0 8px 0;
    color: var(--ink);
  }}
  .arch-row {{
    padding: 9px 0;
    border-bottom: 1px solid var(--line);
  }}
  .arch-row:last-child {{
    border-bottom: none;
    padding-bottom: 0;
  }}
  .arch-row strong {{
    display: block;
    font-size: 13.8px;
    color: var(--ink);
    margin-bottom: 2px;
  }}
  .arch-row span {{
    font-size: 12.6px;
    line-height: 1.44;
    color: #334155;
  }}
  .telemetry-bar {{
    background: var(--ink);
    color: #F8FAFC;
    border-radius: 12px;
    padding: 13px 18px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
    font-size: 12.8px;
    margin-top: 14px;
  }}
  .telemetry-bar strong {{
    color: #FDBA74;
  }}

  /* Slide 8: Dependency Table */
  .dep-table-wrap {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 14px;
    overflow: hidden;
    box-shadow: 0 1px 2px rgba(20, 33, 61, 0.04), 0 8px 22px rgba(20, 33, 61, 0.05);
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }}
  thead th {{
    background: var(--ink);
    color: #FFFFFF;
    text-align: left;
    padding: 13px 16px;
    font-size: 11.5px;
    font-weight: 700;
    letter-spacing: 0.05em;
    text-transform: uppercase;
  }}
  tbody td {{
    padding: 14px 16px;
    border-bottom: 1px solid var(--line);
    vertical-align: top;
    line-height: 1.46;
    color: #334155;
  }}
  tbody tr:nth-child(even) td {{
    background: #FCF9F4;
  }}
  tbody tr:last-child td {{
    border-bottom: none;
  }}
  .dep-name {{
    font-weight: 700;
    color: var(--ink);
    display: block;
    margin-bottom: 4px;
  }}
  .dep-chip {{
    display: inline-block;
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 600;
    padding: 2px 7px;
    border-radius: 999px;
    background: var(--emerald-soft);
    color: var(--emerald);
  }}
  .dep-note-strip {{
    background: var(--accent-soft);
    border: 1px solid #FAD7C4;
    border-radius: 10px;
    padding: 11px 16px;
    font-size: 13px;
    color: var(--ink);
  }}

  /* Slide 9: Risk & Trust */
  .grid-risk {{
    display: grid;
    grid-template-columns: 0.86fr 1.14fr;
    gap: 22px;
    height: 100%;
    align-items: stretch;
  }}
  .risk-hero-card {{
    background: var(--ink);
    color: #FFFFFF;
    border-radius: 16px;
    padding: 26px 26px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .risk-quote {{
    font-family: var(--font-display);
    font-size: 29px;
    line-height: 1.24;
    color: #FFFFFF;
    margin: 14px 0 16px 0;
  }}
  .risk-hero-card p {{
    font-size: 14.2px;
    line-height: 1.56;
    color: #CBD5E1;
    margin: 0;
  }}
  .risk-metric-box {{
    margin-top: 20px;
    padding-top: 14px;
    border-top: 1px solid rgba(255, 255, 255, 0.16);
    display: flex;
    justify-content: space-between;
    font-size: 11.8px;
    color: #FDBA74;
    font-family: var(--font-mono);
  }}
  .safeguard-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    grid-template-rows: 1fr 1fr;
    gap: 14px;
    height: 100%;
  }}
  .safeguard-card {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 18px 20px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: 0 1px 2px rgba(20, 33, 61, 0.04);
  }}
  .sg-num {{
    font-family: var(--font-mono);
    font-size: 11px;
    font-weight: 700;
    color: var(--emerald);
    margin-bottom: 6px;
  }}
  .safeguard-card.planned .sg-num {{
    color: var(--accent-deep);
  }}
  .safeguard-card h3 {{
    font-size: 16.5px;
    margin: 0 0 7px 0;
    color: var(--ink);
  }}
  .safeguard-card p {{
    font-size: 13.2px;
    line-height: 1.48;
    color: #334155;
    margin: 0 0 10px 0;
  }}
  .sg-foot {{
    padding-top: 9px;
    border-top: 1px solid var(--line);
    font-family: var(--font-mono);
    font-size: 10.5px;
    font-weight: 600;
    color: var(--muted);
  }}
  .risk-bullets {{
    margin: 16px 0 0 0;
    padding: 14px 0 0 0;
    border-top: 1px solid rgba(255, 255, 255, 0.14);
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}
  .risk-bullets li {{
    font-size: 13px;
    line-height: 1.44;
    color: #E2E8F0;
    padding-left: 14px;
    position: relative;
  }}
  .risk-bullets li::before {{
    content: "";
    position: absolute;
    left: 0;
    top: 7px;
    width: 6px;
    height: 6px;
    border-radius: 999px;
    background: var(--accent);
  }}

  /* Slide 10: Launch Plan & Finale */
  .phase-grid {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
    flex: 1 1 auto;
    margin-bottom: 14px;
  }}
  .phase-card {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 18px 19px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: 0 1px 2px rgba(20, 33, 61, 0.04);
  }}
  .phase-card h3 {{
    font-size: 17px;
    margin: 0 0 10px 0;
    color: var(--ink);
  }}
  .phase-list {{
    margin: 0;
    padding-left: 17px;
  }}
  .phase-list li {{
    font-size: 13px;
    line-height: 1.48;
    color: #334155;
    margin-bottom: 8px;
  }}
  .phase-list li:last-child {{
    margin-bottom: 0;
  }}
  .phase-target {{
    margin-top: 12px;
    padding-top: 10px;
    border-top: 1px solid var(--line);
    font-family: var(--font-mono);
    font-size: 11px;
    font-weight: 600;
    color: var(--ink);
  }}
  .finale-band {{
    background: var(--ink);
    color: #FFFFFF;
    border-radius: 14px;
    padding: 17px 20px;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px;
  }}
  .finale-col {{
    border-right: 1px solid rgba(255, 255, 255, 0.16);
    padding-right: 16px;
  }}
  .finale-col:last-child {{
    border-right: none;
    padding-right: 0;
  }}
  .finale-kicker {{
    font-family: var(--font-mono);
    font-size: 10.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #FDBA74;
    margin-bottom: 6px;
  }}
  .finale-band p {{
    margin: 0;
    font-size: 13px;
    line-height: 1.48;
    color: #E2E8F0;
  }}
</style>
</head>
<body>

<!-- SLIDE 1: COVER -->
<section class="slide cover">
  <div class="cover-top">
    <div class="brand-lockup">
      <div class="brand-tile" lang="hi">वा</div>
      <div>
        <div class="brand-word">Vani-Jan Sahayak</div>
        <div class="brand-sub">Voice-First Civic Welfare Helpline</div>
      </div>
    </div>
    <div class="event-pill">Scaler × Wispr Flow · Build for Bharat · Round 2</div>
  </div>

  <div class="cover-main">
    <div class="cover-kicker">Public Infrastructure &amp; Civic Services</div>
    <h1 class="cover-title">Speak in Your Language.<br />Claim What You Qualify For.</h1>
    <p class="cover-lead">
      Vani-Jan Sahayak turns fragmented government welfare PDFs and English-only forms into concise spoken guidance across {total_fmt} central, state, and UT schemes.
    </p>
    <div class="pill-row">
      <span class="dark-pill"><strong>12 Indian Languages</strong> · Voice &amp; Script</span>
      <span class="dark-pill"><strong>3 Channels</strong> · Web, WhatsApp &amp; IVR</span>
      <span class="dark-pill"><strong>~45 ms</strong> Local Hybrid Search</span>
      <span class="dark-pill"><strong>Zero Secrets</strong> Needed to Boot</span>
    </div>
  </div>

  <div class="cover-specs">
    <div class="spec-item">
      <div class="spec-tag">01 · Core Citizen Flow</div>
      <p>Speech input (Regional, Hinglish, or English) → Hybrid BM25 + metadata search → Spoken answer under 75 words + clickable official links.</p>
    </div>
    <div class="spec-item">
      <div class="spec-tag">02 · Bundled Knowledge Base</div>
      <p>{total_fmt} structured schemes ({state_fmt} State, {central_fmt} Central, {ut_fmt} UT) packaged in a 0.67 MB gzipped catalog.</p>
    </div>
    <div class="spec-item">
      <div class="spec-tag">03 · Instant Portability</div>
      <p>Runs locally in one command via <code>docker compose up</code> on port <code>3000</code> with built-in sample citizen voices.</p>
    </div>
  </div>

  <div class="footer">
    <span>Built by Sharath Chandra (Age 21, Telangana) · github.com/sharathcherry/vani-jan-sahayak-bharat</span>
    <span class="page-num">01 / 10</span>
  </div>
</section>

<!-- SLIDE 2: PROBLEM -->
<section class="slide">
  <div class="slide-head">
    <div class="kicker-row"><span class="kicker">01 · Problem Statement</span><span class="kicker-line"></span></div>
    <h2>Why Eligible Citizens Miss Government Welfare</h2>
  </div>
  <div class="slide-body">
    <div class="grid-problem">
      <div class="problem-left">
        <div class="stat-pair">
          <div class="stat-tile">
            <div class="stat-num">85%+</div>
            <div class="stat-desc">Indian agricultural households are smallholders (&lt; 2 ha) better served by regional voice than English portals.</div>
          </div>
          <div class="stat-tile">
            <div class="stat-num navy">{offline_fmt}</div>
            <div class="stat-desc">Catalog schemes require offline or paper applications—citizens learn rules only after visiting offices.</div>
          </div>
        </div>
        <div class="numbered-list">
          <div class="numbered-item">
            <span class="num-dot accent">1</span>
            <div>
              <h4>English-First, Fragmented Rules</h4>
              <p>Welfare eligibility spans {stats['distinct_states']} state, UT, and central portals locked inside multi-page PDFs and nested web dropdowns.</p>
            </div>
          </div>
          <div class="numbered-item">
            <span class="num-dot">2</span>
            <div>
              <h4>Mobile Script &amp; Literacy Friction</h4>
              <p>Typing Telugu, Hindi, or Tamil terms on basic smartphone keyboards is slow and error-prone for rural farmers, weavers, and seniors.</p>
            </div>
          </div>
          <div class="numbered-item">
            <span class="num-dot">3</span>
            <div>
              <h4>Middlemen &amp; Lost Daily Wages</h4>
              <p>Without upfront document checklists ({docs_pct} of schemes specify required papers), citizens pay brokers or lose half a day's pay at CSC desks.</p>
            </div>
          </div>
        </div>
      </div>

      <div class="chart-card">
        <img src="{charts['problem']}" alt="Federal split and application barriers across 1,925 schemes" />
        <div class="chart-note">
          Source: Live counts from bundled <code>data/schemes_catalog.json.gz</code> ({total_fmt} schemes; {stats['hybrid_mode']} support both online &amp; offline, {stats['other_mode']} use state portals or prescribed forms).
        </div>
      </div>
    </div>
  </div>
  <div class="footer">
    <span>Problem &amp; Empirical Evidence</span>
    <span class="page-num">02 / 10</span>
  </div>
</section>

<!-- SLIDE 3: SOLUTION & UI SHOWCASE -->
<section class="slide">
  <div class="slide-head">
    <div class="kicker-row"><span class="kicker">01 · Voice-First Solution</span><span class="kicker-line"></span></div>
    <h2>One Calm Voice Interface Across Web, WhatsApp, and Phone</h2>
  </div>
  <div class="slide-body">
    <div class="grid-solution">
      <div class="stack-cards">
        <div class="card">
          <div class="accent-rule terracotta"></div>
          <span class="badge badge-accent">Zero Forms · Speak Naturally</span>
          <h3>Explain Your Situation in 12 Indian Languages</h3>
          <p>Citizens tap the oversized Voice Orb, dictate with Wispr Flow, send a WhatsApp voice note, or call the toll-free IVR—with automatic script and language detection.</p>
        </div>
        <div class="card">
          <div class="accent-rule navy"></div>
          <span class="badge badge-navy">Audio First · Clean Speech</span>
          <h3>Grounded Answers Spoken Under 75 Words</h3>
          <p>Before playing neural audio, Vani strips Markdown and URLs and expands ₹ figures into natural spoken currency so listeners never hear raw web links read aloud.</p>
        </div>
        <div class="card">
          <div class="accent-rule emerald"></div>
          <span class="badge badge-emerald">Action Ready · Separate Links</span>
          <h3>Document Checklists &amp; Portal Cards on Screen</h3>
          <p>Structured Scheme Cards pair matching State and Central programs side by side with benefit caps, required certificates, and clickable official URLs.</p>
        </div>
      </div>

      <div class="device-stage">
        <div class="browser-frame">
          <div class="browser-bar">
            <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
            <span class="url-pill">localhost:3000 — Vani-Jan Sahayak</span>
          </div>
          <img src="{shots['desktop_idle']}" alt="Vani-Jan Sahayak desktop voice interface" />
        </div>
        <div class="stage-caption">
          <strong>WCAG 2.2 AA Redesigned UI:</strong> Warm ivory contrast, subtle civic lattice, 48px+ touch targets, verified across desktop, tablet &amp; mobile.
        </div>
        <div class="phone-frame">
          <div class="phone-screen">
            <img src="{shots['mobile_results']}" alt="Mobile responsive results view" />
          </div>
        </div>
      </div>
    </div>
  </div>
  <div class="footer">
    <span>Solution &amp; Product Craft</span>
    <span class="page-num">03 / 10</span>
  </div>
</section>

<!-- SLIDE 4: END-TO-END VOICE FLOW & EDGE CASES -->
<section class="slide">
  <div class="slide-head">
    <div class="kicker-row"><span class="kicker">01 · End-to-End Pipeline</span><span class="kicker-line"></span></div>
    <h2>How a Spoken Question Resolves Safely in Four Steps</h2>
  </div>
  <div class="slide-body">
    <div class="flow-row">
      <div class="flow-step">
        <div>
          <div class="accent-rule terracotta"></div>
          <div class="step-num">STEP 01 · VOICE INPUT</div>
          <h3>Capture &amp; Language ID</h3>
          <p>Browser mic (Web Speech / Wispr Flow), WhatsApp audio, or Twilio IVR resolves 12 Indian locales via Unicode script + model LID.</p>
        </div>
        <span class="step-meta">app/speech.py</span>
      </div>
      <div class="flow-arrow-wrap">{arrow_svg}</div>
      <div class="flow-step">
        <div>
          <div class="accent-rule navy"></div>
          <div class="step-num">STEP 02 · NORMALIZE</div>
          <h3>Typo &amp; Coreference</h3>
          <p>Resolves follow-ups ("How do I apply for it?"), fixes state typos ("telengana" → Telangana), and bridges Telugu/Hindi/Tamil keywords.</p>
        </div>
        <span class="step-meta">app/rag.py + session.py</span>
      </div>
      <div class="flow-arrow-wrap">{arrow_svg}</div>
      <div class="flow-step">
        <div>
          <div class="accent-rule navy"></div>
          <div class="step-num">STEP 03 · RETRIEVE</div>
          <h3>3-Tier Hybrid Search</h3>
          <p>Scores BM25Okapi + weighted metadata across {total_fmt} schemes with automatic relaxation, pairing State &amp; Central matches.</p>
        </div>
        <span class="step-meta">~45 ms in-process</span>
      </div>
      <div class="flow-arrow-wrap">{arrow_svg}</div>
      <div class="flow-step">
        <div>
          <div class="accent-rule terracotta"></div>
          <div class="step-num">STEP 04 · DELIVER</div>
          <h3>Clean TTS + Cards</h3>
          <p>Synthesizes grounded reply (&lt; 75 words) via Edge-TTS / Groq / Sarvam while rendering documents &amp; links on screen.</p>
        </div>
        <span class="step-meta">MP3 / OGG Opus PTT</span>
      </div>
    </div>

    <div>
      <div class="edge-heading">Built-In Edge-Case &amp; Failure Handling</div>
      <div class="edge-grid">
        <div class="edge-card">
          <span class="badge badge-emerald">Multi-Turn</span>
          <h4>Context Without Topic Bleed</h4>
          <p>Follow-ups inherit the active scheme across 12 persisted turns, while fresh queries ("UP dairy loan") cleanly reset state and language.</p>
        </div>
        <div class="edge-card">
          <span class="badge badge-navy">Empty / Noise</span>
          <h4>Honest Audio Recovery</h4>
          <p>Silent recordings or unkeyed raw uploads return HTTP 200 recovery guidance asking the user to speak closer or type—never guessing schemes.</p>
        </div>
        <div class="edge-card">
          <span class="badge badge-accent">Accents &amp; Mix</span>
          <h4>Phonetic &amp; Synonym Tolerance</h4>
          <p>Matches regional spellings (<code>gujrat</code>, <code>orissa</code>) and expands welfare terms (<code>kisan</code>, <code>bunkar</code>, <code>divyang</code>, <code>rythu</code>).</p>
        </div>
        <div class="edge-card">
          <span class="badge badge-navy">Guardrails</span>
          <h4>Injection &amp; Speech Hygiene</h4>
          <p>Blocks prompt-injection inputs deterministically and strips URLs, asterisks, and hashtags before speech synthesis runs.</p>
        </div>
      </div>
    </div>
  </div>
  <div class="footer">
    <span>End-to-End Flow &amp; Edge Cases</span>
    <span class="page-num">04 / 10</span>
  </div>
</section>

<!-- SLIDE 5: USERS & MARKET SIZING -->
<section class="slide">
  <div class="slide-head">
    <div class="kicker-row"><span class="kicker">02 · Users &amp; Addressable Reach</span><span class="kicker-line"></span></div>
    <h2>Built for India's Next 500 Million Voice-First Citizens</h2>
  </div>
  <div class="slide-body">
    <div class="grid-users">
      <div class="chart-card">
        <img src="{charts['coverage']}" alt="Catalog breakdown by citizen group and category" />
        <div class="chart-note">
          Live breakdown across all {total_fmt} schemes in <code>schemes_catalog.json.gz</code> (beneficiary flags are non-exclusive).
        </div>
      </div>

      <div class="users-right">
        <div class="persona-grid">
          <div class="persona-card">
            <span class="badge badge-accent">Telugu · te-IN</span>
            <h4>Telangana SC Farmers</h4>
            <p>Seeking crop investment, <em>Rythu Bima</em>, <em>Dalit Bandhu</em>, and drip irrigation subsidies without English portals.</p>
          </div>
          <div class="persona-card">
            <span class="badge badge-navy">Hindi · hi-IN</span>
            <h4>UP Dairy &amp; Smallholders</h4>
            <p>Checking KCC livestock loans, buffalo/cattle credit, and central <em>PM-KISAN</em> support by speaking naturally.</p>
          </div>
          <div class="persona-card">
            <span class="badge badge-emerald">Tamil · ta-IN</span>
            <h4>Handloom Weavers &amp; Artisans</h4>
            <p>Discovering <em>PM Vishwakarma</em> toolkits, working-capital credit, and state textile rebates in Tamil.</p>
          </div>
          <div class="persona-card">
            <span class="badge badge-navy">Hinglish · en-IN</span>
            <h4>First-Gen College Students</h4>
            <p>Navigating SC/ST post-matric scholarships and AICTE tuition support with clear document checklists.</p>
          </div>
        </div>

        <div class="tam-bar">
          <div class="tam-col">
            <div class="tam-lbl">TAM · ALL INDIA</div>
            <div class="tam-val">400M+</div>
            <div class="tam-sub">Welfare-eligible adults who prefer regional speech over English forms</div>
          </div>
          <div class="tam-col">
            <div class="tam-lbl">SAM · REACHABLE</div>
            <div class="tam-val">150M+</div>
            <div class="tam-sub">Rural &amp; semi-urban citizens active on WhatsApp voice &amp; mobile web</div>
          </div>
          <div class="tam-col">
            <div class="tam-lbl">SOM · YEAR 1 PILOT</div>
            <div class="tam-val">50K–100K</div>
            <div class="tam-sub">Active citizens onboarded via FPOs, CSC desks &amp; state helplines</div>
          </div>
        </div>
      </div>
    </div>
  </div>
  <div class="footer">
    <span>Target Users &amp; Market Framing</span>
    <span class="page-num">05 / 10</span>
  </div>
</section>

<!-- SLIDE 6: LIVE WALKTHROUGH -->
<section class="slide">
  <div class="slide-head">
    <div class="kicker-row"><span class="kicker">02 · Citizen Experience</span><span class="kicker-line"></span></div>
    <h2>Live Walkthrough: Spoken Query to Grounded Cards</h2>
  </div>
  <div class="slide-body">
    <div class="grid-walkthrough">
      <div class="results-frame">
        <div class="browser-bar">
          <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
          <span class="url-pill">Live Query: "I am an SC farmer in Telangana looking for crop subsidy"</span>
        </div>
        <img class="main-shot" src="{shots['desktop_results']}" alt="Live results screen on localhost:3000" />
      </div>

      <div class="right-walk">
        <div class="numbered-list">
          <div class="numbered-item">
            <span class="num-dot accent">1</span>
            <div>
              <h4>Editable Understanding Chips</h4>
              <p>Shows detected language plus extracted <code>State: Telangana</code> and <code>Focus: benefits</code> chips so users see what Vani matched.</p>
            </div>
          </div>
          <div class="numbered-item">
            <span class="num-dot">2</span>
            <div>
              <h4>Built-In Neural Voice Player</h4>
              <p>Plays concise spoken summary aloud with 1× speed toggle, replay control, and device speech fallback when offline.</p>
            </div>
          </div>
          <div class="numbered-item">
            <span class="num-dot">3</span>
            <div>
              <h4>Paired State + Central Cards</h4>
              <p>Surfaces top matches with <code>Strong match</code> badges, required documents, and clickable portal buttons.</p>
            </div>
          </div>
        </div>

        <div class="samples-card">
          <div class="samples-card-title">4 Built-In Regional Citizen Demos (Click &amp; Hear)</div>
          <img src="{shots['samples_crop']}" alt="Try a sample dropdown showing Telugu, Hindi, Tamil, and Hinglish citizen queries" />
        </div>
      </div>
    </div>
  </div>
  <div class="footer">
    <span>Product Walkthrough &amp; Regional Samples</span>
    <span class="page-num">06 / 10</span>
  </div>
</section>

<!-- SLIDE 7: TECHNICAL ARCHITECTURE -->
<section class="slide">
  <div class="slide-head">
    <div class="kicker-row"><span class="kicker">03 · Technical Stack</span><span class="kicker-line"></span></div>
    <h2>Dual-Mode Architecture: Zero-Key Local + Optional Cloud</h2>
  </div>
  <div class="slide-body">
    <div class="arch-cols">
      <div class="arch-card">
        <div>
          <div class="accent-rule navy"></div>
          <span class="badge badge-navy">Mode A · Zero-Key Core (Default)</span>
          <h3>Boots via <code>docker compose up</code> with Zero Secrets</h3>
        </div>
        <div>
          <div class="arch-row">
            <strong>Web &amp; Webhook Server (:3000)</strong>
            <span>FastAPI + Uvicorn serving the accessible UI, REST endpoints, WhatsApp hooks, and Twilio IVR XML flows.</span>
          </div>
          <div class="arch-row">
            <strong>Bundled 1,925-Scheme Knowledge Base</strong>
            <span><code>data/schemes_catalog.json.gz</code> (0.67 MB) loads into RAM at startup with eligibility, benefits, docs, and links.</span>
          </div>
          <div class="arch-row">
            <strong>In-Process Hybrid RAG + L1 Cache</strong>
            <span><code>BM25Okapi</code> lexical ranking + metadata boost + 3-tier relaxation + 512-entry cache + 12-turn <code>.sessions</code> store.</span>
          </div>
          <div class="arch-row">
            <strong>Zero-Key Speech Synthesis</strong>
            <span>Microsoft <code>edge-tts</code> neural voices across 12 Indian locales with <code>gTTS</code> and browser Web Speech fallback.</span>
          </div>
        </div>
      </div>

      <div class="arch-card cloud">
        <div>
          <div class="accent-rule terracotta"></div>
          <span class="badge badge-accent">Mode B · Optional Cloud Acceleration (.env)</span>
          <h3>Drop-In Upgrades Without Code Changes</h3>
        </div>
        <div>
          <div class="arch-row">
            <strong>Voice Transcription &amp; Dictation</strong>
            <span>Wispr Flow dictation + Groq Whisper (<code>whisper-large-v3</code> primary, <code>whisper-large-v3-turbo</code> fallback) for raw audio &amp; IVR.</span>
          </div>
          <div class="arch-row">
            <strong>Vector Search Fallback</strong>
            <span>Qdrant Cloud (<code>qdrant-client</code>) supplements local hybrid retrieval when cloud collection credentials are provided.</span>
          </div>
          <div class="arch-row">
            <strong>Native-Script LLM Synthesis</strong>
            <span>Groq <code>qwen/qwen3.8-27b</code> (with <code>llama-3.1-8b-instant</code> failover) writes concise native-script replies under 70–75 words.</span>
          </div>
          <div class="arch-row">
            <strong>Telephony &amp; Indic Voice Add-Ons</strong>
            <span>Sarvam AI (<code>bulbul:v1</code>) TTS, Twilio Phone IVR, Twilio WhatsApp (<code>ffmpeg</code> OGG Opus PTT), and Meta WhatsApp Cloud API.</span>
          </div>
        </div>
      </div>
    </div>

    <div class="telemetry-bar">
      <span><strong>Live Watchdog:</strong> <code>/health/deep</code> reports scheme count, load ms &amp; every API key status transparently.</span>
      <span><strong>Verified Suite:</strong> <code>33</code> automated pytest checks (9 API/RAG/security + 24 Playwright responsive &amp; WCAG 2.2 AA tests).</span>
    </div>
  </div>
  <div class="footer">
    <span>System Architecture &amp; Verification</span>
    <span class="page-num">07 / 10</span>
  </div>
</section>

<!-- SLIDE 8: WHAT IT DEPENDS ON (DEPENDENCIES & MITIGATIONS) -->
<section class="slide">
  <div class="slide-head">
    <div class="kicker-row"><span class="kicker">03 · What It Depends On</span><span class="kicker-line"></span></div>
    <h2>External Dependencies, Failure Modes, and Built-In Mitigations</h2>
  </div>
  <div class="slide-body">
    <div class="dep-table-wrap">
      <table>
        <thead>
          <tr>
            <th style="width:20%;">Dependency</th>
            <th style="width:21%;">Role in Pipeline</th>
            <th style="width:25%;">If Costly or Stops Working</th>
            <th style="width:34%;">Mitigation Built Into Prototype</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><span class="dep-name">Wispr Flow / Groq Whisper</span><span class="dep-chip">Browser + Local Safe</span></td>
            <td>Multilingual speech-to-text &amp; language ID</td>
            <td>API rate limits, pricing spikes, or unconfigured keys</td>
            <td>Falls back to browser <code>SpeechRecognition</code> and transcript hints; missing keys return HTTP 200 guidance instead of 500 errors.</td>
          </tr>
          <tr>
            <td><span class="dep-name">Groq Qwen3 / Llama LLMs</span><span class="dep-chip">L1 Cache + Extractive</span></td>
            <td>Query normalization &amp; &lt; 75-word native answer synthesis</td>
            <td>Per-token cost growth at scale or upstream API outage</td>
            <td>512-entry L1 query cache skips duplicate calls; offline grounded synthesizer composes replies directly from verified fields.</td>
          </tr>
          <tr>
            <td><span class="dep-name">Qdrant Cloud</span><span class="dep-chip">In-Process BM25</span></td>
            <td>Managed dense + sparse vector lookup</td>
            <td>Cluster quota caps or network latency spikes</td>
            <td>Bundled {total_fmt}-scheme <code>BM25Okapi</code> + 3-tier metadata index serves ranked State &amp; Central matches in ~45 ms with zero DB calls.</td>
          </tr>
          <tr>
            <td><span class="dep-name">Sarvam AI / Edge-TTS / gTTS</span><span class="dep-chip">4-Tier Audio Chain</span></td>
            <td>Regional Indian neural speech synthesis</td>
            <td>Paid TTS per-character fees or upstream throttling</td>
            <td>Automatic chain: Sarvam → free Microsoft <code>edge-tts</code> → <code>gTTS</code> → browser <code>SpeechSynthesis</code>, plus 1-hour cached audio clips.</td>
          </tr>
          <tr>
            <td><span class="dep-name">Twilio / Meta WhatsApp</span><span class="dep-chip">Zero-Carrier Web UI</span></td>
            <td>Phone IVR calls &amp; WhatsApp OGG PTT notes</td>
            <td>Per-conversation WhatsApp BSP or PSTN carrier costs</td>
            <td>Direct Meta Cloud API webhook removes Twilio markup; smartphone &amp; CSC users get zero-carrier access via Web UI at <code>/</code>.</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="dep-note-strip">
      <strong>Zero-Key Guarantee:</strong> Missing keys never crash startup. Both <code>/health/deep</code> and the container run cleanly in <code>zero_key_local_hybrid</code> mode.
    </div>
  </div>
  <div class="footer">
    <span>Dependencies &amp; Cost Control</span>
    <span class="page-num">08 / 10</span>
  </div>
</section>

<!-- SLIDE 9: BIGGEST PRODUCT RISK -->
<section class="slide">
  <div class="slide-head">
    <div class="kicker-row"><span class="kicker">03 · Product Risk &amp; Trust</span><span class="kicker-line"></span></div>
    <h2>Biggest Risk: Outdated Rules and Hallucinated Benefits</h2>
  </div>
  <div class="slide-body">
    <div class="grid-risk">
      <div class="risk-hero-card">
        <div>
          <div class="accent-rule terracotta"></div>
          <span class="badge badge-accent">Why Accuracy Beats Speed</span>
          <div class="risk-quote">“One wrong benefit amount or closed deadline costs a citizen bus fare and a day's wages.”</div>
          <p>
            Government eligibility rules, income caps, and portal URLs change frequently across 28 states and 8 union territories.
            In rural communities, even a single hallucinated answer destroys trust in digital public tools.
          </p>
          <ul class="risk-bullets">
            <li>Benefits, caps, and portals come strictly from verified catalog fields.</li>
            <li>No fabricated figures or guessed eligibility when coverage is unclear.</li>
          </ul>
        </div>
        <div class="risk-metric-box">
          <span>CATALOG SCOPE: {total_fmt} SCHEMES</span>
          <span>GUARDRAIL: CONTEXT-ONLY</span>
        </div>
      </div>

      <div class="safeguard-grid">
        <div class="safeguard-card">
          <div>
            <div class="accent-rule emerald"></div>
            <div class="sg-num">SAFEGUARD 01 · BUILT IN</div>
            <h3>Strict Record-Only Grounding</h3>
            <p>Spoken replies and scheme cards pull benefits, documents, and official links exclusively from retrieved catalog records—never free-form LLM memory.</p>
          </div>
          <div class="sg-foot">SOURCE: VERIFIED JSON FIELDS ONLY</div>
        </div>
        <div class="safeguard-card">
          <div>
            <div class="accent-rule emerald"></div>
            <div class="sg-num">SAFEGUARD 02 · BUILT IN</div>
            <h3>Honest Low-Confidence Fallback</h3>
            <p>Unclear or uncovered queries route citizens to local CSC / MeeSeva offices and National Helpline <code>1800-11-1555</code> instead of guessing.</p>
          </div>
          <div class="sg-foot">ROUTING: CSC / MEESEVA + HELPLINE</div>
        </div>
        <div class="safeguard-card">
          <div>
            <div class="accent-rule emerald"></div>
            <div class="sg-num">SAFEGUARD 03 · BUILT IN</div>
            <h3>Visible Verification Notice</h3>
            <p>Every screen displays a clear reminder to confirm active deadlines locally at village or district offices before submitting documents or paying kiosk fees.</p>
          </div>
          <div class="sg-foot">UX POLICY: SHOWN ON ALL VIEWPORTS</div>
        </div>
        <div class="safeguard-card planned">
          <div>
            <div class="accent-rule terracotta"></div>
            <div class="sg-num">SAFEGUARD 04 · NEXT FOR FINALE</div>
            <h3>Weekly MyScheme Diff Pipeline</h3>
            <p>Scheduled scraper tracks changes against MyScheme and state gazettes, gating updates behind automated accuracy benchmarks before deploy.</p>
          </div>
          <div class="sg-foot">CADENCE: WEEKLY AUTOMATED DIFF SYNC</div>
        </div>
      </div>
    </div>
  </div>
  <div class="footer">
    <span>Data Integrity &amp; Trust Safeguards</span>
    <span class="page-num">09 / 10</span>
  </div>
</section>

<!-- SLIDE 10: LAUNCH PLAN & FINALE ROADMAP -->
<section class="slide">
  <div class="slide-head">
    <div class="kicker-row"><span class="kicker">04 · Launch Plan &amp; Sustainability</span><span class="kicker-line"></span></div>
    <h2>From District FPO Pilots to Nationwide Voice Access</h2>
  </div>
  <div class="slide-body">
    <div class="phase-grid">
      <div class="phase-card">
        <div>
          <div class="accent-rule terracotta"></div>
          <span class="badge badge-accent">Phase 1 · Months 1–2</span>
          <h3>District Pilots (Telangana &amp; UP)</h3>
          <ul class="phase-list">
            <li>Partner with 10–15 Farmer Producer Organizations (FPOs) and village CSC / MeeSeva centers.</li>
            <li>Place regional QR posters at mandi desks linking directly to WhatsApp voice &amp; zero-install Web UI.</li>
            <li>Measure 2-turn resolution rate and document readiness on live farmer visits.</li>
          </ul>
        </div>
        <div class="phase-target">MILESTONE: 10–15 FPO &amp; CSC DESKS LIVE</div>
      </div>
      <div class="phase-card">
        <div>
          <div class="accent-rule navy"></div>
          <span class="badge badge-navy">Phase 2 · Months 3–6</span>
          <h3>Regional State &amp; SHG Scale</h3>
          <ul class="phase-list">
            <li>Expand dialect coverage across Tamil Nadu, Maharashtra, and Odisha with weekly MyScheme rule syncs.</li>
            <li>Co-distribute via rural microfinance SHGs, weaver cooperatives, and vernacular radio / YouTube creators.</li>
            <li>Migrate WhatsApp traffic onto direct Meta Cloud API to remove BSP per-message fees.</li>
          </ul>
        </div>
        <div class="phase-target">MILESTONE: 5 PRIORITY STATES + META CLOUD</div>
      </div>
      <div class="phase-card">
        <div>
          <div class="accent-rule emerald"></div>
          <span class="badge badge-emerald">Phase 3 · Months 6–12</span>
          <h3>B2G, CSR &amp; Unit Economics</h3>
          <ul class="phase-list">
            <li>State livelihood missions, CSR foundations, and agri-input networks sponsor toll-free voice minutes.</li>
            <li>Equip CSC Village-Level Entrepreneurs with a voice-assisted eligibility screening dashboard.</li>
            <li>Target compute under <strong>₹0.08 / query</strong> via L1 caching and compact open-weight models.</li>
          </ul>
        </div>
        <div class="phase-target">TARGET: &lt; ₹0.08 / QUERY · 50K–100K USERS</div>
      </div>
    </div>

    <div class="finale-band">
      <div class="finale-col">
        <div class="finale-kicker">Verified Working Today (Round 2)</div>
        <p>
          One-command <code>docker compose up</code> boots on port <code>3000</code> with zero keys · {total_fmt} schemes bundled · 12 Indian languages · Web Mic, WhatsApp &amp; IVR endpoints · 33 automated tests passing.
        </p>
      </div>
      <div class="finale-col">
        <div class="finale-kicker">Next Milestones for Round 3 Finale (13 Dec)</div>
        <p>
          Live Meta WhatsApp Business number · Real-time Wispr Flow voice streaming · Automated MyScheme &amp; state gazette diff crawler · Voice-guided form assistant for top 50 high-demand schemes.
        </p>
      </div>
    </div>
  </div>
  <div class="footer">
    <span>Launch Plan &amp; Finale Readiness · Vani-Jan Sahayak</span>
    <span class="page-num">10 / 10</span>
  </div>
</section>

</body>
</html>
"""


def main() -> None:
    stats = load_catalog_stats()
    charts = {
        "problem": build_problem_chart_uri(stats),
        "coverage": build_coverage_chart_uri(stats),
    }

    with sync_playwright() as p:
        shots = capture_ui_screenshots(p)
        html_deck = build_html_deck(stats, charts, shots)

        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.set_content(html_deck, wait_until="networkidle")
        page.evaluate("() => document.fonts.ready")
        page.wait_for_timeout(300)

        overflows = page.evaluate("""() => {
            const bad = [];
            document.querySelectorAll('.slide').forEach((el, idx) => {
                const sh = el.scrollHeight;
                const ch = el.clientHeight;
                const sw = el.scrollWidth;
                const cw = el.clientWidth;
                if (sh > ch + 1 || sw > cw + 1) {
                    bad.push({slide: idx + 1, scrollH: sh, clientH: ch, scrollW: sw, clientW: cw});
                }
            });
            return bad;
        }""")
        if overflows:
            browser.close()
            raise RuntimeError(f"Slide overflow detected: {overflows}")

        page.pdf(
            path=str(PDF_PATH),
            width="13.333in",
            height="7.5in",
            print_background=True,
            margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
        )
        browser.close()

    size_kb = PDF_PATH.stat().st_size / 1024
    print(f"Generated PDF: {PDF_PATH} ({size_kb:.1f} KB, 10 slides, zero overflow)")


if __name__ == "__main__":
    main()
