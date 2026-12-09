(() => {
  "use strict";

  const STORAGE_KEY = "briefready_draft_v1";
  const MIN_CHARS = 10;
  const MAX_CHARS = 10000;

  const state = {
    rawText: "",
    forceFallback: false,
    activeView: "all",
    compiledResponse: null,
    workingState: null,
    composerCollapsed: false,
    isLoading: false,
    savedAt: null,
  };

  // DOM References
  const els = {
    compileModePill: document.getElementById("compile-mode-pill"),
    healthPill: document.getElementById("health-pill"),
    healthText: document.getElementById("health-text"),
    composerCard: document.getElementById("composer-card"),
    composerCollapsedBar: document.getElementById("composer-collapsed-bar"),
    composerExpandedBody: document.getElementById("composer-expanded-body"),
    collapsedPreview: document.getElementById("collapsed-preview"),
    collapsedCharCount: document.getElementById("collapsed-char-count"),
    collapsedModeBadge: document.getElementById("collapsed-mode-badge"),
    expandComposerBtn: document.getElementById("expand-composer-btn"),
    clearDraftBtn: document.getElementById("clear-draft-btn"),
    samplesContainer: document.getElementById("samples-container"),
    rawTextInput: document.getElementById("raw-text-input"),
    charCounter: document.getElementById("char-counter"),
    errorBanner: document.getElementById("error-banner"),
    compileBtn: document.getElementById("compile-btn"),
    compileSpinner: document.getElementById("compile-spinner"),
    compileBtnLabel: document.getElementById("compile-btn-label"),
    clearInputBtn: document.getElementById("clear-input-btn"),
    forceFallbackCheckbox: document.getElementById("force-fallback-checkbox"),
    workspaceShell: document.getElementById("workspace-shell"),
    readinessStrip: document.getElementById("readiness-strip"),
    readinessVerdictBadge: document.getElementById("readiness-verdict-badge"),
    outOfSyncPill: document.getElementById("out-of-sync-pill"),
    readinessCounts: document.getElementById("readiness-counts"),
    fallbackNoticeStrip: document.getElementById("fallback-notice-strip"),
    workspace: document.getElementById("workspace"),
    sourceTextView: document.getElementById("source-text-view"),
    totalCandidatesBadge: document.getElementById("total-candidates-badge"),
    telemetryGrid: document.getElementById("telemetry-grid"),
    auditCountBadge: document.getElementById("audit-count-badge"),
    auditLogList: document.getElementById("audit-log-list"),
    filterPillIndicator: document.getElementById("filter-pill-indicator"),
    filterPills: Array.from(document.querySelectorAll(".filter-pill")),
    copyBriefBtn: document.getElementById("copy-brief-btn"),
    copyQuestionsTopBtn: document.getElementById("copy-questions-top-btn"),
    sectionTriage: document.getElementById("section-triage"),
    sectionBrief: document.getElementById("section-brief"),
    sectionQuestions: document.getElementById("section-questions"),
    countConfirmed: document.getElementById("count-confirmed"),
    countUnclear: document.getElementById("count-unclear"),
    countMissing: document.getElementById("count-missing"),
    listConfirmed: document.getElementById("list-confirmed"),
    listUnclear: document.getElementById("list-unclear"),
    listMissing: document.getElementById("list-missing"),
    autosaveIndicator: document.getElementById("autosave-indicator"),
    resetEditsBtn: document.getElementById("reset-edits-btn"),
    briefFieldsList: document.getElementById("brief-fields-list"),
    checklistCount: document.getElementById("checklist-count"),
    checklistItems: document.getElementById("checklist-items"),
    addDeliverableForm: document.getElementById("add-deliverable-form"),
    newDeliverableInput: document.getElementById("new-deliverable-input"),
    questionsList: document.getElementById("questions-list"),
    toastPill: document.getElementById("toast-pill"),
  };

  // ---------- Motion & Safe Utilities ----------

  const SVG_NS = "http://www.w3.org/2000/svg";
  const SPRING_EASE = "cubic-bezier(0.22, 1, 0.36, 1)";
  const reducedMotionQuery = window.matchMedia
    ? window.matchMedia("(prefers-reduced-motion: reduce)")
    : null;

  function prefersReducedMotion() {
    return Boolean(reducedMotionQuery && reducedMotionQuery.matches);
  }

  function attachSurfaceSheen(el) {
    if (!el || el.dataset.sheenBound === "1") return;
    el.dataset.sheenBound = "1";
    el.classList.add("sheen-surface");
    let rafId = 0;
    let lastX = 0;
    let lastY = 0;
    el.addEventListener("pointermove", (e) => {
      if (prefersReducedMotion()) return;
      const rect = el.getBoundingClientRect();
      lastX = e.clientX - rect.left;
      lastY = e.clientY - rect.top;
      if (!rafId) {
        rafId = window.requestAnimationFrame(() => {
          el.style.setProperty("--mx", `${lastX.toFixed(1)}px`);
          el.style.setProperty("--my", `${lastY.toFixed(1)}px`);
          rafId = 0;
        });
      }
    });
  }

  function createCheckSvg(svgClass, pathClass) {
    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("viewBox", "0 0 16 16");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("class", svgClass);
    const path = document.createElementNS(SVG_NS, "path");
    path.setAttribute(
      "d",
      svgClass.includes("copy-check-svg")
        ? "M3.2 8.4L6.6 11.8L12.8 4.4"
        : "M3.1 8.6C4.3 9.9 5.5 11.1 6.7 12.2C8.5 9.5 10.6 6.8 12.9 4.2"
    );
    path.setAttribute("class", pathClass);
    svg.appendChild(path);
    return svg;
  }

  function createAnimatedCheckbox({ checked, ariaLabel, onChange }) {
    const wrapper = createEl("label", "check-control");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.className = "check-control-input";
    input.checked = Boolean(checked);
    input.setAttribute("aria-label", ariaLabel);
    input.addEventListener("change", () => onChange(input.checked));

    const box = createEl("span", "check-box");
    box.appendChild(createCheckSvg("check-svg", "check-path"));

    wrapper.appendChild(input);
    wrapper.appendChild(box);
    return { wrapper, input };
  }

  function animateCountUp(el, target, duration = 450) {
    const endVal = Number(target) || 0;
    if (prefersReducedMotion() || endVal <= 0) {
      el.textContent = String(endVal);
      return;
    }
    const startTime = performance.now();
    el.textContent = "0";
    function tick(now) {
      const elapsed = now - startTime;
      const t = Math.min(1, elapsed / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      const current = Math.round(eased * endVal);
      el.textContent = String(current);
      if (t < 1) {
        window.requestAnimationFrame(tick);
      } else {
        el.textContent = String(endVal);
      }
    }
    window.requestAnimationFrame(tick);
  }

  function showToast(message) {
    if (!els.toastPill || !message) return;
    clearChildren(els.toastPill);
    els.toastPill.appendChild(createCheckSvg("copy-check-svg", "copy-check-path"));
    els.toastPill.appendChild(createEl("span", "", message));
    els.toastPill.classList.remove("hidden");

    if (!prefersReducedMotion() && typeof els.toastPill.animate === "function") {
      els.toastPill.animate(
        [
          { opacity: 0, transform: "translateY(14px) scale(0.96)" },
          { opacity: 1, transform: "translateY(0) scale(1)" },
        ],
        { duration: 240, easing: SPRING_EASE }
      );
    }

    window.clearTimeout(els.toastPill._toastTimer);
    els.toastPill._toastTimer = window.setTimeout(() => {
      els.toastPill.classList.add("hidden");
    }, 2200);
  }

  function clearChildren(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function createEl(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined && text !== null) el.textContent = String(text);
    return el;
  }

  function autoSizeTextarea(textarea) {
    textarea.style.height = "auto";
    textarea.style.height = `${textarea.scrollHeight}px`;
  }

  async function copyText(text) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      try {
        await navigator.clipboard.writeText(text);
        return true;
      } catch (_) {
        // Fallback to hidden textarea + execCommand
      }
    }
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    ta.style.top = "0";
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (_) {
      ok = false;
    }
    document.body.removeChild(ta);
    return ok;
  }

  function flashButtonCopied(button, defaultLabel, toastMessage) {
    const original = button.dataset.defaultLabel || defaultLabel;
    button.dataset.defaultLabel = original;
    clearChildren(button);
    button.appendChild(createCheckSvg("copy-check-svg", "copy-check-path"));
    button.appendChild(document.createTextNode("Copied!"));
    button.classList.add("is-copied");
    if (toastMessage) showToast(toastMessage);
    window.clearTimeout(button._copyTimer);
    button._copyTimer = window.setTimeout(() => {
      button.textContent = original;
      button.classList.remove("is-copied");
    }, 1800);
  }

  function showError(message, options = {}) {
    clearChildren(els.errorBanner);
    els.errorBanner.appendChild(createEl("span", "error-banner-text", message));
    if (options.showFallbackAction) {
      const retryBtn = createEl(
        "button",
        "btn btn-secondary btn-sm",
        "Run in Offline Fallback Mode"
      );
      retryBtn.type = "button";
      retryBtn.addEventListener("click", () => {
        els.forceFallbackCheckbox.checked = true;
        state.forceFallback = true;
        syncFallbackSwitchAria();
        compileBrief();
      });
      els.errorBanner.appendChild(retryBtn);
    }
    els.errorBanner.classList.remove("hidden");
  }

  function hideError() {
    clearChildren(els.errorBanner);
    els.errorBanner.classList.add("hidden");
  }

  function updateCharCounter() {
    const trimmedLen = Array.from(els.rawTextInput.value.trim()).length;
    els.charCounter.textContent = `${trimmedLen.toLocaleString()} / 10,000 chars`;
    const isOutOfBounds = trimmedLen > MAX_CHARS || (trimmedLen > 0 && trimmedLen < MIN_CHARS);
    els.charCounter.classList.toggle("is-invalid", isOutOfBounds);
  }

  function updateOutOfSyncState() {
    if (!els.outOfSyncPill) return;
    const isOutOfSync =
      Boolean(state.compiledResponse) &&
      els.rawTextInput.value !== state.compiledResponse.original_text;
    els.outOfSyncPill.classList.toggle("hidden", !isOutOfSync);
  }

  function syncFallbackSwitchAria() {
    if (!els.forceFallbackCheckbox) return;
    els.forceFallbackCheckbox.setAttribute(
      "aria-checked",
      els.forceFallbackCheckbox.checked ? "true" : "false"
    );
  }

  function updateFilterTabCounts() {
    if (!state.compiledResponse || !state.workingState) return;
    const triageCount = Array.isArray(state.compiledResponse.items)
      ? state.compiledResponse.items.length
      : 0;
    const briefCount = state.workingState.checklist.length;
    const questionsCount = state.workingState.questions.length;
    const allCount = triageCount + briefCount + questionsCount;

    const countsMap = {
      all: allCount,
      triage: triageCount,
      brief: briefCount,
      questions: questionsCount,
    };

    Object.entries(countsMap).forEach(([key, count]) => {
      const badge = document.querySelector(`[data-tab-count="${key}"]`);
      if (badge) badge.textContent = String(count);
    });
  }

  // ---------- LocalStorage Persistence ----------

  function hasPersistedDraft() {
    try {
      return window.localStorage.getItem(STORAGE_KEY) !== null;
    } catch (_) {
      return false;
    }
  }

  function persistState() {
    state.savedAt = new Date().toISOString();
    const payload = {
      version: 1,
      rawText: state.rawText,
      forceFallback: state.forceFallback,
      activeView: state.activeView,
      compiledResponse: state.compiledResponse,
      workingState: state.workingState,
      savedAt: state.savedAt,
    };
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
      updateAutosaveStatus();
      updateClearDraftVisibility();
    } catch (_) {
      // Ignore storage quota or private-browsing errors gracefully
    }
  }

  function loadPersistedState() {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || parsed.version !== 1) return null;
      const resp =
        parsed.compiledResponse && typeof parsed.compiledResponse === "object"
          ? parsed.compiledResponse
          : null;
      if (!resp) {
        parsed.compiledResponse = null;
        parsed.workingState = null;
        return parsed;
      }
      const ws = parsed.workingState;
      const validShape =
        ws &&
        typeof ws === "object" &&
        Array.isArray(ws.briefSections) &&
        Array.isArray(ws.checklist) &&
        Array.isArray(ws.questions);
      const matchesCompiled =
        validShape && ws.compiledText === (resp.original_text || "");
      if (!validShape || !matchesCompiled) {
        parsed.workingState = buildWorkingStateFromResponse(resp);
      }
      return parsed;
    } catch (_) {
      return null;
    }
  }

  function clearPersistedState() {
    try {
      window.localStorage.removeItem(STORAGE_KEY);
    } catch (_) {
      // Ignore storage errors
    }
    updateClearDraftVisibility();
  }

  function updateAutosaveStatus() {
    if (!state.workingState) return;
    if (state.savedAt) {
      const date = new Date(state.savedAt);
      const timeStr = Number.isNaN(date.getTime())
        ? ""
        : ` (${date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })})`;
      els.autosaveIndicator.textContent = `Draft auto-saved locally${timeStr}`;
    } else {
      els.autosaveIndicator.textContent = "Draft auto-saved locally";
    }
  }

  function updateClearDraftVisibility() {
    const show = hasPersistedDraft();
    els.clearDraftBtn.classList.toggle("hidden", !show);
  }

  // ---------- Composer Collapse / Expand ----------

  function setComposerCollapsed(collapsed, options = {}) {
    const nextCollapsed = Boolean(collapsed && state.compiledResponse);
    const shouldAnimate =
      Boolean(options.animate) &&
      nextCollapsed !== state.composerCollapsed &&
      !prefersReducedMotion() &&
      typeof els.composerCard.animate === "function";

    const beforeHeight = shouldAnimate ? els.composerCard.getBoundingClientRect().height : 0;

    state.composerCollapsed = nextCollapsed;
    els.composerCard.classList.toggle("is-collapsed", state.composerCollapsed);
    els.composerCollapsedBar.classList.toggle("hidden", !state.composerCollapsed);
    els.composerExpandedBody.classList.toggle("hidden", state.composerCollapsed);

    if (state.composerCollapsed && state.compiledResponse) {
      const sourceText = (state.compiledResponse.original_text || state.rawText || "").trim();
      const singleLine = sourceText.replace(/\s+/g, " ");
      els.collapsedPreview.textContent = singleLine;
      els.collapsedCharCount.textContent = `${Array.from(sourceText).length.toLocaleString()} chars`;

      if (state.compiledResponse.mode === "gemini_verified") {
        els.collapsedModeBadge.className = "status-pill status-gemini";
        els.collapsedModeBadge.textContent = `Gemini Verified · ${state.compiledResponse.model_used || "Gemini"}`;
      } else {
        els.collapsedModeBadge.className = "status-pill status-fallback";
        els.collapsedModeBadge.textContent = "Offline Rule Fallback";
      }
    }

    if (shouldAnimate) {
      const afterHeight = els.composerCard.getBoundingClientRect().height;
      if (Math.abs(beforeHeight - afterHeight) > 1) {
        els.composerCard.animate(
          [
            { height: `${beforeHeight}px`, overflow: "hidden" },
            { height: `${afterHeight}px`, overflow: "hidden" },
          ],
          { duration: 300, easing: SPRING_EASE }
        );
      }
      const target = state.composerCollapsed ? els.composerCollapsedBar : els.composerExpandedBody;
      target.animate(
        [
          { opacity: 0, transform: state.composerCollapsed ? "translateY(-6px)" : "translateY(8px)" },
          { opacity: 1, transform: "translateY(0)" },
        ],
        { duration: 280, easing: SPRING_EASE }
      );
    }
  }

  // ---------- Working State Initialization ----------

  function buildWorkingStateFromResponse(resp) {
    const briefSections = (resp.brief_sections || []).map((field) => {
      const isEmptyNonEdited =
        field.provenance !== "User Edited" && (!field.value || field.value.trim() === "");
      return {
        key: field.key,
        label: field.label,
        value: isEmptyNonEdited ? "To be confirmed" : field.value,
        provenance: isEmptyNonEdited ? "To be confirmed" : field.provenance,
        source_item_ids: Array.isArray(field.source_item_ids) ? [...field.source_item_ids] : [],
      };
    });

    const checklist = (resp.deliverables_checklist || []).map((item) => ({
      id: item.id,
      text: item.text,
      status: item.status,
      provenance: item.provenance,
      exact_quote: item.exact_quote || null,
      source_item_id: item.source_item_id || null,
      checked: item.status === "Confirmed",
      isCustom: false,
    }));

    const rawQuestions = Array.isArray(resp.client_questions) ? [...resp.client_questions] : [];
    rawQuestions.sort((a, b) => {
      if (a.priority === b.priority) return 0;
      return a.priority === "Blocker" ? -1 : 1;
    });

    const questions = rawQuestions.map((q) => ({
      id: q.id,
      priority: q.priority,
      question: q.question,
      reason: q.reason,
      related_item_id: q.related_item_id || null,
      selected: true,
    }));

    return {
      compiledText: resp.original_text || "",
      briefSections,
      checklist,
      questions,
    };
  }

  // ---------- Provenance & Badge Helpers ----------

  function getProvenanceBadgeClass(provenance) {
    if (provenance === "Client Confirmed" || provenance === "Confirmed") {
      return "badge badge-confirmed";
    }
    if (provenance === "User Edited") {
      return "badge badge-edited";
    }
    return "badge badge-missing";
  }

  function getChecklistBadgeInfo(item) {
    if (item.provenance === "User Edited") {
      return { label: "User Edited", className: "badge badge-edited" };
    }
    if (item.status === "Confirmed") {
      return { label: "Confirmed", className: "badge badge-confirmed" };
    }
    return { label: "To be confirmed", className: "badge badge-missing" };
  }

  // ---------- Bidirectional Highlighting & Scrolling ----------

  function clearActiveHighlights() {
    els.sourceTextView.querySelectorAll("mark.is-active").forEach((m) => {
      m.classList.remove("is-active");
    });
    document.querySelectorAll(".item-card.is-active").forEach((c) => {
      c.classList.remove("is-active");
    });
  }

  function triggerPulse(elements) {
    if (prefersReducedMotion()) return;
    elements.forEach((el) => {
      el.classList.remove("is-pulsing");
      void el.offsetWidth;
      el.classList.add("is-pulsing");
    });
  }

  function activateByItemIds(itemIds, options = {}) {
    const idSet = new Set(itemIds.filter(Boolean));
    if (idSet.size === 0) return;

    clearActiveHighlights();

    const matchingMarks = [];
    els.sourceTextView.querySelectorAll("mark[data-item-ids]").forEach((mark) => {
      const markIds = (mark.dataset.itemIds || "").split(",").filter(Boolean);
      if (markIds.some((id) => idSet.has(id))) {
        mark.classList.add("is-active");
        matchingMarks.push(mark);
      }
    });

    const matchingCards = [];
    document.querySelectorAll(".item-card[data-item-id]").forEach((card) => {
      if (idSet.has(card.dataset.itemId)) {
        card.classList.add("is-active");
        matchingCards.push(card);
      }
    });

    const scrollBehavior = prefersReducedMotion() ? "auto" : "smooth";

    if (options.scrollToCard && matchingCards.length > 0) {
      if (state.activeView !== "all" && state.activeView !== "triage") {
        setActiveView("all", { animate: true });
      }
      matchingCards[0].scrollIntoView({ behavior: scrollBehavior, block: "center" });
    }

    if (options.scrollToMark && matchingMarks.length > 0) {
      matchingMarks[0].scrollIntoView({ behavior: scrollBehavior, block: "center" });
    }

    if (options.pulseMarks) {
      triggerPulse(matchingMarks);
    }

    if (options.pulseCards) {
      triggerPulse(matchingCards);
    }
  }

  // ---------- Rendering: Header, Mode & Kickoff Readiness Strip ----------

  function renderModePill(resp) {
    if (!resp) {
      els.compileModePill.className = "status-pill status-neutral hidden";
      els.compileModePill.textContent = "";
      els.compileModePill.removeAttribute("title");
      els.healthPill.classList.remove("hidden");
      return;
    }

    els.compileModePill.classList.remove("hidden");
    if (resp.mode === "gemini_verified") {
      els.compileModePill.className = "status-pill status-gemini";
      els.compileModePill.textContent = `Gemini Verified · ${resp.model_used || "Gemini"}`;
      els.compileModePill.title = "Gemini extraction verified by Python deterministic gate";
      els.healthPill.classList.remove("hidden");
    } else {
      els.compileModePill.className = "status-pill status-fallback";
      els.compileModePill.textContent = "Offline Rule Fallback";
      els.compileModePill.title = resp.fallback_reason || "Deterministic local rule extraction";
      els.healthPill.classList.add("hidden");
    }
  }

  function renderReadinessStrip(resp, options = {}) {
    const stats = resp.verification_stats || {};
    const confirmed = stats.confirmed_count ?? 0;
    const unclear = stats.unclear_count ?? 0;
    const missing = stats.missing_count ?? 0;
    const questionsCount = state.workingState
      ? state.workingState.questions.length
      : (resp.client_questions || []).length;

    if (confirmed > 0 && missing === 0 && unclear === 0) {
      els.readinessVerdictBadge.className = "verdict-badge is-ready";
      els.readinessVerdictBadge.textContent = "Ready for Client Sign-Off";
    } else if (missing > 0) {
      els.readinessVerdictBadge.className = "verdict-badge is-not-ready";
      els.readinessVerdictBadge.textContent = "Not Ready for Kickoff";
    } else {
      els.readinessVerdictBadge.className = "verdict-badge is-needs-clarification";
      els.readinessVerdictBadge.textContent = "Not Ready for Kickoff";
    }

    clearChildren(els.readinessCounts);
    const pills = [
      { num: confirmed, label: "Confirmed", cls: "readiness-count-pill is-confirmed" },
      { num: unclear, label: "Unclear", cls: "readiness-count-pill is-unclear" },
      { num: missing, label: "Missing", cls: "readiness-count-pill is-missing" },
      { num: questionsCount, label: "Client Questions", cls: "readiness-count-pill" },
    ];
    pills.forEach(({ num, label, cls }) => {
      const pill = createEl("span", cls);
      const countEl = createEl("span", "count-num", String(num));
      pill.appendChild(countEl);
      pill.appendChild(createEl("span", "", label));
      els.readinessCounts.appendChild(pill);
      if (options.animateNumbers) {
        animateCountUp(countEl, num, 450);
      }
    });

    if (resp.mode === "rule_fallback") {
      clearChildren(els.fallbackNoticeStrip);
      const reason = resp.fallback_reason || "Deterministic rule-based extraction used.";
      const lowerReason = reason.toLowerCase();
      const isManual =
        lowerReason.includes("selected by user") ||
        lowerReason.includes("explicitly requested");

      const prefixText = isManual ? "Offline Fallback Mode: " : "API Fallback: ";
      const bodyText = isManual
        ? "Compiled locally via Python rules without calling Gemini."
        : reason;

      els.fallbackNoticeStrip.appendChild(createEl("strong", "", prefixText));
      els.fallbackNoticeStrip.appendChild(document.createTextNode(bodyText));
      els.fallbackNoticeStrip.title = `${prefixText}${bodyText}`;
      els.fallbackNoticeStrip.classList.remove("hidden");
    } else {
      clearChildren(els.fallbackNoticeStrip);
      els.fallbackNoticeStrip.removeAttribute("title");
      els.fallbackNoticeStrip.classList.add("hidden");
    }
  }

  // ---------- Rendering: Left Pane (Source Text + Telemetry) ----------

  function renderSourceText(resp, options = {}) {
    clearChildren(els.sourceTextView);
    const originalText = resp.original_text || "";
    const codepoints = Array.from(originalText);
    const items = Array.isArray(resp.items) ? resp.items : [];

    const validItems = items.filter(
      (item) =>
        (item.status === "Confirmed" || item.status === "Unclear") &&
        Number.isInteger(item.span_start) &&
        Number.isInteger(item.span_end) &&
        item.span_start >= 0 &&
        item.span_end > item.span_start &&
        item.span_end <= codepoints.length
    );

    const boundaries = new Set([0, codepoints.length]);
    validItems.forEach((item) => {
      boundaries.add(item.span_start);
      boundaries.add(item.span_end);
    });

    const sortedPoints = Array.from(boundaries).sort((a, b) => a - b);
    let markIndex = 0;

    for (let i = 0; i < sortedPoints.length - 1; i += 1) {
      const segStart = sortedPoints[i];
      const segEnd = sortedPoints[i + 1];
      if (segStart >= segEnd) continue;

      const slice = codepoints.slice(segStart, segEnd).join("");
      const covering = validItems.filter(
        (item) => item.span_start <= segStart && item.span_end >= segEnd
      );

      if (covering.length === 0) {
        els.sourceTextView.appendChild(document.createTextNode(slice));
        continue;
      }

      // Prioritize (a) Confirmed spans over overlapping Unclear spans, and
      // (b) shorter specific spans over wide sentence-length spans.
      const sortedCovering = covering.slice().sort((a, b) => {
        const statusDiff = (a.status === "Confirmed" ? 0 : 1) - (b.status === "Confirmed" ? 0 : 1);
        if (statusDiff !== 0) return statusDiff;
        const lenDiff = (a.span_end - a.span_start) - (b.span_end - b.span_start);
        if (lenDiff !== 0) return lenDiff;
        return a.span_start - b.span_start;
      });
      const winner = sortedCovering[0];
      const winnerLen = winner.span_end - winner.span_start;
      const prioritized = sortedCovering.filter(
        (item) => item.status === winner.status && (item.span_end - item.span_start) === winnerLen
      );

      const mark = document.createElement("mark");
      mark.className = winner.status === "Confirmed" ? "hl-confirmed" : "hl-unclear";
      if (options.sweep && !prefersReducedMotion()) {
        mark.classList.add("hl-sweep");
        mark.style.setProperty("--mark-delay", `${markIndex * 45}ms`);
      }
      markIndex += 1;

      const coveringIds = prioritized.map((item) => item.id);
      mark.dataset.itemIds = coveringIds.join(",");
      mark.tabIndex = 0;
      mark.setAttribute("role", "button");
      mark.setAttribute(
        "aria-label",
        `Evidence highlight for ${prioritized.map((item) => item.title).join(", ")}`
      );
      mark.appendChild(document.createTextNode(slice));

      mark.addEventListener("mouseenter", () => {
        activateByItemIds(coveringIds);
      });
      mark.addEventListener("mouseleave", () => {
        clearActiveHighlights();
      });
      mark.addEventListener("click", () => {
        activateByItemIds(coveringIds, { scrollToCard: true, pulseCards: true });
      });
      mark.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          activateByItemIds(coveringIds, { scrollToCard: true, pulseCards: true });
        }
      });

      els.sourceTextView.appendChild(mark);
    }
  }

  function renderTelemetry(resp, options = {}) {
    const stats = resp.verification_stats || {};
    els.totalCandidatesBadge.textContent = `${stats.total_candidates ?? 0} candidates`;

    const metrics = [
      { label: "Confirmed", full: "Confirmed items", value: stats.confirmed_count ?? 0 },
      { label: "Unclear", full: "Unclear items", value: stats.unclear_count ?? 0 },
      { label: "Missing", full: "Missing items", value: stats.missing_count ?? 0 },
      { label: "Quotes Verified", full: "Quotes verified", value: stats.quotes_verified ?? 0 },
      { label: "Downgraded", full: "Quotes rejected or downgraded", value: stats.quotes_rejected_or_downgraded ?? 0 },
      { label: "Vague Caught", full: "Vague terms downgraded", value: stats.vague_terms_downgraded ?? 0 },
      { label: "Scope Flags", full: "Claim-scope flags", value: stats.claim_scope_flagged ?? 0 },
      { label: "Gaps Added", full: "Dependency gaps added", value: stats.dependency_gaps_added ?? 0 },
    ];

    clearChildren(els.telemetryGrid);
    metrics.forEach((metric) => {
      const cell = createEl("div", "telemetry-cell");
      cell.title = metric.full;
      const valEl = createEl("span", "telemetry-value", String(metric.value));
      cell.appendChild(valEl);
      cell.appendChild(createEl("span", "telemetry-label", metric.label));
      els.telemetryGrid.appendChild(cell);
      if (options.animateNumbers) {
        animateCountUp(valEl, metric.value, 450);
      }
    });

    clearChildren(els.auditLogList);
    const items = Array.isArray(resp.items) ? resp.items : [];
    const noteEntries = [];
    items.forEach((item) => {
      if (Array.isArray(item.verification_notes)) {
        item.verification_notes.forEach((note) => {
          if (typeof note === "string" && note.trim().length > 0) {
            noteEntries.push({ title: item.title, status: item.status, note: note.trim() });
          }
        });
      }
    });

    els.auditCountBadge.textContent = `${noteEntries.length} ${noteEntries.length === 1 ? "note" : "notes"}`;

    if (noteEntries.length === 0) {
      els.auditLogList.appendChild(
        createEl("div", "audit-empty", "No verification overrides or warnings recorded.")
      );
    } else {
      noteEntries.forEach((entry) => {
        const row = createEl("div", "audit-entry");
        row.appendChild(
          createEl("span", "audit-entry-title", `${entry.title} [${entry.status}]`)
        );
        row.appendChild(createEl("span", "", entry.note));
        els.auditLogList.appendChild(row);
      });
    }
  }

  // ---------- Rendering: Right Pane Section A (Requirement Triage) ----------

  function buildTriageCard(item) {
    const statusClass =
      item.status === "Confirmed"
        ? "item-confirmed"
        : item.status === "Unclear"
        ? "item-unclear"
        : "item-missing";

    const card = createEl("article", `item-card ${statusClass}`);
    card.dataset.itemId = item.id;
    card.tabIndex = 0;
    attachSurfaceSheen(card);

    const top = createEl("div", "item-card-top");
    top.appendChild(createEl("span", "badge badge-category", item.category));

    if (item.status !== "Missing" && item.needs_human_review === true) {
      top.appendChild(createEl("span", "badge badge-review", "Review Scope Claim"));
    }
    card.appendChild(top);

    card.appendChild(createEl("h3", "item-title", item.title));
    card.appendChild(createEl("p", "item-summary", item.summary));

    const hasOffsets = Number.isInteger(item.span_start) && Number.isInteger(item.span_end);
    if (item.exact_quote || hasOffsets) {
      const quoteRow = createEl("div", "item-quote-row");
      if (item.exact_quote) {
        quoteRow.appendChild(createEl("span", "item-quote", `"${item.exact_quote}"`));
      }
      if (hasOffsets) {
        quoteRow.appendChild(
          createEl("span", "mono-badge", `chars ${item.span_start}–${item.span_end}`)
        );
      }
      card.appendChild(quoteRow);
    }

    const notes = Array.isArray(item.verification_notes)
      ? item.verification_notes.filter((n) => typeof n === "string" && n.trim().length > 0)
      : [];
    if (notes.length > 0) {
      const notesBox = createEl("div", "item-notes");
      notes.forEach((note) => {
        notesBox.appendChild(createEl("span", "", note));
      });
      card.appendChild(notesBox);
    }

    card.addEventListener("mouseenter", () => {
      activateByItemIds([item.id]);
    });
    card.addEventListener("mouseleave", () => {
      clearActiveHighlights();
    });
    card.addEventListener("click", () => {
      activateByItemIds([item.id], { scrollToMark: true, pulseMarks: true });
    });
    card.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        activateByItemIds([item.id], { scrollToMark: true, pulseMarks: true });
      }
    });

    return card;
  }

  function renderTriage(resp) {
    const items = Array.isArray(resp.items) ? resp.items : [];
    const confirmed = items.filter((i) => i.status === "Confirmed");
    const unclear = items.filter((i) => i.status === "Unclear");
    const missing = items.filter((i) => i.status === "Missing");

    els.countConfirmed.textContent = String(confirmed.length);
    els.countUnclear.textContent = String(unclear.length);
    els.countMissing.textContent = String(missing.length);

    const groups = [
      { listEl: els.listConfirmed, data: confirmed, emptyMsg: "No client-confirmed items verified." },
      { listEl: els.listUnclear, data: unclear, emptyMsg: "No vague or unclear items flagged." },
      { listEl: els.listMissing, data: missing, emptyMsg: "No missing critical decisions detected." },
    ];

    groups.forEach(({ listEl, data, emptyMsg }) => {
      clearChildren(listEl);
      if (data.length === 0) {
        listEl.appendChild(createEl("div", "triage-empty", emptyMsg));
      } else {
        data.forEach((item) => listEl.appendChild(buildTriageCard(item)));
      }
    });
  }

  // ---------- Rendering: Right Pane Section B (Brief & Checklist) ----------

  function renderBriefFields() {
    clearChildren(els.briefFieldsList);
    if (!state.workingState) return;

    state.workingState.briefSections.forEach((field) => {
      const isEmptyNonEdited =
        field.provenance !== "User Edited" && (!field.value || field.value.trim() === "");
      if (isEmptyNonEdited) {
        field.value = "To be confirmed";
        field.provenance = "To be confirmed";
      }

      const row = createEl("div", "brief-field-row");
      const header = createEl("div", "brief-field-header");

      const label = createEl("label", "brief-field-label", field.label);
      const inputId = `brief-field-${field.key}`;
      label.setAttribute("for", inputId);

      const badge = createEl("span", getProvenanceBadgeClass(field.provenance), field.provenance);
      header.appendChild(label);
      header.appendChild(badge);

      const textarea = createEl("textarea", "brief-field-textarea");
      textarea.id = inputId;
      textarea.rows = 1;
      textarea.value = field.value;

      textarea.addEventListener("input", () => {
        autoSizeTextarea(textarea);
        field.value = textarea.value;
        field.provenance = "User Edited";
        badge.className = getProvenanceBadgeClass("User Edited");
        badge.textContent = "User Edited";
        persistState();
      });

      row.appendChild(header);
      row.appendChild(textarea);
      els.briefFieldsList.appendChild(row);

      window.requestAnimationFrame(() => autoSizeTextarea(textarea));
    });
  }

  function renderChecklist() {
    clearChildren(els.checklistItems);
    if (!state.workingState) return;

    const list = state.workingState.checklist;
    els.checklistCount.textContent = `${list.length} ${list.length === 1 ? "item" : "items"}`;

    list.forEach((item, index) => {
      const row = createEl("div", `checklist-row${item.checked ? " is-checked" : ""}`);

      const { wrapper: checkWrapper } = createAnimatedCheckbox({
        checked: Boolean(item.checked),
        ariaLabel: `Toggle deliverable: ${item.text}`,
        onChange: (checked) => {
          item.checked = checked;
          row.classList.toggle("is-checked", checked);
          persistState();
        },
      });

      const body = createEl("div", "checklist-body");
      const top = createEl("div", "checklist-top");

      const textInput = document.createElement("input");
      textInput.type = "text";
      textInput.className = "text-input checklist-text-input";
      textInput.value = item.text;
      textInput.setAttribute("aria-label", "Deliverable text");

      const badgeInfo = getChecklistBadgeInfo(item);
      const badge = createEl("span", badgeInfo.className, badgeInfo.label);

      textInput.addEventListener("input", () => {
        item.text = textInput.value;
        item.provenance = "User Edited";
        badge.className = "badge badge-edited";
        badge.textContent = "User Edited";
        persistState();
      });

      top.appendChild(textInput);
      top.appendChild(badge);

      if (item.isCustom) {
        const delBtn = createEl("button", "btn-icon-delete", "Delete");
        delBtn.type = "button";
        delBtn.setAttribute("aria-label", `Delete custom deliverable: ${item.text}`);
        delBtn.addEventListener("click", () => {
          state.workingState.checklist.splice(index, 1);
          renderChecklist();
          updateFilterTabCounts();
          positionFilterIndicator(false);
          persistState();
        });
        top.appendChild(delBtn);
      }

      body.appendChild(top);

      if (item.exact_quote) {
        body.appendChild(createEl("div", "checklist-quote", `Source quote: "${item.exact_quote}"`));
      }

      row.appendChild(checkWrapper);
      row.appendChild(body);
      els.checklistItems.appendChild(row);
    });
  }

  // ---------- Rendering: Right Pane Section C (Client Questions) ----------

  function renderQuestions() {
    clearChildren(els.questionsList);
    if (!state.workingState) return;

    state.workingState.questions.forEach((q, idx) => {
      const row = createEl("div", "question-row");

      const { wrapper: checkWrapper } = createAnimatedCheckbox({
        checked: Boolean(q.selected),
        ariaLabel: `Include question ${idx + 1} in client message`,
        onChange: (checked) => {
          q.selected = checked;
          persistState();
        },
      });

      const body = createEl("div", "question-body");
      const meta = createEl("div", "question-meta");
      const priorityClass = q.priority === "Blocker" ? "badge badge-blocker" : "badge badge-clarifier";
      meta.appendChild(createEl("span", priorityClass, q.priority));
      meta.appendChild(createEl("span", "mono-badge", `Q${idx + 1}`));

      const textarea = createEl("textarea", "question-textarea");
      textarea.rows = 1;
      textarea.value = q.question;
      textarea.setAttribute("aria-label", `Client question ${idx + 1}`);
      textarea.addEventListener("input", () => {
        autoSizeTextarea(textarea);
        q.question = textarea.value;
        persistState();
      });

      body.appendChild(meta);
      body.appendChild(textarea);
      if (q.reason) {
        body.appendChild(createEl("p", "question-reason", `Why it matters: ${q.reason}`));
      }

      row.appendChild(checkWrapper);
      row.appendChild(body);
      els.questionsList.appendChild(row);

      window.requestAnimationFrame(() => autoSizeTextarea(textarea));
    });
  }

  // ---------- View Filter with True FLIP Animation ----------

  function positionFilterIndicator(animate = true) {
    const indicator = els.filterPillIndicator;
    const activePill = els.filterPills.find((p) => p.classList.contains("is-active"));
    if (!indicator || !activePill) return;

    if (!animate || prefersReducedMotion()) {
      indicator.style.transition = "none";
    } else {
      indicator.style.transition = "";
    }

    indicator.style.width = `${activePill.offsetWidth}px`;
    indicator.style.height = `${activePill.offsetHeight}px`;
    indicator.style.transform = `translate(${activePill.offsetLeft}px, ${activePill.offsetTop}px)`;

    if (!animate || prefersReducedMotion()) {
      void indicator.offsetWidth;
      indicator.style.transition = "";
    }
  }

  function setActiveView(view, options = {}) {
    const sections = [els.sectionTriage, els.sectionBrief, els.sectionQuestions];
    const shouldFlip = Boolean(options.animate) && !prefersReducedMotion();

    const firstRects = new Map();
    if (shouldFlip) {
      sections.forEach((sec) => {
        if (!sec.classList.contains("hidden")) {
          firstRects.set(sec, sec.getBoundingClientRect());
        }
      });
    }

    state.activeView = view;
    els.filterPills.forEach((pill) => {
      const isMatch = pill.dataset.view === view;
      pill.classList.toggle("is-active", isMatch);
      pill.setAttribute("aria-selected", isMatch ? "true" : "false");
    });

    els.sectionTriage.classList.toggle("hidden", view !== "all" && view !== "triage");
    els.sectionBrief.classList.toggle("hidden", view !== "all" && view !== "brief");
    els.sectionQuestions.classList.toggle("hidden", view !== "all" && view !== "questions");

    if (view === "all" || view === "brief") {
      els.briefFieldsList.querySelectorAll("textarea").forEach(autoSizeTextarea);
    }
    if (view === "all" || view === "questions") {
      els.questionsList.querySelectorAll("textarea").forEach(autoSizeTextarea);
    }

    positionFilterIndicator(Boolean(options.animate));

    if (shouldFlip) {
      sections.forEach((sec) => {
        if (sec.classList.contains("hidden") || typeof sec.animate !== "function") return;
        const lastRect = sec.getBoundingClientRect();
        const firstRect = firstRects.get(sec);
        if (firstRect) {
          const dx = firstRect.left - lastRect.left;
          const dy = firstRect.top - lastRect.top;
          if (Math.abs(dx) > 0.5 || Math.abs(dy) > 0.5) {
            sec.animate(
              [
                { transform: `translate(${dx}px, ${dy}px)` },
                { transform: "translate(0, 0)" },
              ],
              { duration: 280, easing: SPRING_EASE }
            );
          }
        } else {
          sec.animate(
            [
              { opacity: 0, transform: "translateY(8px)" },
              { opacity: 1, transform: "translateY(0)" },
            ],
            { duration: 260, easing: SPRING_EASE }
          );
        }
      });
    }
  }

  // ---------- Staggered Audit Cascade ----------

  function runCompileCascade() {
    if (prefersReducedMotion()) return;
    const cascadeTargets = [
      els.readinessStrip,
      document.querySelector(".source-card"),
      document.querySelector(".telemetry-card"),
      document.querySelector(".workspace-toolbar"),
      ...Array.from(document.querySelectorAll(".item-card")),
    ].filter(Boolean);

    cascadeTargets.forEach((el, idx) => {
      if (typeof el.animate !== "function") return;
      el.animate(
        [
          { opacity: 0, transform: "translateY(10px)" },
          { opacity: 1, transform: "translateY(0)" },
        ],
        {
          duration: 340,
          delay: idx * 32,
          easing: SPRING_EASE,
          fill: "backwards",
        }
      );
    });
  }

  // ---------- Render Entire Workspace ----------

  function renderWorkspace(options = {}) {
    if (!state.compiledResponse || !state.workingState) {
      els.workspaceShell.classList.add("hidden");
      renderModePill(null);
      setComposerCollapsed(false, { animate: Boolean(options.animateComposer) });
      updateOutOfSyncState();
      updateClearDraftVisibility();
      return;
    }

    els.workspaceShell.classList.remove("hidden");
    renderModePill(state.compiledResponse);
    const targetCollapsed =
      options.composerCollapsed !== undefined
        ? options.composerCollapsed
        : state.composerCollapsed;
    setComposerCollapsed(targetCollapsed, { animate: Boolean(options.animateComposer) });
    renderReadinessStrip(state.compiledResponse, { animateNumbers: Boolean(options.animateCompile) });
    renderSourceText(state.compiledResponse, { sweep: Boolean(options.animateCompile) });
    renderTelemetry(state.compiledResponse, { animateNumbers: Boolean(options.animateCompile) });
    renderTriage(state.compiledResponse);
    renderBriefFields();
    renderChecklist();
    renderQuestions();
    updateFilterTabCounts();
    setActiveView(state.activeView, { animate: false });
    window.requestAnimationFrame(() => positionFilterIndicator(false));
    updateOutOfSyncState();
    updateAutosaveStatus();
    updateClearDraftVisibility();

    if (options.animateCompile) {
      runCompileCascade();
    }
  }

  // ---------- Export Formatting ----------

  function formatClientQuestionsText() {
    if (!state.workingState) return "";
    const selected = state.workingState.questions.filter(
      (q) => q.selected && q.question.trim().length > 0
    );
    if (selected.length === 0) {
      return "Hi, thanks for sharing the details! Everything looks clear on our side.";
    }
    const lines = selected.map((q, idx) => `${idx + 1}. ${q.question.trim()}`);
    return (
      "Hi, thanks for sharing the details! Before I lock in the scope, timeline, and quote, could you quickly confirm a few points?\n\n" +
      lines.join("\n")
    );
  }

  function formatFullBriefMarkdown() {
    if (!state.workingState || !state.compiledResponse) return "";

    const modeLabel =
      state.compiledResponse.mode === "gemini_verified"
        ? `Gemini Verified (${state.compiledResponse.model_used || "Gemini"})`
        : "Offline Rule Fallback";

    const lines = [
      "# Project Brief (BriefReady)",
      "",
      `> Verification Mode: ${modeLabel}`,
      "",
      "## Brief Sections",
      "",
    ];

    state.workingState.briefSections.forEach((sec) => {
      lines.push(`### ${sec.label} [${sec.provenance}]`);
      lines.push(sec.value.trim() || "To be confirmed");
      lines.push("");
    });

    lines.push("## Deliverables Checklist", "");
    state.workingState.checklist.forEach((item) => {
      const box = item.checked ? "x" : " ";
      const statusLabel = item.provenance === "User Edited" ? "User Edited" : item.status;
      lines.push(`- [${box}] ${item.text.trim()} [${statusLabel}]`);
    });
    lines.push("");

    const responseItems = Array.isArray(state.compiledResponse.items)
      ? state.compiledResponse.items
      : [];
    const confirmedItems = responseItems.filter((item) => item.status === "Confirmed");
    lines.push("## Confirmed (with source quotes)", "");
    confirmedItems.forEach((item) => {
      lines.push(`- ${item.title} — "${item.exact_quote || ""}"`);
    });
    if (confirmedItems.length === 0) lines.push("_None verified._");
    lines.push("");

    const unclearItems = responseItems.filter((item) => item.status === "Unclear");
    lines.push("## Unclear wording", "");
    unclearItems.forEach((item) => {
      lines.push(`- ${item.title}${item.exact_quote ? ` — "${item.exact_quote}"` : ""}`);
    });
    if (unclearItems.length === 0) lines.push("_None flagged._");
    lines.push("");

    const missingItems = responseItems.filter((item) => item.status === "Missing");
    lines.push("## Missing decisions (To be confirmed)", "");
    missingItems.forEach((item) => lines.push(`- ${item.title}`));
    if (missingItems.length === 0) lines.push("_None._");
    lines.push("");

    lines.push("## Original request", "");
    String(state.compiledResponse.original_text || "")
      .split(/\r\n|\n|\r/)
      .forEach((line) => lines.push(`> ${line}`));
    lines.push("");

    const selectedQuestions = state.workingState.questions.filter(
      (q) => q.selected && q.question.trim().length > 0
    );
    lines.push("## Client Questions", "");
    if (selectedQuestions.length === 0) {
      lines.push("_No open client questions selected._");
    } else {
      selectedQuestions.forEach((q, idx) => {
        lines.push(`${idx + 1}. [${q.priority}] ${q.question.trim()}`);
      });
    }

    return lines.join("\n");
  }

  // ---------- API Calls ----------

  async function fetchHealth() {
    try {
      const res = await fetch("/api/health");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      els.healthPill.classList.remove("is-error");
      els.healthPill.classList.add("is-healthy");
      els.healthText.textContent = data.gemini_configured
        ? "API Healthy · Gemini Ready"
        : "API Healthy · Offline Fallback Only";
      els.healthPill.title = `Backend v${data.version || "1.0.0"} · Default model: ${data.model || "n/a"}`;
    } catch (_) {
      els.healthPill.classList.remove("is-healthy");
      els.healthPill.classList.add("is-error");
      els.healthText.textContent = "API Unreachable";
    }
  }

  async function fetchSamples() {
    try {
      const res = await fetch("/api/samples");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const samples = await res.json();
      clearChildren(els.samplesContainer);

      if (!Array.isArray(samples) || samples.length === 0) {
        els.samplesContainer.appendChild(createEl("span", "samples-loading", "No samples available."));
        return;
      }

      samples.forEach((sample) => {
        const chip = createEl("button", "sample-chip", sample.label);
        chip.type = "button";
        chip.dataset.sampleId = sample.id;
        chip.addEventListener("click", () => {
          els.rawTextInput.value = sample.text;
          state.rawText = sample.text;
          updateCharCounter();
          updateOutOfSyncState();
          hideError();
          persistState();
          els.rawTextInput.focus();
        });
        els.samplesContainer.appendChild(chip);
      });
    } catch (_) {
      clearChildren(els.samplesContainer);
      els.samplesContainer.appendChild(
        createEl("span", "samples-loading", "Could not load sample chips.")
      );
    }
  }

  function setLoading(loading) {
    state.isLoading = loading;
    els.compileBtn.disabled = loading;
    els.compileSpinner.classList.toggle("hidden", !loading);
    els.compileBtnLabel.textContent = loading ? "Compiling…" : "Compile Brief";
  }

  function cleanServerErrorMessage(msg) {
    return String(msg || "")
      .replace(/^Value error,\s*/i, "")
      .replace(/^raw_text\s*[:\-]?\s*/i, "")
      .trim();
  }

  async function compileBrief() {
    if (state.isLoading) return;
    hideError();

    const rawText = els.rawTextInput.value;
    const trimmedLen = Array.from(rawText.trim()).length;
    if (trimmedLen < MIN_CHARS) {
      showError("Please paste at least 10 characters of a client request.");
      return;
    }
    if (trimmedLen > MAX_CHARS) {
      showError("Please keep your client request under 10,000 characters.");
      return;
    }

    const forceFallback = els.forceFallbackCheckbox.checked;
    state.rawText = rawText;
    state.forceFallback = forceFallback;

    const controller = typeof AbortController === "function" ? new AbortController() : null;
    const timeoutId = controller
      ? window.setTimeout(() => controller.abort(), 50000)
      : null;

    setLoading(true);
    try {
      const res = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller ? controller.signal : undefined,
        body: JSON.stringify({
          raw_text: rawText,
          force_fallback: forceFallback,
        }),
      });

      if (!res.ok) {
        let errorMsg = `Request failed (HTTP ${res.status})`;
        try {
          const errBody = await res.json();
          if (Array.isArray(errBody.detail) && errBody.detail.length > 0) {
            errorMsg = errBody.detail
              .map((d) => cleanServerErrorMessage(d.msg || String(d)))
              .filter(Boolean)
              .join("; ");
          } else if (typeof errBody.detail === "string") {
            errorMsg = cleanServerErrorMessage(errBody.detail);
          }
        } catch (_) {
          // Keep HTTP status fallback
        }
        showError(errorMsg || `Request failed (HTTP ${res.status})`);
        return;
      }

      const data = await res.json();
      state.compiledResponse = data;
      state.workingState = buildWorkingStateFromResponse(data);
      renderWorkspace({
        composerCollapsed: true,
        animateComposer: true,
        animateCompile: true,
      });
      persistState();
    } catch (err) {
      const msg =
        err && err.name === "AbortError"
          ? "Request timed out waiting for the BriefReady API."
          : "Network error: could not reach the BriefReady API.";
      showError(msg, { showFallbackAction: true });
    } finally {
      if (timeoutId !== null) window.clearTimeout(timeoutId);
      setLoading(false);
    }
  }

  // ---------- Event Wiring ----------

  function bindEvents() {
    els.rawTextInput.addEventListener("input", () => {
      state.rawText = els.rawTextInput.value;
      updateCharCounter();
      updateOutOfSyncState();
      hideError();
      if (state.rawText.trim().length === 0 && !state.compiledResponse) {
        clearPersistedState();
      } else {
        persistState();
      }
    });

    els.forceFallbackCheckbox.addEventListener("change", () => {
      state.forceFallback = els.forceFallbackCheckbox.checked;
      syncFallbackSwitchAria();
      if (hasPersistedDraft() || state.compiledResponse || state.rawText.trim().length > 0) {
        persistState();
      }
    });

    els.compileBtn.addEventListener("click", compileBrief);

    els.expandComposerBtn.addEventListener("click", () => {
      setComposerCollapsed(false, { animate: true });
      els.rawTextInput.focus();
    });

    els.clearInputBtn.addEventListener("click", () => {
      els.rawTextInput.value = "";
      state.rawText = "";
      updateCharCounter();
      updateOutOfSyncState();
      hideError();
      if (!state.compiledResponse) {
        clearPersistedState();
      } else {
        persistState();
      }
      els.rawTextInput.focus();
    });

    els.clearDraftBtn.addEventListener("click", () => {
      clearPersistedState();
      state.rawText = "";
      state.forceFallback = false;
      state.activeView = "all";
      state.compiledResponse = null;
      state.workingState = null;
      state.composerCollapsed = false;
      state.savedAt = null;
      els.rawTextInput.value = "";
      els.forceFallbackCheckbox.checked = false;
      syncFallbackSwitchAria();
      updateCharCounter();
      hideError();
      renderWorkspace();
      els.rawTextInput.focus();
    });

    els.resetEditsBtn.addEventListener("click", () => {
      if (!state.compiledResponse) return;
      state.workingState = buildWorkingStateFromResponse(state.compiledResponse);
      persistState();
      renderReadinessStrip(state.compiledResponse);
      renderBriefFields();
      renderChecklist();
      renderQuestions();
      updateFilterTabCounts();
      positionFilterIndicator(false);
      updateAutosaveStatus();
    });

    els.addDeliverableForm.addEventListener("submit", (e) => {
      e.preventDefault();
      if (!state.workingState) return;
      const text = els.newDeliverableInput.value.trim();
      if (!text) return;

      state.workingState.checklist.push({
        id: `custom-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        text,
        status: "To be confirmed",
        provenance: "User Edited",
        exact_quote: null,
        source_item_id: null,
        checked: true,
        isCustom: true,
      });

      els.newDeliverableInput.value = "";
      renderChecklist();
      updateFilterTabCounts();
      positionFilterIndicator(false);
      persistState();
    });

    els.filterPills.forEach((pill) => {
      pill.addEventListener("click", () => {
        setActiveView(pill.dataset.view, { animate: true });
        persistState();
      });
    });

    window.addEventListener("resize", () => {
      positionFilterIndicator(false);
      els.briefFieldsList.querySelectorAll("textarea").forEach(autoSizeTextarea);
      els.questionsList.querySelectorAll("textarea").forEach(autoSizeTextarea);
    });

    els.copyBriefBtn.addEventListener("click", async () => {
      const md = formatFullBriefMarkdown();
      const ok = await copyText(md);
      if (!ok) {
        showToast("Clipboard copy failed — please copy manually");
        return;
      }
      flashButtonCopied(
        els.copyBriefBtn,
        "Copy Full Brief (MD)",
        "Copied full brief (Markdown)"
      );
    });

    els.copyQuestionsTopBtn.addEventListener("click", async () => {
      const selectedCount = state.workingState
        ? state.workingState.questions.filter(
            (q) => q.selected && q.question.trim().length > 0
          ).length
        : 0;
      if (selectedCount === 0) {
        window.clearTimeout(els.copyQuestionsTopBtn._copyTimer);
        els.copyQuestionsTopBtn.textContent =
          els.copyQuestionsTopBtn.dataset.defaultLabel || "Copy Client Questions";
        els.copyQuestionsTopBtn.classList.remove("is-copied");
        showToast("Select at least 1 question to copy");
        return;
      }
      const txt = formatClientQuestionsText();
      const ok = await copyText(txt);
      if (!ok) {
        showToast("Clipboard copy failed — please copy manually");
        return;
      }
      const toastMsg =
        selectedCount === 1
          ? "Copied 1 client question"
          : `Copied ${selectedCount} client questions`;
      flashButtonCopied(
        els.copyQuestionsTopBtn,
        "Copy Client Questions",
        toastMsg
      );
    });
  }

  // ---------- Bootstrap ----------

  function init() {
    attachSurfaceSheen(document.querySelector(".source-card"));
    attachSurfaceSheen(document.querySelector(".telemetry-card"));

    const saved = loadPersistedState();
    if (saved) {
      state.rawText = typeof saved.rawText === "string" ? saved.rawText : "";
      state.forceFallback = Boolean(saved.forceFallback);
      state.activeView = saved.activeView || "all";
      state.compiledResponse = saved.compiledResponse || null;
      state.workingState = saved.workingState || null;
      state.composerCollapsed = Boolean(saved.compiledResponse);
      state.savedAt = saved.savedAt || null;

      els.rawTextInput.value = state.rawText;
      els.forceFallbackCheckbox.checked = state.forceFallback;
    }

    syncFallbackSwitchAria();
    updateCharCounter();
    bindEvents();
    renderWorkspace();
    fetchHealth();
    fetchSamples();
  }

  init();
})();
