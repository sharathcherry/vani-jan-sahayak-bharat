// Lazy-loaded About drawer module (imported only on user click of About button)

import { iconSvg } from "/static/js/icons.js?v=20261130g";
import { t } from "/static/js/strings.js?v=20261130g";

let drawerRoot = null;
let triggerEl = null;
let keydownHandler = null;

function getFocusable(container) {
  return Array.from(
    container.querySelectorAll(
      'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
    )
  ).filter((el) => !el.hasAttribute("hidden") && el.offsetParent !== null);
}

export function closeAboutDrawer() {
  if (!drawerRoot) return;
  drawerRoot.hidden = true;
  if (keydownHandler) {
    document.removeEventListener("keydown", keydownHandler);
    keydownHandler = null;
  }
  if (triggerEl && typeof triggerEl.focus === "function") {
    triggerEl.focus();
  }
}

export function openAboutDrawer({ lang = "en-IN", healthData = null, trigger = null } = {}) {
  triggerEl = trigger || document.getElementById("aboutBtn");
  drawerRoot = document.getElementById("aboutDrawer");
  if (!drawerRoot) return;

  const schemesCount =
    healthData && typeof healthData.schemes_loaded === "number"
      ? healthData.schemes_loaded.toLocaleString("en-IN")
      : "1,925";
  const langCount =
    healthData && Array.isArray(healthData.supported_languages)
      ? String(healthData.supported_languages.length)
      : "12";
  const deps = (healthData && healthData.dependencies) || {};
  const speechLabel =
    deps.edge_tts && deps.edge_tts.configured
      ? t("speechReady", lang)
      : t("speechDevice", lang);

  drawerRoot.innerHTML = `
    <div class="drawer-backdrop" data-close-about></div>
    <section
      class="drawer-panel"
      role="dialog"
      aria-modal="true"
      aria-labelledby="aboutDrawerTitle"
    >
      <div class="drawer-header">
        <h2 id="aboutDrawerTitle">${t("aboutTitle", lang)}</h2>
        <button type="button" class="icon-btn" id="closeAboutBtn" aria-label="${t("close", lang)}">
          ${iconSvg("x", { size: 20 })}
        </button>
      </div>
      <div class="drawer-body">
        <section class="about-section" aria-labelledby="howItWorksHeading">
          <h3 id="howItWorksHeading">${t("howVaniWorks", lang)}</h3>
          <ol class="how-steps">
            <li>
              <span class="step-num" aria-hidden="true">1</span>
              <div>
                <strong>${t("step1Title", lang)}</strong>
                <p>${t("step1Body", lang)}</p>
              </div>
            </li>
            <li>
              <span class="step-num" aria-hidden="true">2</span>
              <div>
                <strong>${t("step2Title", lang)}</strong>
                <p>${t("step2Body", lang)}</p>
              </div>
            </li>
            <li>
              <span class="step-num" aria-hidden="true">3</span>
              <div>
                <strong>${t("step3Title", lang)}</strong>
                <p>${t("step3Body", lang)}</p>
              </div>
            </li>
          </ol>
        </section>

        <section class="about-facts" aria-label="${t("aboutTitle", lang)}">
          <div class="fact-item">
            <span class="fact-value">${schemesCount}</span>
            <span class="fact-label">${t("factsSchemes", lang)}</span>
          </div>
          <div class="fact-item">
            <span class="fact-value">${langCount}</span>
            <span class="fact-label">${t("factsLanguages", lang)}</span>
          </div>
          <div class="fact-item">
            <span class="fact-value">${speechLabel}</span>
            <span class="fact-label">${t("factsSpeech", lang)}</span>
          </div>
        </section>
      </div>
    </section>
  `;

  drawerRoot.hidden = false;

  const panel = drawerRoot.querySelector(".drawer-panel");
  const closeBtn = drawerRoot.querySelector("#closeAboutBtn");
  const backdrop = drawerRoot.querySelector("[data-close-about]");

  closeBtn?.addEventListener("click", closeAboutDrawer);
  backdrop?.addEventListener("click", closeAboutDrawer);

  keydownHandler = (e) => {
    if (e.key === "Escape") {
      e.preventDefault();
      closeAboutDrawer();
      return;
    }
    if (e.key === "Tab" && panel) {
      const focusable = getFocusable(panel);
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  };
  document.addEventListener("keydown", keydownHandler);

  closeBtn?.focus();
}
