(function () {
  const shellConfig = window.wagtailAiGenerationConfig;
  if (!shellConfig || !shellConfig.generateUrl || !shellConfig.contextUrl) {
    return;
  }

  let blockObserver = null;
  let blockBootTimer = null;

  function resolveLocale() {
    const lang = (document.documentElement.getAttribute("lang") || "en").toLowerCase();
    if (lang.indexOf("ar") === 0) {
      return "ar";
    }
    if (lang.indexOf("fr") === 0) {
      return "fr";
    }
    return "en";
  }

  function getMessageMap() {
    const i18n = shellConfig.messagesI18n;
    if (i18n && typeof i18n === "object") {
      const locale = resolveLocale();
      if (i18n[locale]) {
        return i18n[locale];
      }
      if (i18n.en) {
        return i18n.en;
      }
    }
    return shellConfig.messages || {};
  }

  function getPageId() {
    const pathMatch = window.location.pathname.match(/\/pages\/(\d+)\/edit\/?$/);
    if (pathMatch) {
      return Number.parseInt(pathMatch[1], 10);
    }

    const idInput = document.querySelector('input[name="id"]');
    if (idInput && /^\d+$/.test(idInput.value)) {
      return Number.parseInt(idInput.value, 10);
    }

    return null;
  }

  function getCsrfToken() {
    const input = document.querySelector("[name=csrfmiddlewaretoken]");
    if (input && input.value) {
      return input.value;
    }

    const cookieValue = document.cookie
      .split(";")
      .map(function (chunk) {
        return chunk.trim();
      })
      .find(function (chunk) {
        return chunk.startsWith("csrftoken=");
      });

    return cookieValue ? decodeURIComponent(cookieValue.split("=")[1]) : "";
  }

  let ctx = null;
  let rootEl = null;
  let modeSelect = null;
  let sectionField = null;
  let sectionSelect = null;
  let modeHelpEl = null;
  let requestInput = null;
  let statusEl = null;
  let providerModelField = null;
  let providerModelSelect = null;
  let generateBtn = null;
  let workflowTabs = null;
  let agentPanel = null;
  let externalPanel = null;
  let agentIntroEl = null;
  let externalIntroEl = null;
  let syncingProviderModel = false;
  let copyBtn = null;
  let pasteBtn = null;
  let activeWorkflow = "external";
  let activeStreamFieldName =
    shellConfig.defaultStreamField || shellConfig.bodyFieldName || null;
  let streamFieldSelect = null;
  let streamFieldField = null;

  function t(key, fallback) {
    const MSG = getMessageMap();
    return MSG[key] !== undefined ? MSG[key] : fallback;
  }

  function modeHelpMap() {
    return getMessageMap().modeHelp || {};
  }

  function mountShell() {
    rootEl = document.createElement("div");
    rootEl.id = "ai-gen-bubble-root";
    rootEl.className = "ai-gen-bubble";
    rootEl.hidden = true;
    rootEl.innerHTML =
      '<button type="button" class="ai-gen-bubble__launcher" aria-label="' +
      escapeAttr(t("openLabel", "Open AI assistant")) +
      '">' +
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">' +
      '<path d="M12 3l1.5 4.5L18 9l-4.5 1.5L12 15l-1.5-4.5L6 9l4.5-1.5L12 3z"/>' +
      '<path d="M5 19h14"/>' +
      "</svg></button>" +
      '<div class="ai-gen-bubble__window" role="dialog" aria-labelledby="ai-gen-bubble-title">' +
      '<div class="ai-gen-bubble__header">' +
      '<p class="ai-gen-bubble__title" id="ai-gen-bubble-title">' +
      escapeHtml(t("title", "AI assistant")) +
      "</p>" +
      '<button type="button" class="ai-gen-bubble__close" aria-label="' +
      escapeAttr(t("closeLabel", "Close")) +
      '">&times;</button>' +
      "</div>" +
      '<div class="ai-gen-bubble__body">' +
      '<p class="ai-gen-bubble__loading" id="ai-gen-bubble-loading">' +
      escapeHtml(t("loading", "Loading…")) +
      "</p>" +
      '<div id="ai-gen-bubble-form" hidden>' +
      '<p class="ai-gen-bubble__intro">' +
      escapeHtml(t("intro", "")) +
      "</p>" +
      '<div class="ai-gen-bubble__field" id="ai-gen-bubble-stream-field" hidden>' +
      '<label for="ai-gen-bubble-stream-field-select">' +
      escapeHtml(t("streamFieldLabel", "StreamField")) +
      "</label>" +
      '<select id="ai-gen-bubble-stream-field-select"></select>' +
      "</div>" +
      '<div class="ai-gen-bubble__workflow-tabs" id="ai-gen-bubble-workflow-tabs" role="tablist" hidden>' +
      '<button type="button" class="ai-gen-bubble__workflow-tab" data-workflow="agent" id="ai-gen-tab-agent">' +
      escapeHtml(t("workflowAgent", "In-app agent")) +
      "</button>" +
      '<button type="button" class="ai-gen-bubble__workflow-tab is-active" data-workflow="external" id="ai-gen-tab-external">' +
      escapeHtml(t("workflowExternal", "External copy / paste")) +
      "</button>" +
      "</div>" +
      '<div class="ai-gen-bubble__field">' +
      '<label for="ai-gen-bubble-mode">' +
      escapeHtml(t("modeLabel", "Apply mode")) +
      "</label>" +
      '<select id="ai-gen-bubble-mode">' +
      '<option value="auto">' +
      escapeHtml(t("modeAuto", "Auto")) +
      "</option>" +
      '<option value="append">' +
      escapeHtml(t("modeAppend", "Add section(s)")) +
      "</option>" +
      '<option value="replace_section">' +
      escapeHtml(t("modeReplaceSection", "Replace one section")) +
      "</option>" +
      '<option value="edit">' +
      escapeHtml(t("modeEdit", "Edit one section")) +
      "</option>" +
      '<option value="replace">' +
      escapeHtml(t("modeReplace", "Replace entire body")) +
      "</option>" +
      "</select>" +
      '<p class="ai-gen-bubble__mode-help" id="ai-gen-bubble-mode-help"></p>' +
      "</div>" +
      '<div class="ai-gen-bubble__field" id="ai-gen-bubble-section-field" hidden>' +
      '<label for="ai-gen-bubble-target-section">' +
      escapeHtml(t("sectionLabel", "Target section")) +
      "</label>" +
      '<select id="ai-gen-bubble-target-section"></select>' +
      "</div>" +
      '<div class="ai-gen-bubble__field">' +
      '<label for="ai-gen-bubble-request">' +
      escapeHtml(t("requestLabel", "What do you want?")) +
      "</label>" +
      '<textarea id="ai-gen-bubble-request" placeholder="' +
      escapeAttr(t("requestPlaceholder", "")) +
      '"></textarea>' +
      "</div>" +
      '<div id="ai-gen-panel-agent" class="ai-gen-bubble__workflow-panel" hidden>' +
      '<p class="ai-gen-bubble__workflow-hint" id="ai-gen-agent-intro"></p>' +
      '<div class="ai-gen-bubble__links" id="ai-gen-connection-links"></div>' +
      '<div class="ai-gen-bubble__field" id="ai-gen-bubble-provider-model-field" hidden>' +
      '<label for="ai-gen-bubble-provider-model">' +
      escapeHtml(t("providerModelLabel", "Provider / model")) +
      "</label>" +
      '<select id="ai-gen-bubble-provider-model"></select>' +
      "</div>" +
      '<div class="ai-gen-bubble__actions">' +
      '<button type="button" class="ai-gen-bubble__btn-primary" id="ai-gen-bubble-generate" disabled>' +
      escapeHtml(t("generateApply", "Generate and apply")) +
      "</button>" +
      "</div>" +
      "</div>" +
      '<div id="ai-gen-panel-external" class="ai-gen-bubble__workflow-panel">' +
      '<p class="ai-gen-bubble__workflow-hint" id="ai-gen-external-intro"></p>' +
      '<div class="ai-gen-bubble__actions">' +
      '<button type="button" id="ai-gen-bubble-copy">' +
      escapeHtml(t("copyPrompt", "Copy prompt")) +
      "</button>" +
      '<button type="button" class="ai-gen-bubble__btn-primary" id="ai-gen-bubble-paste">' +
      escapeHtml(t("pasteResponse", "Paste AI response")) +
      "</button>" +
      "</div>" +
      "</div>" +
      '<p class="ai-gen-bubble__status" id="ai-gen-bubble-status"></p>' +
      "</div></div></div>";

    document.body.appendChild(rootEl);

    if (document.documentElement.getAttribute("dir") === "rtl") {
      rootEl.setAttribute("dir", "rtl");
      rootEl.style.left = "1.5rem";
      rootEl.style.right = "auto";
    }

    rootEl.querySelector(".ai-gen-bubble__launcher").addEventListener("click", openBubble);
    rootEl.querySelector(".ai-gen-bubble__close").addEventListener("click", closeBubble);

    modeSelect = rootEl.querySelector("#ai-gen-bubble-mode");
    sectionField = rootEl.querySelector("#ai-gen-bubble-section-field");
    sectionSelect = rootEl.querySelector("#ai-gen-bubble-target-section");
    modeHelpEl = rootEl.querySelector("#ai-gen-bubble-mode-help");
    requestInput = rootEl.querySelector("#ai-gen-bubble-request");
    statusEl = rootEl.querySelector("#ai-gen-bubble-status");
    workflowTabs = rootEl.querySelector("#ai-gen-bubble-workflow-tabs");
    agentPanel = rootEl.querySelector("#ai-gen-panel-agent");
    externalPanel = rootEl.querySelector("#ai-gen-panel-external");
    agentIntroEl = rootEl.querySelector("#ai-gen-agent-intro");
    externalIntroEl = rootEl.querySelector("#ai-gen-external-intro");
    providerModelField = rootEl.querySelector("#ai-gen-bubble-provider-model-field");
    providerModelSelect = rootEl.querySelector("#ai-gen-bubble-provider-model");
    generateBtn = rootEl.querySelector("#ai-gen-bubble-generate");
    copyBtn = rootEl.querySelector("#ai-gen-bubble-copy");
    pasteBtn = rootEl.querySelector("#ai-gen-bubble-paste");
    streamFieldField = rootEl.querySelector("#ai-gen-bubble-stream-field");
    streamFieldSelect = rootEl.querySelector("#ai-gen-bubble-stream-field-select");

    generateBtn.addEventListener("click", onGenerateApply);
    copyBtn.addEventListener("click", onCopyPrompt);
    pasteBtn.addEventListener("click", onPasteApply);

    workflowTabs.querySelectorAll(".ai-gen-bubble__workflow-tab").forEach(function (tab) {
      tab.addEventListener("click", function () {
        setWorkflowTab(tab.getAttribute("data-workflow"));
      });
    });
    providerModelSelect.addEventListener("change", function () {
      onProviderModelChange();
    });

    modeSelect.addEventListener("change", function () {
      setStatus("", false);
      updateModeUi();
    });

    if (streamFieldSelect) {
      streamFieldSelect.addEventListener("change", function () {
        activeStreamFieldName = streamFieldSelect.value || null;
        setStatus("", false);
        loadContext().then(function () {
          bootBlockActions();
        });
      });
    }
  }

  function modelsByProviderMap() {
    return (ctx && ctx.llms && ctx.llms.modelsByProvider) || {};
  }

  function providerModelOptionValue(connectionId, modelId) {
    return String(connectionId) + ":" + String(modelId);
  }

  function parseProviderModelSelection() {
    if (!providerModelSelect || !providerModelSelect.value) {
      return null;
    }
    const parts = providerModelSelect.value.split(":");
    if (parts.length !== 2) {
      return null;
    }
    return {
      connectionId: Number.parseInt(parts[0], 10),
      modelId: Number.parseInt(parts[1], 10),
    };
  }

  function agentSetupStatusMessages() {
    return [
      t("agentSetupRequired", "Add at least one LLM connection before using the agent."),
      t("chooseModel", "Select a provider and model."),
    ];
  }

  function clearAgentSetupStatus() {
    if (!statusEl.classList.contains("is-error")) {
      return;
    }
    if (agentSetupStatusMessages().indexOf(statusEl.textContent) !== -1) {
      setStatus("", false);
    }
  }

  function updateAgentTabStatus() {
    if (activeWorkflow !== "agent" || !generateBtn) {
      return;
    }

    const connections = (ctx && ctx.llms && ctx.llms.connections) || [];
    if (!connections.length) {
      setStatus(
        t("agentSetupRequired", "Add at least one LLM connection before using the agent."),
        true
      );
      return;
    }

    if (!providerModelSelect || !providerModelSelect.options.length) {
      setStatus(t("chooseModel", "Select a provider and model."), true);
      return;
    }

    clearAgentSetupStatus();
  }

  function populateProviderModelSelect() {
    if (!providerModelSelect || !providerModelField) {
      return;
    }

    const connections = (ctx && ctx.llms && ctx.llms.connections) || [];
    const modelsMap = modelsByProviderMap();
    const previous = parseProviderModelSelection();
    providerModelSelect.innerHTML = "";

    if (!connections.length) {
      providerModelField.hidden = true;
      generateBtn.disabled = true;
      renderConnectionLinks();
      updateAgentTabStatus();
      return;
    }

    providerModelField.hidden = false;

    let preferredValue = null;
    connections.forEach(function (conn) {
      const models = modelsMap[String(conn.providerId)] || [];
      models.forEach(function (model) {
        const option = document.createElement("option");
        const value = providerModelOptionValue(conn.id, model.id);
        option.value = value;
        const defaultTag = conn.isDefault ? " ★" : "";
        option.textContent = conn.label + " / " + model.name + defaultTag;
        providerModelSelect.appendChild(option);

        if (conn.currentModelId && model.id === conn.currentModelId) {
          preferredValue = value;
        }
        if (!preferredValue && conn.isDefault) {
          preferredValue = value;
        }
      });
    });

    if (!providerModelSelect.options.length) {
      providerModelField.hidden = true;
      generateBtn.disabled = true;
      renderConnectionLinks();
      updateAgentTabStatus();
      return;
    }

    if (previous) {
      const prevValue = providerModelOptionValue(previous.connectionId, previous.modelId);
      const hasPrevious = Array.from(providerModelSelect.options).some(function (opt) {
        return opt.value === prevValue;
      });
      if (hasPrevious) {
        preferredValue = prevValue;
      }
    }

    if (preferredValue) {
      providerModelSelect.value = preferredValue;
    } else {
      providerModelSelect.selectedIndex = 0;
    }

    generateBtn.disabled = false;
    renderConnectionLinks();
    updateAgentTabStatus();
  }

  function setCurrentModelUrl() {
    const fromCtx = (ctx && ctx.llms && ctx.llms.urls && ctx.llms.urls.setCurrentModel) || "";
    return fromCtx || shellConfig.setCurrentModelUrl || "";
  }

  async function onProviderModelChange() {
    if (syncingProviderModel) {
      return;
    }
    const selection = parseProviderModelSelection();
    const url = setCurrentModelUrl();
    if (!selection || !url || !ctx) {
      return;
    }

    syncingProviderModel = true;
    try {
      const data = await postJson(url, {
        connection_id: selection.connectionId,
        llm_model_id: selection.modelId,
      });
      if (data.connections) {
        ctx.llms.connections = data.connections;
      }
    } catch (error) {
      setStatus(error.message || t("requestFailed", "Request failed."), true);
    } finally {
      syncingProviderModel = false;
    }
  }

  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function escapeAttr(text) {
    return escapeHtml(text).replace(/"/g, "&quot;");
  }

  function openBubble() {
    rootEl.classList.add("ai-gen-bubble--open");
    if (!ctx) {
      return loadContext();
    }
    return refreshConnectionsFromApi();
  }

  function llmsUrls() {
    const fromCtx = (ctx && ctx.llms && ctx.llms.urls) || {};
    return {
      list: fromCtx.list || shellConfig.connectionsListUrl || "",
      create: fromCtx.create || shellConfig.connectionsCreateUrl || "",
      api: fromCtx.api || shellConfig.connectionsApiUrl || "",
      setCurrentModel: fromCtx.setCurrentModel || shellConfig.setCurrentModelUrl || "",
    };
  }

  function canUseAgentWorkflow() {
    return Boolean(shellConfig.llmsEnabled && shellConfig.runUrl && ctx && ctx.llms && ctx.llms.enabled);
  }

  function setWorkflowTab(workflow) {
    if (workflow === "agent" && !canUseAgentWorkflow()) {
      workflow = "external";
    }
    activeWorkflow = workflow;

    workflowTabs.querySelectorAll(".ai-gen-bubble__workflow-tab").forEach(function (tab) {
      tab.classList.toggle("is-active", tab.getAttribute("data-workflow") === workflow);
    });

    agentPanel.hidden = workflow !== "agent";
    externalPanel.hidden = workflow !== "external";
    if (workflow === "agent") {
      syncAgentConnectionUi();
      refreshConnectionsFromApi();
      updateAgentTabStatus();
    } else {
      clearAgentSetupStatus();
    }
  }

  function setupWorkflowUi() {
    if (!agentIntroEl || !externalIntroEl) {
      return;
    }

    agentIntroEl.textContent = t("agentIntro", "");
    externalIntroEl.textContent = t("externalIntro", "");

    if (canUseAgentWorkflow()) {
      workflowTabs.hidden = false;
      renderConnectionLinks();
      setWorkflowTab("agent");
    } else {
      workflowTabs.hidden = true;
      agentPanel.hidden = true;
      externalPanel.hidden = false;
      activeWorkflow = "external";
    }
  }

  function renderConnectionLinks() {
    const linksEl = rootEl.querySelector("#ai-gen-connection-links");
    if (!linksEl) {
      return;
    }
    const urls = llmsUrls();
    linksEl.innerHTML = "";
    function connectionAction(href, label, primary) {
      const el = document.createElement("a");
      el.href = href;
      el.target = "_blank";
      el.rel = "noopener";
      el.className = primary
        ? "button button-small button-secondary"
        : "button button-small bicolor button--icon button-secondary";
      el.textContent = label;
      return el;
    }

    if (urls.list) {
      linksEl.appendChild(
        connectionAction(urls.list, t("manageConnections", "Manage connections"), false)
      );
    }
    if (urls.create) {
      linksEl.appendChild(
        connectionAction(urls.create, t("addConnection", "Add connection"), true)
      );
    }
  }

  function syncAgentConnectionUi() {
    populateProviderModelSelect();
    renderConnectionLinks();
  }

  async function refreshConnectionsFromApi() {
    const urls = llmsUrls();
    if (!urls.api || !ctx) {
      return Promise.resolve();
    }

    try {
      const response = await fetch(urls.api, { credentials: "same-origin" });
      const data = await response.json();
      if (response.ok && data.connections) {
        if (!ctx.llms) {
          ctx.llms = {};
        }
        ctx.llms.connections = data.connections;
        if (data.modelsByProvider) {
          ctx.llms.modelsByProvider = data.modelsByProvider;
        }
        if (data.urls) {
          ctx.llms.urls = data.urls;
        }
        syncAgentConnectionUi();
      }
    } catch (error) {
      /* keep cached list */
    }
    return Promise.resolve();
  }

  async function openAssistantForSection(sectionIndex, mode, streamFieldName) {
    if (!rootEl) {
      return;
    }
    rootEl.hidden = false;
    rootEl.classList.add("ai-gen-bubble--open");
    if (streamFieldName) {
      activeStreamFieldName = streamFieldName;
    }
    if (!ctx || (streamFieldName && ctx.streamFieldName !== streamFieldName)) {
      await loadContext();
    }
    if (!ctx) {
      return;
    }

    const sections = ctx.currentSections || [];
    if (!sections.length) {
      setStatus(
        t("saveSectionFirst", "Save at least one body section before targeting a specific section."),
        true
      );
      return;
    }

    if (sectionIndex < 0 || sectionIndex >= sections.length) {
      setStatus(t("chooseSection", "Please choose a target section."), true);
      return;
    }

    modeSelect.value = mode === "replace_section" ? "replace_section" : "edit";
    sectionSelect.value = String(sectionIndex);
    updateModeUi();
    if (canUseAgentWorkflow()) {
      setWorkflowTab("agent");
    }
    setStatus("", false);
    requestInput.focus();
  }

  function closeBubble() {
    rootEl.classList.remove("ai-gen-bubble--open");
  }

  function getActiveStreamFieldName() {
    if (activeStreamFieldName) {
      return activeStreamFieldName;
    }
    if (ctx && ctx.streamFieldName) {
      return ctx.streamFieldName;
    }
    return shellConfig.defaultStreamField || shellConfig.bodyFieldName || null;
  }

  function populateStreamFieldSelect() {
    if (!streamFieldSelect || !streamFieldField) {
      return;
    }

    const fields = (ctx && ctx.streamFields) || [];
    streamFieldSelect.innerHTML = "";

    if (fields.length <= 1) {
      streamFieldField.hidden = true;
      if (fields.length === 1) {
        activeStreamFieldName = fields[0].name;
      }
      return;
    }

    streamFieldField.hidden = false;
    const active = getActiveStreamFieldName();

    fields.forEach(function (field) {
      const option = document.createElement("option");
      option.value = field.name;
      option.textContent = field.label || field.name;
      streamFieldSelect.appendChild(option);
    });

    if (active) {
      streamFieldSelect.value = active;
    }
    activeStreamFieldName = streamFieldSelect.value;
  }

  async function loadContext() {
    const pageId = getPageId();
    const loadingEl = rootEl.querySelector("#ai-gen-bubble-loading");
    const formEl = rootEl.querySelector("#ai-gen-bubble-form");

    if (!pageId) {
      rootEl.hidden = true;
      return;
    }

    loadingEl.hidden = false;
    formEl.hidden = true;

    try {
      let url = shellConfig.contextUrl + "?page_id=" + encodeURIComponent(String(pageId));
      const streamField = getActiveStreamFieldName();
      if (streamField) {
        url += "&stream_field=" + encodeURIComponent(streamField);
      }

      const response = await fetch(url, { credentials: "same-origin" });
      const data = await response.json();

      if (!response.ok || !data.enabled) {
        rootEl.hidden = true;
        return;
      }

      ctx = data;
      activeStreamFieldName = data.streamFieldName || data.bodyFieldName || activeStreamFieldName;
      rootEl.hidden = false;
      loadingEl.hidden = true;
      formEl.hidden = false;
      populateStreamFieldSelect();
      populateSectionSelect();
      setupWorkflowUi();
      syncAgentConnectionUi();
      updateModeUi();
    } catch (error) {
      rootEl.hidden = true;
    }
  }

  function setStatus(message, isError) {
    statusEl.textContent = message;
    statusEl.classList.toggle("is-visible", Boolean(message));
    statusEl.classList.toggle("is-error", Boolean(isError));
    statusEl.classList.toggle("is-info", Boolean(message) && !isError);
  }

  function buildSectionCatalog() {
    const sections = ctx.currentSections || [];
    if (!sections.length) {
      return "Section catalog: (empty page — use append or replace)";
    }

    return [
      "Section catalog (0-based index):",
      ...sections.map(function (section) {
        return "- #" + section.index + ": " + section.label + " [type=" + section.type + "]";
      }),
    ].join("\n");
  }

  function populateSectionSelect() {
    sectionSelect.innerHTML = "";
    (ctx.currentSections || []).forEach(function (section) {
      const option = document.createElement("option");
      option.value = String(section.index);
      option.textContent =
        "#" + (section.index + 1) + " - " + section.label + " (" + section.type + ")";
      sectionSelect.appendChild(option);
    });
  }

  function getSelectedSection() {
    const targetIndex = Number(sectionSelect.value);
    return (ctx.currentSections || []).find(function (section) {
      return section.index === targetIndex;
    });
  }

  function updateModeUi() {
    const mode = modeSelect.value;
    const help = modeHelpMap();
    modeHelpEl.textContent = help[mode] || "";

    const sections = ctx.currentSections || [];
    const currentBody = ctx.currentBody || [];
    const needsSection = mode === "edit" || mode === "replace_section";
    sectionField.hidden = !needsSection;

    if (needsSection && !sections.length) {
      modeSelect.value = currentBody.length ? "auto" : "replace";
      setStatus(t("saveSectionFirst", "Save at least one body section before targeting a section."), true);
      updateModeUi();
      return;
    }

    ["edit", "replace_section"].forEach(function (modeName) {
      const option = modeSelect.querySelector('option[value="' + modeName + '"]');
      if (option) {
        option.disabled = !sections.length;
      }
    });
  }

  function buildPrompt(userRequest) {
    const mode = modeSelect.value;
    const schemaStr = JSON.stringify(ctx.schema);
    const parts = [
      ctx.outputFormat,
      ctx.contentRules,
      ctx.nestedRules,
      ctx.blockExamples,
      ctx.workflow,
      ctx.blockGuide,
      "Schema:\n" + schemaStr,
      buildSectionCatalog(),
    ];

    const currentBody = ctx.currentBody || [];
    if (currentBody.length) {
      parts.push("Current page body:\n" + JSON.stringify(currentBody, null, 2));
    }

    if (mode === "auto") {
      parts.push(
        "Mode: auto. Analyze the request and choose the best action yourself. " +
          "Do not blindly follow a pre-selected section if the user intent points elsewhere."
      );
    } else {
      const instructions = ctx.modeInstructions || {};
      parts.push(instructions[mode] || "");
      const section = getSelectedSection();
      if ((mode === "edit" || mode === "replace_section") && section) {
        parts.push("Selected section #" + section.index + " (type: " + section.type + ").");
      }
    }

    parts.push("User request: " + userRequest.trim());
    return parts.filter(Boolean).join("\n\n");
  }

  async function onCopyPrompt() {
    const userRequest = requestInput.value.trim();
    if (!userRequest) {
      setStatus(t("describeRequest", "Please describe what you want."), true);
      requestInput.focus();
      return;
    }

    const mode = modeSelect.value;
    if ((mode === "edit" || mode === "replace_section") && !getSelectedSection()) {
      setStatus(t("chooseSection", "Please choose a target section."), true);
      return;
    }

    try {
      await navigator.clipboard.writeText(buildPrompt(userRequest));
      setStatus(t("promptCopied", "Prompt copied to clipboard."), false);
    } catch (error) {
      setStatus(error.message || t("copyFailed", "Could not copy prompt."), true);
    }
  }

  function showApplySuccess(data) {
    const modeMessages = getMessageMap().modeResult || {};
    const analysisPrefix = data.analysis ? data.analysis + " " : "";
    const suffix = modeMessages[data.mode] || modeMessages.auto || "blocks applied.";
    setStatus(
      analysisPrefix +
        data.block_count +
        " " +
        suffix +
        " " +
        (t("reloading", "Reloading page… Publish to make changes live.") || ""),
      false
    );
    window.setTimeout(function () {
      window.location.reload();
    }, 1200);
  }

  async function postJson(url, body) {
    const response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": getCsrfToken(),
      },
      body: JSON.stringify(body),
    });

    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || t("requestFailed", "Request failed."));
    }
    return data;
  }

  function validateRequestForApply() {
    if (!ctx || !ctx.pageId) {
      setStatus(t("savePageFirst", "Save the page first before applying AI blocks."), true);
      return null;
    }

    const mode = modeSelect.value;
    let targetIndex = null;

    if (mode === "edit" || mode === "replace_section") {
      const section = getSelectedSection();
      if (!section) {
        setStatus(t("chooseSection", "Please choose a target section."), true);
        return null;
      }
      targetIndex = section.index;
    }

    return { mode: mode, target_index: targetIndex };
  }

  async function onGenerateApply() {
    if (activeWorkflow !== "agent") {
      return;
    }
    if (!shellConfig.runUrl) {
      setStatus(t("requestFailed", "Request failed."), true);
      return;
    }

    const userRequest = requestInput.value.trim();
    if (!userRequest) {
      setStatus(t("describeRequest", "Please describe what you want."), true);
      requestInput.focus();
      return;
    }

    const plan = validateRequestForApply();
    if (!plan) {
      return;
    }

    const llms = ctx.llms || {};
    if (!(llms.connections || []).length) {
      setStatus(t("noConnections", "No LLM connection configured."), true);
      return;
    }

    const selection = parseProviderModelSelection();
    if (!selection) {
      setStatus(t("chooseModel", "Select a provider and model."), true);
      return;
    }

    setStatus(t("generating", "Calling your LLM and applying blocks…"), false);
    generateBtn.disabled = true;

    try {
      const data = await postJson(shellConfig.runUrl, {
        page_id: Number(ctx.pageId),
        stream_field_name: getActiveStreamFieldName(),
        user_request: userRequest,
        mode: plan.mode,
        target_index: plan.target_index,
        connection_id: selection.connectionId,
        llm_model_id: selection.modelId,
      });
      showApplySuccess(data);
      refreshConnectionsFromApi();
    } catch (error) {
      setStatus(error.message || t("requestFailed", "Request failed."), true);
      generateBtn.disabled = !(llms.connections || []).length;
    }
  }

  async function onPasteApply() {
    const plan = validateRequestForApply();
    if (!plan) {
      return;
    }

    let content;
    try {
      content = await navigator.clipboard.readText();
    } catch (error) {
      setStatus(t("clipboardReadFailed", "Could not read from clipboard."), true);
      return;
    }

    if (!content.trim()) {
      setStatus(t("clipboardEmpty", "Clipboard is empty."), true);
      return;
    }

    setStatus(t("applying", "Applying blocks…"), false);

    try {
      const data = await postJson(shellConfig.generateUrl, {
        page_id: Number(ctx.pageId),
        stream_field_name: getActiveStreamFieldName(),
        content: content,
        mode: plan.mode,
        target_index: plan.target_index,
      });
      showApplySuccess(data);
    } catch (error) {
      setStatus(error.message || t("requestFailed", "Request failed."), true);
    }
  }

  function getBodyRootElement(fieldName) {
    const name = fieldName || getActiveStreamFieldName();
    if (!name) {
      return null;
    }
    return document.getElementById(name + "-root");
  }

  function getBodyRootBlock(fieldName) {
    const rootElement = getBodyRootElement(fieldName);
    if (!rootElement || !rootElement.rootBlock) {
      return null;
    }
    return rootElement.rootBlock;
  }

  function createBlockActionButton(mode) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "button button-small button-secondary ai-gen-block-action";
    button.setAttribute("data-ai-gen-block-action", mode);
    button.textContent =
      mode === "replace_section"
        ? t("quickActionReplaceSection", "AI replace")
        : t("quickActionEdit", "AI edit");
    return button;
  }

  function enhanceBodyBlocksForField(fieldName) {
    const rootBlock = getBodyRootBlock(fieldName);
    if (!rootBlock || !Array.isArray(rootBlock.children)) {
      return;
    }

    const isActiveField = fieldName === getActiveStreamFieldName();
    const sections = isActiveField && ctx ? ctx.currentSections || [] : null;

    rootBlock.children.forEach(function (child, sectionIndex) {
      if (!child || !child.element) {
        return;
      }

      const controls = child.element.querySelector("[data-panel-controls]");
      if (!controls) {
        return;
      }

      if (isActiveField && sections && sectionIndex >= sections.length) {
        return;
      }

      ["edit", "replace_section"].forEach(function (mode) {
        if (controls.querySelector('[data-ai-gen-block-action="' + mode + '"]')) {
          return;
        }

        const button = createBlockActionButton(mode);
        button.addEventListener("click", function (event) {
          event.preventDefault();
          event.stopPropagation();
          const currentRootBlock = getBodyRootBlock(fieldName);
          const blockElement = event.currentTarget.closest("[data-streamfield-child]");
          if (!currentRootBlock || !blockElement || !Array.isArray(currentRootBlock.children)) {
            return;
          }
          const blockChild = currentRootBlock.children.find(function (candidate) {
            return candidate.element === blockElement;
          });
          if (!blockChild) {
            return;
          }
          const index = currentRootBlock.children.indexOf(blockChild);
          openAssistantForSection(index, mode, fieldName);
        });
        controls.appendChild(button);
      });
    });
  }

  function enhanceBodyBlocks() {
    const fields = (ctx && ctx.streamFields) || [];
    if (fields.length) {
      fields.forEach(function (field) {
        enhanceBodyBlocksForField(field.name);
      });
      return;
    }
    const name = getActiveStreamFieldName();
    if (name) {
      enhanceBodyBlocksForField(name);
    }
  }

  function startBlockObserver() {
    const rootElement = getBodyRootElement();
    if (!rootElement) {
      return;
    }

    if (blockObserver) {
      blockObserver.disconnect();
    }

    blockObserver = new MutationObserver(function () {
      enhanceBodyBlocks();
    });

    blockObserver.observe(rootElement, {
      childList: true,
      subtree: true,
    });
  }

  function bootBlockActions() {
    if (blockBootTimer) {
      window.clearInterval(blockBootTimer);
    }

    blockBootTimer = window.setInterval(function () {
      const rootElement = getBodyRootElement();
      const rootBlock = getBodyRootBlock();
      const pageId = getPageId();

      if (!rootElement || !rootBlock || !pageId || !ctx) {
        return;
      }

      window.clearInterval(blockBootTimer);
      blockBootTimer = null;
      enhanceBodyBlocks();
      startBlockObserver();
    }, 250);

    window.setTimeout(function () {
      if (blockBootTimer) {
        window.clearInterval(blockBootTimer);
        blockBootTimer = null;
      }
    }, 10000);
  }

  window.wagtailAiGeneration = {
    openForSection: openAssistantForSection,
  };

  mountShell();

  const pageId = getPageId();
  if (pageId) {
    loadContext().then(function () {
      if (ctx && rootEl) {
        rootEl.hidden = false;
        bootBlockActions();
      }
    });
  }
})();