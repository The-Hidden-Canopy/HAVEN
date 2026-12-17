/* HAVEN frontend — plain ES module, no dependencies.
   Flow: GET /api/state → render, then EventSource("/events") for
   `state` (full re-render) and `glow` (glow-only) events. */

const $ = (sel) => document.querySelector(sel);

const els = {
  pill: $('#state-pill'),
  time: $('#local-time'),
  center: $('.center'),
  centerMeta: $('#center-meta'),
  rooms: $('#rooms'),
  roomsCount: $('#rooms-count'),
  roomNav: $('#room-nav'),
  roomDetail: $('#room-detail'),
  roomsAdd: $('#rooms-add'),
  navItems: document.querySelectorAll('.rail-nav li'),
  activityList: $('#activity-list'),
  activityCount: $('#activity-count'),
  themeSegmented: $('#theme-segmented'),
  latchDemoChip: $('#latch-demo-chip'),
  latchBaseUrl: $('#latch-base-url'),
  latchRefresh: $('#latch-refresh'),
  latchHelpToggle: $('#latch-help-toggle'),
  latchHelp: $('#latch-help'),
  latchDisconnected: $('#latch-disconnected'),
  latchDisconnectedText: $('#latch-disconnected-text'),
  latchRetry: $('#latch-retry'),
  latchStaleBanner: $('#latch-stale-banner'),
  latchLoading: $('#latch-loading'),
  latchError: $('#latch-error'),
  latchStatus: $('#latch-status'),
  latchTabs: document.querySelectorAll('[data-latch-tab]'),
  latchLedgerColumns: $('#latch-ledger-columns'),
  latchList: $('#latch-list'),
  latchEmpty: $('#latch-empty'),
  latchDetails: $('#latch-details'),
  memoryList: $('#memory-list'),
  memoryCount: $('#memory-count'),
  peopleList: $('#people-list'),
  peopleCount: $('#people-count'),
  peopleAdd: $('#people-add'),
  contextsList: $('#contexts-list'),
  contextsAdd: $('#contexts-add'),
  automationsList: $('#automations-list'),
  automationsCount: $('#automations-count'),
  automationsAdd: $('#automations-add'),
  resourceAutomationsList: $('#resource-automations-list'),
  resourceAutomationsCount: $('#resource-automations-count'),
  resourceAutomationsAdd: $('#resource-automations-add'),
  resourceAutomationsRefresh: $('#resource-automations-refresh'),
  resourceAutomationsError: $('#resource-automations-error'),
  systemBody: $('#system-body'),
  modelsCount: $('#models-count'),
  modelsList: $('#models-list'),
  pluginsCount: $('#plugins-count'),
  pluginsList: $('#plugins-list'),
  pluginsRefresh: $('#plugins-refresh'),
  pluginsCatalogError: $('#plugins-catalog-error'),
  externalAgentsCount: $('#external-agents-count'),
  externalAgentsList: $('#external-agents-list'),
  externalAgentsRefresh: $('#external-agents-refresh'),
  externalAgentsAdd: $('#external-agents-add'),
  externalAgentsError: $('#external-agents-error'),
  externalAgentsCreate: $('#external-agents-create'),
  externalAgentsCreateForm: $('#external-agents-create-form'),
  externalAgentsCreateCancel: $('#external-agents-create-cancel'),
  externalAgentsProvider: $('#external-agents-provider'),
  externalAgentsDisplayName: $('#external-agents-display-name'),
  externalAgentsCredential: $('#external-agents-credential'),
  externalAgentsAuditRefresh: $('#external-agents-audit-refresh'),
  externalAgentsAuditStatus: $('#external-agents-audit-status'),
  externalAgentsAuditList: $('#external-agents-audit-list'),
  runtimesStrip: $('#runtimes-strip'),
  jobsSection: $('#jobs-section'),
  jobsList: $('#jobs-list'),
  downloadNote: $('#download-note'),
  modelToggles: document.querySelectorAll('[data-model-panel]'),
  panelDownload: $('#panel-download'),
  catalogList: $('#catalog-list'),
  inspectForm: $('#inspect-form'),
  inspectUrl: $('#inspect-url'),
  inspectionBox: $('#inspection-box'),
  inspectInstall: $('#inspect-install'),
  panelErrorDownload: $('#panel-error-download'),
  panelLocal: $('#panel-local'),
  installLocalForm: $('#install-local-form'),
  installFolder: $('#install-folder'),
  rootsList: $('#roots-list'),
  addRootForm: $('#add-root-form'),
  rootPath: $('#root-path'),
  scanRoots: $('#scan-roots'),
  discoveredList: $('#discovered-list'),
  panelErrorLocal: $('#panel-error-local'),
  panelEndpoint: $('#panel-endpoint'),
  endpointForm: $('#endpoint-form'),
  endpointUrl: $('#endpoint-url'),
  panelErrorEndpoint: $('#panel-error-endpoint'),
  placeholderNote: $('#placeholder-note'),
  focusLabel: $('#focus-label'),
  contextList: $('#context-list'),
  conversation: $('#conversation'),
  pendingSlot: $('#pending-slot'),
  searchResultsPanel: $('#search-results-panel'),
  searchResults: $('#search-results'),
  searchClear: $('#search-clear'),
  chatForm: $('#chat-form'),
  chatInput: $('#chat-input'),
  chatSubmit: $('#chat-submit'),
  searchMode: $('#search-mode'),
  composerFeedback: $('#composer-feedback'),
  micWave: $('#mic-wave'),
  voiceWake: $('#voice-wake'),
  voiceForm: $('#voice-form'),
  voiceInput: $('#voice-input'),
  voiceStop: $('#voice-stop'),
  coreName: $('#core-name'),
  statusDevices: $('#status-devices'),
  statusPeople: $('#status-people'),
  statusLine: $('#status-line'),
  devButtons: document.querySelectorAll('[data-preview]'),
  demoReset: $('#demo-reset'),
  demoCamDown: $('#demo-cam-down'),
  demoCamUp: $('#demo-cam-up'),
  demoWake: $('#demo-wake'),
  chainPanel: $('#chain-panel'),
  chainBody: $('#chain-body'),
  chainClose: $('#chain-close'),
  chainScrim: $('#chain-scrim'),
  setupScrim: $('#setup-scrim'),
  setupWizard: $('#setup-wizard'),
  setupSteps: $('#setup-steps'),
  setupStepLabel: $('#setup-step-label'),
  setupStepTitle: $('#setup-step-title'),
  setupError: $('#setup-error'),
  setupWarning: $('#setup-warning'),
  setupBody: $('#setup-body'),
  setupBack: $('#setup-back'),
  setupNext: $('#setup-next'),
  authoringScrim: $('#authoring-scrim'),
  authoringPanel: $('#authoring-panel'),
  authoringTitle: $('#authoring-title'),
  authoringNote: $('#authoring-note'),
  authoringForm: $('#authoring-form'),
  authoringError: $('#authoring-error'),
  authoringClose: $('#authoring-close'),
};

/* Voice states that mean HAVEN is actively capturing audio. */
const VOICE_ACTIVE = new Set(['wake', 'listening', 'interpreting']);

const app = {
  data: null,
  resourceAutomations: null,
  resourceAutomationOptions: null,
  focus: null,      // room id or null
  automationFocus: null, // rule id or null
  selectedRoom: null, // room id selected in the rooms view, or null
  view: 'world',    // center view: world | rooms | activity | memory | people | automations | system | models | external-agents | latch | placeholder
  knowledgeClaims: null, // null until the Memory view loads durable knowledge
  peopleDirectory: null, // declared people from the authoring endpoint
  contextsDirectory: null, // declared contexts from the authoring endpoint
  authoring: null, // {kind, record} while the authoring dialog is open
  searchMode: false,
  glowTarget: null, // authoritative glow target room id from the engine, or null
  preview: null,    // dev-override glow state, null when following server
  completedTimer: null,
};

/* ---------- helpers ---------- */

function activeGlowTarget() {
  const g = document.body.dataset.glow;
  return (g === 'acting' || g === 'completed') ? app.glowTarget : null;
}

function setGlow(glow, target) {
  document.body.dataset.glow = glow;
  app.glowTarget = target || null;
  applyGlowTargets(activeGlowTarget());
}

function scheduleCompletedFade() {
  clearTimeout(app.completedTimer);
  app.completedTimer = setTimeout(() => {
    if (document.body.dataset.glow !== 'completed') return;
    app.preview = null;
    updateDevButtons();
    setGlow('idle');
  }, 2000);
}

function applyGlowTargets(roomId) {
  for (const card of els.rooms.querySelectorAll('.room-card')) {
    if (roomId && card.dataset.roomId === roomId) {
      card.setAttribute('data-glow-target', '');
    } else {
      card.removeAttribute('data-glow-target');
    }
  }
}

async function requestJSON(url, options) {
  try {
    const res = await fetch(url, options || {});
    const body = await res.json().catch(() => ({}));
    const envelope = body && typeof body === 'object' && !Array.isArray(body)
      ? body : {};
    if (envelope.fault && envelope.fault.schema_version === 1) {
      envelope.error = '[' + envelope.fault.code + '] ' + envelope.fault.message;
    }
    return Object.assign({}, envelope, { httpOk: res.ok, status: res.status });
  } catch {
    return {
      httpOk: false,
      status: 0,
      error: '[HAVEN.IPC.UNAVAILABLE] HAVEN could not reach the local service.',
    };
  }
}

async function postJSONDetailed(url, body) {
  return requestJSON(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body == null ? {} : body),
  });
}

async function postJSON(url, body) {
  const response = await postJSONDetailed(url, body);
  // Preserve the original quiet behavior for existing low-risk/demo callers:
  // resource actions opt into postJSONDetailed so their backend error body is
  // visible instead of being collapsed into a silent reset.
  if (!response || response.httpOk !== true) return null;
  const { httpOk: _httpOk, status: _status, ...payload } = response;
  return payload;
}

function showComposerFeedback(text, error = false) {
  if (!els.composerFeedback) return;
  els.composerFeedback.hidden = !text;
  els.composerFeedback.textContent = text || '';
  els.composerFeedback.classList.toggle('error', Boolean(text) && error);
}

async function patchJSONDetailed(url, body) {
  return requestJSON(url, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body == null ? {} : body),
  });
}

async function deleteJSONDetailed(url, body) {
  return requestJSON(url, {
    method: 'DELETE',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body == null ? {} : body),
  });
}

async function refreshLiveState() {
  const response = await requestJSON('/api/state');
  if (response && response.httpOk === true) renderState(response);
  return response;
}

async function refreshAuthoringDirectories() {
  const [people, contexts] = await Promise.all([
    requestJSON('/api/people'),
    requestJSON('/api/contexts'),
  ]);
  if (people && people.httpOk === true && people.ok === true && Array.isArray(people.people)) {
    app.peopleDirectory = people.people;
  }
  if (contexts && contexts.httpOk === true && contexts.ok === true && Array.isArray(contexts.contexts)) {
    app.contextsDirectory = contexts.contexts;
  }
  if (app.data) {
    renderPeople(app.data);
    renderContextsAuthoring();
  }
}

/* ---------- rendering ---------- */

function renderState(payload) {
  app.data = payload;
  app.preview = null; // any server state event clears the dev override
  updateDevButtons();
  renderPill(payload);
  renderVoice(payload);
  renderRooms(payload);
  renderRoomsView(payload);
  renderContexts(payload);
  renderConversation(payload);
  renderPending(payload);
  renderStatus(payload);
  renderActivity(payload);
  renderMemory(payload);
  renderPeople(payload);
  renderAutomations(payload);
  renderResourceAutomations();
  renderSystem(payload);
  renderFocusLabel();
  setGlow(payload.glow || 'idle', payload.glow_target);
  if (payload.glow === 'completed') scheduleCompletedFade();
  // Completed outside the wizard (e.g. another session) — fold it away.
  if (setupState.open && setupState.setup && setupObj().completed === true) {
    setSetupOpen(false);
  }
  maybeNotify(payload);
}

function renderPill(payload) {
  const attention =
    payload.glow === 'permission' ||
    payload.glow === 'critical' ||
    (Array.isArray(payload.pending) && payload.pending.length > 0);
  if (attention) {
    // amber attention outranks all voice chrome
    els.pill.textContent = '◉ ATTENTION';
    els.pill.className = 'pill pill-attention';
    return;
  }
  const voice = (payload.voice && payload.voice.state) || 'dormant';
  if (voice === 'listening') {
    els.pill.textContent = '● LISTENING';
    els.pill.className = 'pill pill-voice';
  } else if (voice === 'interpreting') {
    els.pill.textContent = '◉ INTERPRETING';
    els.pill.className = 'pill pill-voice';
  } else if (voice === 'wake') {
    els.pill.textContent = '● HAVEN';
    els.pill.className = 'pill pill-voice';
  } else {
    els.pill.textContent = '○ DORMANT';
    els.pill.className = 'pill pill-dormant';
  }
}

function renderVoice(payload) {
  const voice = payload.voice || {};
  const state = voice.state || 'dormant';

  // waveform: visible only while the backend says the mic is open
  els.micWave.hidden = !voice.mic;
  els.micWave.classList.toggle('live', state === 'listening');
  els.micWave.classList.toggle('calm', state === 'interpreting');

  // composer: Speak always; STT stand-in + Stop only while active
  els.voiceForm.hidden = !(state === 'listening' || state === 'interpreting');
  els.voiceWake.classList.toggle('active', VOICE_ACTIVE.has(state));
}

function renderRooms(payload) {
  const rooms = payload.rooms || [];
  const deviceCount = rooms.reduce((n, r) => n + ((r.devices && r.devices.length) || 0), 0);
  els.centerMeta.textContent =
    rooms.length + (rooms.length === 1 ? ' room' : ' rooms') + ' · ' +
    deviceCount + (deviceCount === 1 ? ' device' : ' devices') + ' tracked';

  els.rooms.textContent = '';
  for (const room of rooms) {
    const card = document.createElement('button');
    card.type = 'button';
    card.className = 'room-card' + (app.focus === room.id ? ' focused' : '');
    card.dataset.roomId = room.id;

    const name = document.createElement('div');
    name.className = 'room-name';
    name.textContent = room.name;
    card.appendChild(name);

    const sub = document.createElement('div');
    sub.className = 'room-sub';
    const parts = [];
    if (room.people && room.people.length) parts.push(room.people.join(' · '));
    const devs = room.devices || [];
    if (devs.length) {
      const on = devs.filter((d) => d.is_on).length;
      parts.push(devs.length + (devs.length === 1 ? ' device' : ' devices') + (on ? ' · ' + on + ' on' : ''));
    }
    if (!parts.length) parts.push('Empty');
    sub.textContent = parts.join(' — ');
    card.appendChild(sub);

    if (room.camera) {
      const cam = room.camera;
      const online = cam.online !== false; // missing key = online
      const tile = document.createElement('div');
      tile.className = 'camera-tile' + (online ? '' : ' offline');
      const head = document.createElement('div');
      head.className = 'camera-head';
      const label = document.createElement('span');
      label.textContent = 'camera · ' + (cam.label || cam.id);
      head.appendChild(label);
      if (!online) {
        const badge = document.createElement('span');
        badge.className = 'camera-badge';
        badge.textContent = 'OFFLINE';
        head.appendChild(badge);
      }
      const motion = document.createElement('span');
      if (online) {
        motion.className = 'camera-motion' + (cam.motion ? '' : ' quiet');
        motion.textContent = cam.motion ? 'Motion' : 'No motion';
      } else {
        motion.className = 'camera-motion offline';
        motion.textContent = 'Offline';
      }
      tile.appendChild(head);
      tile.appendChild(motion);
      card.appendChild(tile);
    }

    card.addEventListener('click', () => {
      // World cards and the rooms view share one selection/focus model.
      app.focus = app.focus === room.id ? null : room.id;
      app.selectedRoom = app.focus;
      renderRooms(app.data);
      renderRoomsView(app.data);
      renderFocusLabel();
    });

    els.rooms.appendChild(card);
  }
  applyGlowTargets(activeGlowTarget());
}

function renderFocusLabel() {
  const automations = (app.data && app.data.automations) || [];
  const automation = automations.find((rule) => rule.rule_id === app.automationFocus);
  if (automation) {
    els.focusLabel.textContent = 'Focused: ' + (automation.summary || 'automation');
    return;
  }
  const rooms = (app.data && app.data.rooms) || [];
  const room = rooms.find((r) => r.id === app.focus);
  els.focusLabel.textContent = 'Focused: ' + (room ? room.name : 'none');
}

/* ---------- rooms view: navigator chips + room detail ---------- */

function selectRoom(roomId) {
  app.automationFocus = null;
  if (app.selectedRoom === roomId) {
    app.selectedRoom = null;
    app.focus = null;
  } else {
    app.selectedRoom = roomId;
    app.focus = roomId;
  }
  renderFocusLabel();
  if (app.data) {
    renderRooms(app.data);
    renderRoomsView(app.data);
  }
}

function renderRoomsView(payload) {
  const rooms = Array.isArray(payload.rooms) ? payload.rooms : [];
  const occupied = rooms.filter((r) => Array.isArray(r.people) && r.people.length).length;
  els.roomsCount.textContent = occupied + ' / ' + rooms.length + ' occupied';

  els.roomNav.textContent = '';
  for (const room of rooms) {
    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = 'room-chip' + (app.selectedRoom === room.id ? ' selected' : '');
    chip.dataset.roomId = room.id;

    const dot = document.createElement('span');
    dot.className = 'room-chip-dot' +
      (Array.isArray(room.people) && room.people.length ? ' occupied' : '');
    chip.appendChild(dot);

    const name = document.createElement('span');
    name.textContent = room.name;
    chip.appendChild(name);

    chip.addEventListener('click', () => selectRoom(room.id));
    els.roomNav.appendChild(chip);
  }

  els.roomDetail.textContent = '';
  const room = rooms.find((r) => r.id === app.selectedRoom) || null;
  if (!room) {
    app.selectedRoom = null;
    const empty = document.createElement('p');
    empty.className = 'room-detail-empty muted';
    empty.textContent = rooms.length ? 'Select a room.' : 'No rooms.';
    els.roomDetail.appendChild(empty);
    return;
  }
  els.roomDetail.appendChild(makeRoomDetail(room));
}

function makeRoomDetail(room) {
  const pane = document.createElement('div');
  pane.className = 'room-pane';

  const head = document.createElement('div');
  head.className = 'room-pane-head';
  const title = document.createElement('h2');
  title.className = 'room-pane-name';
  title.textContent = room.name;
  head.appendChild(title);
  const who = document.createElement('span');
  who.className = 'muted';
  who.textContent = (Array.isArray(room.people) && room.people.length)
    ? room.people.join(' · ')
    : 'Empty';
  head.appendChild(who);
  const actions = document.createElement('span');
  actions.className = 'authoring-actions';
  actions.appendChild(authoringButton('Edit', () => openAuthoringDialog('room', room)));
  actions.appendChild(authoringButton('Delete', async () => {
    if (!window.confirm('Remove the ' + room.name + ' room declaration?')) return;
    await submitAuthoring('/api/rooms/' + encodeURIComponent(room.id), {}, 'DELETE');
  }));
  head.appendChild(actions);
  pane.appendChild(head);

  if (room.camera) {
    const cam = room.camera;
    const online = cam.online !== false; // missing key = online
    const line = document.createElement('p');
    line.className = 'room-pane-camera muted';
    const parts = ['camera · ' + (cam.label || cam.id)];
    if (online) parts.push(cam.motion ? 'motion' : 'no motion');
    else parts.push('offline');
    line.textContent = parts.join(' — ');
    pane.appendChild(line);
  }

  const devs = Array.isArray(room.devices) ? room.devices : [];
  const list = document.createElement('div');
  list.className = 'device-list';
  if (!devs.length) {
    const none = document.createElement('p');
    none.className = 'sys-unavailable muted';
    none.textContent = 'No devices in this room.';
    list.appendChild(none);
  }
  for (const dev of devs) list.appendChild(makeDeviceRow(dev));
  pane.appendChild(list);
  return pane;
}

/* State line per role. `is_on` proxies the cover position; devices without
   an on/off concept render "—". New provenance fields are optional — the
   backend may not emit them yet. */
function deviceStateLine(dev) {
  const role = String(dev.role || '').toLowerCase();
  if (role === 'cover') {
    // cover_state carries the real opening/closing transition; is_on stays
    // the fallback for a backend that only ever reports open/closed.
    if (dev.cover_state === 'opening') return 'Opening…';
    if (dev.cover_state === 'closing') return 'Closing…';
    if (dev.cover_state === 'open') return 'Open';
    if (dev.cover_state === 'closed') return 'Closed';
    return dev.is_on ? 'Open' : 'Closed';
  }
  if (role === 'lock') {
    if (dev.lock_state === 'locked') return 'Locked';
    if (dev.lock_state === 'unlocked') return 'Unlocked';
    return '—';
  }
  if (role === 'thermostat') {
    if (dev.current_temperature === null || dev.current_temperature === undefined) {
      return dev.climate_mode || '—';
    }
    let line = dev.current_temperature + '°';
    if (dev.target_temperature !== null && dev.target_temperature !== undefined) {
      line += ' → ' + dev.target_temperature + '°';
    }
    return dev.climate_mode ? line + ' · ' + dev.climate_mode : line;
  }
  if (role === 'camera') {
    if (dev.camera_available === false) return 'Unavailable';
    if (dev.motion_detected === true) return 'Motion';
    if (dev.camera_available === true) return 'Idle';
    return '—';
  }
  if (role === 'light') {
    if (!dev.is_on) return 'Off';
    return dev.brightness_pct !== null && dev.brightness_pct !== undefined
      ? 'On · ' + dev.brightness_pct + '%'
      : 'On';
  }
  if (dev.is_on === true) return 'On';
  if (dev.is_on === false) return 'Off';
  return '—';
}

function deviceProvenanceText(dev) {
  const parts = [];
  if (dev.observed_at) {
    const ago = fmtAgo(dev.observed_at, Date.now());
    parts.push(ago ? 'observed ' + ago : 'observed ' + fmtDateTime(dev.observed_at));
  }
  if (dev.status) parts.push(String(dev.status));
  if (dev.changed_by) parts.push('by ' + String(dev.changed_by));
  if (dev.confidence !== null && dev.confidence !== undefined) {
    parts.push('confidence ' + dev.confidence);
  }
  if (dev.source) parts.push(String(dev.source));
  return parts.join(' · ');
}

function makeDeviceCommandButton(deviceId, label, body) {
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'btn';
  btn.textContent = label;
  btn.addEventListener('click', () => sendDeviceCommand(deviceId, body));
  return btn;
}

async function sendDeviceCommand(deviceId, body) {
  const resp = await postJSON(
    '/api/devices/' + encodeURIComponent(deviceId) + '/command', body);
  if (resp && resp.ok && resp.state) {
    renderState(resp.state);
  } else if (resp && resp.ok === false) {
    console.warn('device command failed', resp.error);
  }
  // null (404 / network) — quiet no-op, per postJSON
}

function makeDeviceRow(dev) {
  const row = document.createElement('div');
  row.className = 'device-row';

  const head = document.createElement('div');
  head.className = 'device-row-head';
  head.appendChild(makeCtxRow(
    (dev.role || 'device') + (dev.id ? ' · ' + dev.id : ''),
    deviceStateLine(dev)
  ));
  row.appendChild(head);

  const role = String(dev.role || '').toLowerCase();
  if (role === 'light') {
    const controls = document.createElement('div');
    controls.className = 'device-controls';
    if (dev.is_on) {
      controls.appendChild(makeDeviceCommandButton(
        dev.id, 'Turn off', { service: 'light.turn_off' }));
    }
    if (dev.brightness_pct !== null && dev.brightness_pct !== undefined) {
      const input = document.createElement('input');
      input.type = 'number';
      input.min = '0';
      input.max = '100';
      input.value = String(dev.brightness_pct);
      input.className = 'device-brightness';
      input.setAttribute('aria-label', 'Brightness percent');
      controls.appendChild(input);
      const set = document.createElement('button');
      set.type = 'button';
      set.className = 'btn';
      set.textContent = 'Set';
      set.addEventListener('click', () => {
        const pct = Math.max(0, Math.min(100, Math.round(Number(input.value) || 0)));
        sendDeviceCommand(dev.id, { service: 'light.set_brightness', brightness_pct: pct });
      });
      controls.appendChild(set);
    }
    row.appendChild(controls);
  } else if (role === 'cover') {
    const controls = document.createElement('div');
    controls.className = 'device-controls';
    controls.appendChild(makeDeviceCommandButton(
      dev.id, 'Open', { service: 'cover.open' }));
    controls.appendChild(makeDeviceCommandButton(
      dev.id, 'Close', { service: 'cover.close' }));
    row.appendChild(controls);
  }

  const prov = deviceProvenanceText(dev);
  if (prov) {
    const line = document.createElement('p');
    line.className = 'device-prov';
    line.textContent = prov;
    row.appendChild(line);
  }
  return row;
}


function makeCtxRow(label, value) {
  const row = document.createElement('div');
  row.className = 'ctx-row';
  const l = document.createElement('span');
  l.className = 'ctx-label';
  l.textContent = label;
  const dots = document.createElement('span');
  dots.className = 'ctx-dots';
  const v = document.createElement('span');
  v.className = 'ctx-value';
  v.textContent = value;
  row.appendChild(l);
  row.appendChild(dots);
  row.appendChild(v);
  return row;
}

function renderContexts(payload) {
  els.contextList.textContent = '';
  const people = payload.people || [];
  if (people.length) {
    els.contextList.appendChild(makeCtxRow(
      'Someone home',
      people.map((p) => p.name + (p.room ? ' · ' + p.room : '')).join(', ')
    ));
  } else {
    els.contextList.appendChild(makeCtxRow('Someone home', 'No one'));
  }
  for (const ctx of payload.contexts || []) {
    els.contextList.appendChild(makeCtxRow(ctx.label, ctx.active ? 'Active' : 'Inactive'));
  }
}

function renderConversation(payload) {
  els.conversation.textContent = '';
  for (const entry of payload.conversation || []) {
    const wrap = document.createElement('div');
    wrap.className = 'convo-entry ' + (entry.from === 'user' ? 'user' : 'haven');
    const who = document.createElement('span');
    who.className = 'convo-who';
    who.textContent = entry.from === 'user' ? 'YOU' : 'HAVEN';
    const text = document.createElement('span');
    text.className = 'convo-text';
    text.textContent = entry.text;
    wrap.appendChild(who);
    wrap.appendChild(text);
    els.conversation.appendChild(wrap);
  }
  els.conversation.scrollTop = els.conversation.scrollHeight;
}

function clearSearchResults() {
  els.searchResults.textContent = '';
  els.searchResultsPanel.hidden = true;
  els.searchResultsPanel.removeAttribute('aria-busy');
}

function showResourceActionNote(container, text, tone) {
  let note = container.querySelector('.search-result-action-note');
  if (!note) {
    note = document.createElement('div');
    note.className = 'search-result-action-note';
    container.appendChild(note);
  }
  note.className = 'search-result-action-note ' + (tone || '');
  note.textContent = text;
}

async function runResourceAction(button, { action, resourceId, idleLabel, feedback }) {
  button.disabled = true;
  button.textContent = idleLabel + '…';
  showResourceActionNote(feedback, '', '');

  const response = await postJSONDetailed('/api/computer/actions', {
    action,
    resource_id: resourceId,
    justification: 'user selected this resource from HAVEN search',
  });
  const succeeded = response && response.httpOk === true
    && response.ok === true && response.success === true;
  if (succeeded) {
    button.textContent = idleLabel + 'ed ✓';
    showResourceActionNote(feedback, idleLabel + 'ed.', 'success');
    setTimeout(() => {
      if (!button.isConnected) return;
      button.disabled = false;
      button.textContent = idleLabel;
    }, 900);
    return;
  }

  const detail = response && (response.error || response.detail);
  const message = typeof detail === 'string' && detail.trim()
    ? detail.trim()
    : 'Action failed.';
  showResourceActionNote(
    feedback,
    'Could not ' + idleLabel.toLowerCase() + ': ' + message,
    'error'
  );
  button.disabled = false;
  button.textContent = idleLabel;
}

function renderSearchResults(payload) {
  els.searchResults.textContent = '';
  els.searchResultsPanel.hidden = false;
  els.searchResultsPanel.removeAttribute('aria-busy');
  const hits = Array.isArray(payload && payload.hits) ? payload.hits : [];
  if (!hits.length) {
    const empty = document.createElement('p');
    empty.className = 'search-empty muted';
    empty.textContent = 'HAVEN found no current resources for that search.';
    els.searchResults.appendChild(empty);
    return;
  }

  for (const hit of hits) {
    const resource = hit && hit.resource && typeof hit.resource === 'object'
      ? hit.resource : {};
    const card = document.createElement('article');
    card.className = 'search-result';

    const title = document.createElement('div');
    title.className = 'search-result-title';
    title.textContent = resource.title || hit.resource_id || 'Unknown resource';
    card.appendChild(title);

    const kind = document.createElement('div');
    kind.className = 'search-result-kind micro';
    kind.textContent = resource.resource_type || 'resource';
    card.appendChild(kind);

    const reason = document.createElement('div');
    reason.className = 'search-result-reason';
    reason.textContent = hit.reason || 'matched';
    card.appendChild(reason);

    const claims = Array.isArray(hit.matched_claims) ? hit.matched_claims : [];
    for (const claim of claims) {
      const proposition = document.createElement('div');
      proposition.className = 'search-result-claim';
      proposition.textContent = '“' + (claim.proposition || 'Knowledge claim') + '”';
      card.appendChild(proposition);
    }

    const locator = document.createElement('div');
    locator.className = 'search-result-locator muted';
    locator.textContent = resource.locator || hit.resource_id || 'unavailable';
    card.appendChild(locator);

    const capabilities = new Set(Array.isArray(resource.capabilities) ? resource.capabilities : []);
    const availableActions = [
      ['filesystem.open', 'Open'],
      ['filesystem.reveal', 'Reveal'],
    ].filter(([action]) => capabilities.has(action));
    if (availableActions.length) {
      const actions = document.createElement('div');
      actions.className = 'search-result-actions';
      const feedback = document.createElement('div');
      feedback.className = 'search-result-action-feedback';
      for (const [action, label] of availableActions) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'btn btn-small';
        button.textContent = label;
        button.addEventListener('click', () => runResourceAction(button, {
          action,
          resourceId: hit.resource_id,
          idleLabel: label,
          feedback,
        }));
        actions.appendChild(button);
      }
      card.appendChild(actions);
      card.appendChild(feedback);
    }
    els.searchResults.appendChild(card);
  }
}

async function runSearch(text) {
  els.searchResultsPanel.hidden = false;
  els.searchResultsPanel.setAttribute('aria-busy', 'true');
  els.searchResults.textContent = '';
  const pending = document.createElement('p');
  pending.className = 'search-empty muted';
  pending.textContent = 'Searching your HAVEN…';
  els.searchResults.appendChild(pending);
  try {
    const res = await fetch('/api/search?q=' + encodeURIComponent(text));
    if (!res.ok) throw new Error('search unavailable');
    const payload = await res.json();
    if (!payload || payload.ok !== true) throw new Error('search unavailable');
    renderSearchResults(payload);
  } catch {
    els.searchResultsPanel.removeAttribute('aria-busy');
    els.searchResults.textContent = '';
    const error = document.createElement('p');
    error.className = 'search-empty muted';
    error.textContent = 'Search is unavailable right now.';
    els.searchResults.appendChild(error);
  }
}

function setComposerMode(search) {
  app.searchMode = search === true;
  els.chatForm.classList.toggle('search-mode', app.searchMode);
  els.chatInput.placeholder = app.searchMode
    ? 'Find anything in your HAVEN…'
    : 'Ask HAVEN or find anything…';
  els.chatSubmit.textContent = app.searchMode ? 'Search' : 'Ask';
  els.chatSubmit.setAttribute('aria-label', app.searchMode ? 'Search HAVEN' : 'Ask HAVEN');
  els.searchMode.textContent = app.searchMode ? 'Ask' : 'Find';
  els.searchMode.setAttribute('aria-pressed', app.searchMode ? 'true' : 'false');
  if (!app.searchMode) clearSearchResults();
}

function renderPending(payload) {
  els.pendingSlot.textContent = '';
  const req = (payload.pending && payload.pending[0]) || null;
  if (!req) return;

  const card = document.createElement('div');
  card.className = 'pending-card';

  const title = document.createElement('h4');
  title.className = 'pending-title';
  title.textContent = req.title || 'Permission requested';
  card.appendChild(title);

  if (req.detail) {
    const detail = document.createElement('p');
    detail.className = 'pending-detail';
    detail.textContent = req.detail;
    card.appendChild(detail);
  }

  const actions = document.createElement('div');
  actions.className = 'pending-actions';

  const approve = document.createElement('button');
  approve.type = 'button';
  approve.className = 'btn btn-approve';
  approve.textContent = 'APPROVE';

  const deny = document.createElement('button');
  deny.type = 'button';
  deny.className = 'btn btn-deny';
  deny.textContent = 'DENY';

  const auto = document.createElement('label');
  auto.className = 'pending-auto';
  const checkbox = document.createElement('input');
  checkbox.type = 'checkbox';
  auto.appendChild(checkbox);
  auto.appendChild(document.createTextNode('Allow this automatically'));

  approve.addEventListener('click', async () => {
    const resp = await postJSON('/api/requests/' + encodeURIComponent(req.request_id) + '/approve', {
      auto: checkbox.checked,
    });
    if (resp && resp.ok && resp.state) renderState(resp.state);
  });

  deny.addEventListener('click', async () => {
    const resp = await postJSON('/api/requests/' + encodeURIComponent(req.request_id) + '/deny', {});
    if (resp && resp.ok && resp.state) renderState(resp.state);
  });

  actions.appendChild(approve);
  actions.appendChild(deny);
  card.appendChild(actions);
  card.appendChild(auto);
  els.pendingSlot.appendChild(card);
}

function renderStatus(payload) {
  const status = payload.status || {};
  els.coreName.textContent = status.core || 'Local Core';
  const devices = status.devices != null ? status.devices : 0;
  const people = status.people != null ? status.people : 0;
  els.statusDevices.textContent = devices + (devices === 1 ? ' device' : ' devices');
  els.statusPeople.textContent = people + (people === 1 ? ' person' : ' people');
  const line = status.line || 'Everything nominal';
  els.statusLine.textContent = line;
  const attention =
    payload.glow === 'permission' ||
    payload.glow === 'critical' ||
    line !== 'Everything nominal';
  els.statusLine.className = 'status-right ' + (attention ? 'attention' : 'nominal');
}

/* ---------- activity & memory feeds ---------- */

function fmtClock(iso) {
  const d = new Date(iso);
  if (isNaN(d)) return '—';
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function fmtDateTime(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (isNaN(d)) return '—';
  return d.toLocaleString([], {
    month: 'short', day: 'numeric',
    hour: '2-digit', minute: '2-digit',
  });
}

function makeFeedRow(label, text, stamp, actor) {
  const row = document.createElement('div');
  row.className = 'feed-row';
  const time = document.createElement('span');
  time.className = 'feed-time';
  time.textContent = stamp;
  const type = document.createElement('span');
  type.className = 'feed-type micro';
  type.textContent = label;
  const body = document.createElement('span');
  body.className = 'feed-text';
  body.textContent = text;
  row.appendChild(time);
  row.appendChild(type);
  row.appendChild(body);
  if (actor) {
    const dots = document.createElement('span');
    dots.className = 'ctx-dots';
    const who = document.createElement('span');
    who.className = 'feed-actor muted';
    who.textContent = actor;
    row.appendChild(dots);
    row.appendChild(who);
  }
  return row;
}

function renderActivity(payload) {
  const events = Array.isArray(payload.activity) ? payload.activity : [];
  els.activityCount.textContent =
    events.length + (events.length === 1 ? ' event' : ' events');
  els.activityList.textContent = '';
  if (!events.length) {
    const empty = document.createElement('div');
    empty.className = 'feed-empty muted';
    empty.textContent = 'No events yet.';
    els.activityList.appendChild(empty);
    return;
  }
  for (const ev of events) {
    const row = makeFeedRow(
      ev.event_type || '',
      ev.summary || '',
      fmtClock(ev.occurred_at),
      ev.actor_id || ''
    );
    if (ACTION_EVENT_TYPES.has(ev.event_type) && ev.event_id) {
      row.classList.add('feed-row-link');
      row.setAttribute('role', 'button');
      row.setAttribute('tabindex', '0');
      row.setAttribute('aria-label', 'Show trust chain: ' + (ev.summary || ev.event_type));
      row.addEventListener('click', () => openChainPanel(ev.event_id));
      row.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          openChainPanel(ev.event_id);
        }
      });
    }
    els.activityList.appendChild(row);
  }
}

function renderMemory(payload) {
  if (app.knowledgeClaims !== null) {
    renderKnowledgeClaims();
    return;
  }
  const entries = Array.isArray(payload.memory) ? payload.memory : [];
  els.memoryCount.textContent =
    entries.length + (entries.length === 1 ? ' entry' : ' entries');
  els.memoryList.textContent = '';
  if (!entries.length) {
    const empty = document.createElement('div');
    empty.className = 'feed-empty muted';
    empty.textContent = 'Nothing remembered yet.';
    els.memoryList.appendChild(empty);
    return;
  }
  for (const entry of entries) {
    els.memoryList.appendChild(makeFeedRow(
      entry.kind || '',
      entry.content || '',
      fmtClock(entry.recorded_at),
      ''
    ));
  }
}

function renderKnowledgeClaims() {
  const claims = Array.isArray(app.knowledgeClaims) ? app.knowledgeClaims : [];
  els.memoryCount.textContent = claims.length + (claims.length === 1 ? ' claim' : ' claims');
  els.memoryList.textContent = '';
  if (!claims.length) {
    const empty = document.createElement('div');
    empty.className = 'feed-empty muted';
    empty.textContent = 'HAVEN has not admitted any durable knowledge yet.';
    els.memoryList.appendChild(empty);
    return;
  }
  for (const claim of claims) {
    const card = document.createElement('article');
    card.className = 'knowledge-card';
    const proposition = document.createElement('div');
    proposition.className = 'knowledge-proposition';
    proposition.textContent = claim.proposition || '—';
    const meta = document.createElement('div');
    meta.className = 'knowledge-meta micro';
    meta.textContent = (claim.state || 'unavailable').toUpperCase() +
      ' · ' + Math.round(Number(claim.confidence || 0) * 100) + '%' +
      ' · ' + (claim.provenance || 'unknown');
    const source = document.createElement('div');
    source.className = 'knowledge-source muted';
    source.textContent = 'Source: ' + (Array.isArray(claim.source_refs) && claim.source_refs.length
      ? claim.source_refs.join(', ') : 'unavailable');
    const actions = document.createElement('div');
    actions.className = 'knowledge-actions';
    const correct = document.createElement('button');
    correct.type = 'button';
    correct.className = 'btn';
    correct.textContent = 'Correct';
    correct.addEventListener('click', async () => {
      const proposition = window.prompt('What should HAVEN remember instead?', claim.proposition || '');
      if (!proposition || !proposition.trim()) return;
      const result = await postJSON('/api/knowledge/claims/' + encodeURIComponent(claim.claim_id) + '/correct', {
        proposition: proposition.trim(),
      });
      if (result && result.ok) refreshKnowledge();
    });
    const forget = document.createElement('button');
    forget.type = 'button';
    forget.className = 'btn';
    forget.textContent = 'Forget';
    forget.addEventListener('click', async () => {
      if (!window.confirm('Forget this claim and suppress it if the source is scanned again?')) return;
      const result = await postJSON('/api/knowledge/claims/' + encodeURIComponent(claim.claim_id) + '/forget', {});
      if (result && result.ok) refreshKnowledge();
    });
    actions.appendChild(correct);
    actions.appendChild(forget);
    card.appendChild(proposition);
    card.appendChild(meta);
    card.appendChild(source);
    card.appendChild(actions);
    els.memoryList.appendChild(card);
  }
}

async function refreshKnowledge() {
  try {
    const res = await fetch('/api/knowledge/claims');
    if (!res.ok) return;
    const payload = await res.json();
    if (!payload || payload.ok !== true) return;
    app.knowledgeClaims = Array.isArray(payload.claims) ? payload.claims : [];
    renderKnowledgeClaims();
  } catch {
    // The ordinary activity/memory feed remains the honest fallback when the
    // optional knowledge surface is unavailable.
  }
}

/* ---------- trust chain drill-down ---------- */

/* Activity rows expose event ids (not action ids), so the drill-down resolves
   the row's event server-side; rows without action correlation never get the
   click affordance. */
const ACTION_EVENT_TYPES = new Set(['action_authorized', 'action_executed', 'action_blocked']);
let chainSeq = 0;

function fmtAgo(iso, fromMs) {
  const then = Date.parse(iso);
  if (isNaN(then)) return '';
  const seconds = Math.max(0, (fromMs - then) / 1000);
  if (seconds < 1.5) return 'just now';
  if (seconds < 60) return Math.round(seconds) + 's ago';
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return minutes + 'm ago';
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return hours + 'h ago';
  return Math.floor(hours / 24) + 'd ago';
}

async function fetchChain(eventId) {
  try {
    const res = await fetch('/api/actions/chain?event_id=' + encodeURIComponent(eventId));
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

function chainNote(text) {
  const p = document.createElement('p');
  p.className = 'chain-note muted';
  p.textContent = text;
  return p;
}

function chainText(text) {
  const p = document.createElement('p');
  p.className = 'chain-text';
  p.textContent = text;
  return p;
}

function chainSection(title) {
  const section = document.createElement('section');
  section.className = 'chain-section';
  const heading = document.createElement('h3');
  heading.className = 'micro';
  heading.textContent = title;
  const body = document.createElement('div');
  body.className = 'chain-section-body';
  section.appendChild(heading);
  section.appendChild(body);
  return { section, body };
}

/* One dotted-leader row; a missing value renders as a muted "unavailable". */
function chainRow(label, value) {
  const missing = value === null || value === undefined || value === '';
  const row = makeCtxRow(label, missing ? 'unavailable' : String(value));
  if (missing) row.querySelector('.ctx-value').classList.add('muted');
  return row;
}

function renderChain(chain) {
  const nowMs = Date.now();
  els.chainBody.textContent = '';

  const request = (chain && typeof chain.request === 'object' && chain.request) || null;
  const reqSection = chainSection('REQUEST');
  if (!request) {
    reqSection.body.appendChild(chainNote('unavailable'));
  } else {
    const requested = request.requested_at
      ? fmtDateTime(request.requested_at) + (fmtAgo(request.requested_at, nowMs) ? ' · ' + fmtAgo(request.requested_at, nowMs) : '')
      : null;
    const parameterKeys = request.parameters && typeof request.parameters === 'object'
      ? Object.keys(request.parameters) : [];
    reqSection.body.appendChild(chainRow(
      'Action',
      request.capability ? request.capability + ' (' + request.action_kind + ')' : request.action_kind
    ));
    reqSection.body.appendChild(chainRow('Target', request.target_device_id));
    reqSection.body.appendChild(chainRow(
      'Origin',
      request.origin === 'rule' ? 'rule · ' + (request.rule_id || '') : 'direct command'
    ));
    reqSection.body.appendChild(chainRow('Actor', request.actor));
    reqSection.body.appendChild(chainRow(
      'Parameters', parameterKeys.length ? JSON.stringify(request.parameters) : 'none'
    ));
    reqSection.body.appendChild(chainRow('Requested', requested));
  }
  els.chainBody.appendChild(reqSection.section);

  const interpretation = (chain && typeof chain.interpretation === 'object' && chain.interpretation) || null;
  const interpSection = chainSection('INTERPRETATION');
  if (!interpretation || (!interpretation.text && !interpretation.source_text)) {
    interpSection.body.appendChild(chainNote('unavailable'));
  } else {
    if (interpretation.text) interpSection.body.appendChild(chainText(interpretation.text));
    if (interpretation.source_text && interpretation.source_text !== interpretation.text) {
      interpSection.body.appendChild(chainNote('rule source: "' + interpretation.source_text + '"'));
    }
    const basisLabels = {
      rule_interpretation: 'the approved rule interpretation',
      rule_source: 'the rule source text',
      direct_justification: "the human's stated justification",
    };
    if (basisLabels[interpretation.basis]) {
      interpSection.body.appendChild(chainNote('Basis: ' + basisLabels[interpretation.basis]));
    }
  }
  els.chainBody.appendChild(interpSection.section);

  const evidence = Array.isArray(chain && chain.evidence) ? chain.evidence : [];
  const evSection = chainSection('EVIDENCE');
  if (!evidence.length) {
    evSection.body.appendChild(chainNote('unavailable'));
  }
  for (const item of evidence) {
    if (!item || typeof item !== 'object') continue;
    evSection.body.appendChild(chainRow(
      item.kind ? String(item.kind) : 'evidence',
      (item.subject ? String(item.subject) : '') + (item.status ? ' · ' + item.status : '')
    ));
    const parts = [];
    if (item.observed_at) {
      const ago = fmtAgo(item.observed_at, nowMs);
      parts.push(ago ? 'observed ' + ago : 'observed ' + fmtDateTime(item.observed_at));
    }
    if (item.fresh === true) parts.push('fresh');
    if (item.fresh === false) parts.push('stale');
    if (item.confidence !== null && item.confidence !== undefined) parts.push('confidence ' + item.confidence);
    if (item.note) parts.push(String(item.note));
    if (parts.length) evSection.body.appendChild(chainNote(parts.join(' · ')));
  }
  els.chainBody.appendChild(evSection.section);

  const authority = (chain && typeof chain.authority === 'object' && chain.authority) || null;
  const authSection = chainSection('AUTHORITY');
  if (!authority) {
    authSection.body.appendChild(chainNote('unavailable'));
  } else {
    authSection.body.appendChild(chainRow(
      'Decision',
      (authority.status || '') + (authority.code ? ' · ' + authority.code : '')
    ));
    authSection.body.appendChild(chainRow('Risk tier', authority.risk_tier));
    if (authority.required_role) authSection.body.appendChild(chainRow('Required role', authority.required_role));
    if (authority.risk_note) authSection.body.appendChild(chainNote(String(authority.risk_note)));
    if (authority.explanation) authSection.body.appendChild(chainText(authority.explanation));
  }
  els.chainBody.appendChild(authSection.section);

  const execution = (chain && typeof chain.execution === 'object' && chain.execution) || null;
  const execSection = chainSection('EXECUTION');
  if (!execution || !execution.attempted) {
    execSection.body.appendChild(chainNote('not executed'));
  } else {
    execSection.body.appendChild(chainRow('Service', execution.service));
    execSection.body.appendChild(chainRow('Provider', execution.provider_id));
    execSection.body.appendChild(chainRow(
      'Result',
      execution.success === true ? 'success' : execution.success === false ? 'failed' : null
    ));
    if (execution.detail) execSection.body.appendChild(chainText(String(execution.detail)));
    if (execution.executed_at) {
      const ago = fmtAgo(execution.executed_at, nowMs);
      execSection.body.appendChild(chainRow(
        'Executed',
        fmtDateTime(execution.executed_at) + (ago ? ' · ' + ago : '')
      ));
    }
  }
  els.chainBody.appendChild(execSection.section);

  const consequence = (chain && typeof chain.consequence === 'object' && chain.consequence) || null;
  const consSection = chainSection('CONSEQUENCE');
  if (!consequence || !consequence.observed) {
    consSection.body.appendChild(chainNote(
      consequence && consequence.note ? String(consequence.note) : 'not yet observed'
    ));
  } else {
    if (consequence.summary) consSection.body.appendChild(chainText(String(consequence.summary)));
    const parts = [];
    if (consequence.observed_at) {
      const ago = fmtAgo(consequence.observed_at, nowMs);
      if (ago) parts.push('observed ' + ago);
    }
    if (consequence.delay_ms !== null && consequence.delay_ms !== undefined) {
      parts.push(consequence.delay_ms + ' ms after execution');
    }
    if (parts.length) consSection.body.appendChild(chainNote(parts.join(' · ')));
  }
  els.chainBody.appendChild(consSection.section);

  const timeline = Array.isArray(chain && chain.timeline) ? chain.timeline : [];
  const tlSection = chainSection('TIMELINE');
  if (!timeline.length) {
    tlSection.body.appendChild(chainNote('unavailable'));
  }
  for (const entry of timeline) {
    if (!entry || typeof entry !== 'object') continue;
    const row = document.createElement('div');
    row.className = 'chain-event';
    const time = document.createElement('span');
    time.className = 'chain-event-time';
    time.textContent = fmtClock(entry.at);
    const type = document.createElement('span');
    type.className = 'chain-event-type micro';
    type.textContent = entry.event_type || '';
    const summary = document.createElement('span');
    summary.className = 'chain-event-summary';
    summary.textContent = entry.summary || '';
    row.appendChild(time);
    row.appendChild(type);
    row.appendChild(summary);
    tlSection.body.appendChild(row);
  }
  els.chainBody.appendChild(tlSection.section);
}

function setChainOpen(open) {
  els.chainPanel.hidden = !open;
  els.chainScrim.hidden = !open;
}

async function openChainPanel(eventId) {
  if (!eventId) return;
  const seq = ++chainSeq;
  setChainOpen(true);
  els.chainBody.textContent = '';
  els.chainBody.appendChild(chainNote('Loading trust chain…'));
  const resp = await fetchChain(eventId);
  if (seq !== chainSeq) return; // superseded by a newer open or a close
  if (!resp || resp.ok !== true || !resp.chain) {
    els.chainBody.textContent = '';
    els.chainBody.appendChild(chainNote('Trust chain unavailable for this event.'));
    return;
  }
  renderChain(resp.chain);
}

function closeChainPanel() {
  chainSeq += 1; // invalidate any in-flight fetch
  setChainOpen(false);
}


/* ---------- first-run setup wizard ---------- */
/* Owns the screen until setup.completed is true. GET /api/setup after the
   initial state fetch; every POST returns the GET-style envelope, which
   refreshes setupState. The wizard tolerates a missing backend: failed
   requests land on the error line, never an uncaught throw. No close
   affordance — onboarding finishes or the page closes. */

const SETUP_STEP_COUNT = 7;

/* Each step's display name and whether it's skippable (shown as an
   OPTIONAL badge) -- the numbers on the dots don't say why a step exists,
   this does. Step 1 (welcome) and step 7 (ready) are structural, not
   optional or required in the same sense as the others. */
const SETUP_STEP_NAMES = {
  1: { title: 'Welcome', optional: false },
  2: { title: 'Storage', optional: false },
  3: { title: 'You', optional: false },
  4: { title: 'This computer', optional: true },
  5: { title: 'Connections', optional: true },
  6: { title: 'Intelligence & voice', optional: true },
  7: { title: 'Ready', optional: false },
};

const setupState = {
  setup: null,       // last `setup` object from the backend, or null
  configError: null, // optional quiet config-file warning
  step: 1,
  furthest: 1,       // furthest step reached; indicator clicks beyond are locked
  open: false,
};

const hostState = {
  host: 'browser',
  capabilities: [],
};

function hostSupports(capability) {
  return hostState.capabilities.includes(capability);
}

async function refreshHostCapabilities() {
  try {
    const res = await fetch('/api/host/capabilities');
    if (!res.ok) return;
    const data = await res.json();
    if (!data || typeof data !== 'object') return;
    if (typeof data.host === 'string' && data.host.trim()) {
      hostState.host = data.host;
    }
    hostState.capabilities = Array.isArray(data.capabilities)
      ? data.capabilities.filter((value) => typeof value === 'string')
      : [];
  } catch {
    // Browser mode is the safe fallback when the host contract is absent.
  }
}

async function pickHostFolder() {
  return postJSON('/api/host/pick-folder', {});
}

function setupObj() {
  const s = setupState.setup;
  return (s && typeof s === 'object') ? s : {};
}

function setSetupOpen(open) {
  setupState.open = open;
  els.setupScrim.hidden = !open;
  els.setupWizard.hidden = !open;
  if (open) setupRender();
}

function showSetupError(msg) {
  els.setupError.textContent = msg;
  els.setupError.hidden = false;
}

function hideSetupError() {
  els.setupError.textContent = '';
  els.setupError.hidden = true;
}

async function fetchSetupStatus() {
  try {
    const res = await fetch('/api/setup');
    if (!res.ok) return null;
    const data = await res.json();
    return (data && typeof data === 'object' && data.setup) ? data : null;
  } catch {
    return null;
  }
}

/* Shared envelope handling for every setup POST. Returns true on ok; the
   error line carries failures and the body stays put (form values kept). */
async function setupPost(path, body) {
  const resp = await postJSON(path, body);
  if (resp === null) {
    showSetupError('Setup service unavailable.');
    return false;
  }
  if (resp.ok === false) {
    showSetupError(typeof resp.error === 'string' ? resp.error : 'Request failed.');
    return false;
  }
  if (resp.setup) setupState.setup = resp.setup;
  if (typeof resp.config_error === 'string') setupState.configError = resp.config_error;
  hideSetupError();
  setupRender();
  return true;
}

function setupGotoStep(step) {
  setupState.step = Math.max(1, Math.min(SETUP_STEP_COUNT, step));
  if (setupState.step > setupState.furthest) setupState.furthest = setupState.step;
  setupRender();
}

function renderSetupIndicator() {
  els.setupSteps.textContent = '';
  for (let i = 1; i <= SETUP_STEP_COUNT; i++) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'setup-step' + (i === setupState.step ? ' active' : '');
    btn.textContent = String(i);
    if (i > setupState.furthest) {
      btn.classList.add('locked');
      btn.disabled = true;
    } else {
      btn.addEventListener('click', () => setupGotoStep(i));
    }
    els.setupSteps.appendChild(btn);
  }
  els.setupStepLabel.textContent = 'STEP ' + setupState.step + ' OF ' + SETUP_STEP_COUNT;
  const info = SETUP_STEP_NAMES[setupState.step] || { title: '', optional: false };
  els.setupStepTitle.textContent = '';
  const titleText = document.createElement('span');
  titleText.textContent = info.title;
  els.setupStepTitle.appendChild(titleText);
  if (info.optional) {
    const badge = document.createElement('span');
    badge.className = 'setup-optional-badge micro';
    badge.textContent = 'OPTIONAL';
    els.setupStepTitle.appendChild(badge);
  }
}

function setupText(text) {
  const p = document.createElement('p');
  p.className = 'setup-text';
  p.textContent = text;
  return p;
}

/* --- step 1: welcome --- */

function renderSetupWelcome(container) {
  container.appendChild(setupText(
    'HAVEN is a local-first assistant for your computer, your information, ' +
    'and the connected world around you.'));
  container.appendChild(setupText(
    'This setup creates your local HAVEN installation. You can connect ' +
    'models, your computer, Home Assistant, devices, voice, and other ' +
    'providers now or add them later.'));
  container.appendChild(setupText('Your core configuration and history stay on this machine.'));
  container.appendChild(setupText(
    'Every step can be skipped or left at its default. The only firm ' +
    'requirement is naming an owner once you have connected a real ' +
    'provider. This takes about two minutes.'));
}

/* --- step 2: data directory --- */

function renderSetupDataDir(container) {
  const dataDir = setupObj().data_dir || {};
  container.appendChild(setupText(
    'HAVEN needs a local folder for its configuration, history, installed ' +
    'provider settings, automations, and other local state.'));
  container.appendChild(setupText('The default is recommended for most people.'));
  container.appendChild(makeCtxRow('Current location', dataDir.resolved || '\u2014'));
  container.appendChild(makeCtxRow(
    'Source', dataDir.source === 'chosen' ? 'custom' : 'default'));

  const form = document.createElement('form');
  form.className = 'model-form setup-dir-form';
  const input = document.createElement('input');
  input.type = 'text';
  input.placeholder = 'custom folder path\u2026';
  input.autocomplete = 'off';
  input.spellcheck = false;
  const use = document.createElement('button');
  use.type = 'submit';
  use.textContent = 'Choose another folder';
  form.appendChild(input);
  form.appendChild(use);
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    await setupPost('/api/setup/data-dir', { path: input.value.trim() });
  });
  container.appendChild(form);

  if (hostSupports('folder_picker')) {
    const chooseNative = document.createElement('button');
    chooseNative.type = 'button';
    chooseNative.className = 'btn';
    chooseNative.textContent = 'Browse for folder…';
    chooseNative.addEventListener('click', async () => {
      const result = await pickHostFolder();
      if (!result) {
        showSetupError('Native folder picker unavailable. You can enter a path above.');
        return;
      }
      if (result.cancelled) return;
      if (!result.ok || typeof result.path !== 'string' || !result.path.trim()) {
        showSetupError(typeof result.error === 'string'
          ? result.error
          : 'Native folder picker unavailable. You can enter a path above.');
        return;
      }
      await setupPost('/api/setup/data-dir', { path: result.path.trim() });
    });
    container.appendChild(chooseNative);
  }

  const useDefault = document.createElement('button');
  useDefault.type = 'button';
  useDefault.className = 'btn';
  useDefault.textContent = 'Use recommended location';
  useDefault.addEventListener('click', async () => {
    await setupPost('/api/setup/data-dir', { path: '' });
  });
  container.appendChild(useDefault);
}

/* --- connections: Home Assistant and devices --- */

function setupFieldLabel(container, title, detail) {
  const wrap = document.createElement('div');
  wrap.className = 'setup-field-label';
  const t = document.createElement('span');
  t.className = 'setup-field-label-title';
  t.textContent = title;
  const d = document.createElement('span');
  d.className = 'muted';
  d.textContent = detail;
  wrap.appendChild(t);
  wrap.appendChild(d);
  container.appendChild(wrap);
}

function renderSetupProvider(container) {
  const provider = setupObj().provider || {};
  if (provider.configured === true) {
    const line = document.createElement('p');
    line.className = 'setup-note muted';
    line.textContent = 'Connected: ' + (provider.base_url || provider.kind || '\u2014');
    container.appendChild(line);
    return; // Skip became Next — the foot's Next advances
  }

  container.appendChild(setupText(
    'If you already use Home Assistant, HAVEN can connect to it to see and ' +
    'control your existing lights, switches, thermostats, covers, cameras, ' +
    'and other supported devices.'));
  container.appendChild(setupText(
    'You do not need Home Assistant to use HAVEN. You can skip this and ' +
    'use HAVEN for your computer, models, files, voice, and other providers.'));

  const form = document.createElement('form');
  form.className = 'setup-provider-form';
  setupFieldLabel(form, 'Home Assistant address',
    'Where HAVEN can reach your Home Assistant server. Example: http://homeassistant.local:8123');
  const url = document.createElement('input');
  url.type = 'text';
  url.placeholder = 'http://homeassistant.local:8123';
  url.autocomplete = 'off';
  url.spellcheck = false;
  form.appendChild(url);

  setupFieldLabel(form, 'Home Assistant access token',
    'Profile → Security → Long-Lived Access Tokens → Create Token. The token stays on this computer.');
  const token = document.createElement('input');
  token.type = 'password';
  token.placeholder = 'access token';
  token.autocomplete = 'off';
  token.spellcheck = false;
  form.appendChild(token);

  const connect = document.createElement('button');
  connect.type = 'submit';
  connect.className = 'btn';
  connect.textContent = 'Connect Home Assistant';
  form.appendChild(connect);
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    await setupPost('/api/setup/provider', {
      kind: 'home_assistant',
      base_url: url.value.trim(),
      token: token.value,
    });
    token.value = ''; // never keep the token on screen
  });
  container.appendChild(form);

  const divider = document.createElement('p');
  divider.className = 'setup-divider muted';
  divider.textContent = '\u2500\u2500\u2500\u2500\u2500\u2500 or \u2500\u2500\u2500\u2500\u2500\u2500';
  container.appendChild(divider);

  const skip = document.createElement('button');
  skip.type = 'button';
  skip.className = 'btn';
  skip.textContent = 'Skip home setup';
  skip.addEventListener('click', async () => {
    const ok = await setupPost('/api/setup/provider', { skip: true });
    if (ok) setupGotoStep(6);
  });
  container.appendChild(skip);
  container.appendChild(setupText(
    'HAVEN works without Home Assistant. You can add Home Assistant or other home providers later from Settings.'));
}

/* --- connections: device discovery --- */

const SETUP_DEVICE_TYPES = ['light', 'thermostat', 'switch', 'fan', 'cover', 'camera'];

function renderSetupCandidate(container, candidate, enrolledIds) {
  const card = document.createElement('div');
  card.className = 'setup-candidate';

  const parts = [String(candidate.candidate_id || 'unknown')];
  if (candidate.source) parts.push(String(candidate.source));
  if (candidate.signal_strength !== null && candidate.signal_strength !== undefined) {
    parts.push('signal ' + candidate.signal_strength);
  }
  const head = document.createElement('div');
  head.className = 'setup-candidate-head';
  const id = document.createElement('span');
  id.className = 'feed-text';
  id.textContent = parts.join(' \u00b7 ');
  head.appendChild(id);
  const dots = document.createElement('span');
  dots.className = 'ctx-dots';
  head.appendChild(dots);
  const suggestion = document.createElement('span');
  suggestion.className = 'muted';
  suggestion.textContent =
    (candidate.suggested_device_type || 'device') +
    (candidate.suggested_room ? ' \u00b7 ' + candidate.suggested_room : '');
  head.appendChild(suggestion);
  card.appendChild(head);

  if (enrolledIds.has(candidate.candidate_id)) {
    const badge = document.createElement('span');
    badge.className = 'setup-enrolled micro';
    badge.textContent = 'ENROLLED';
    head.appendChild(badge);
    container.appendChild(card);
    return;
  }

  const controls = document.createElement('div');
  controls.className = 'setup-enroll';

  const select = document.createElement('select');
  select.setAttribute('aria-label', 'Device type');
  const suggested = String(candidate.suggested_device_type || '');
  const options = SETUP_DEVICE_TYPES.includes(suggested)
    ? SETUP_DEVICE_TYPES
    : SETUP_DEVICE_TYPES.concat(suggested);
  for (const type of options) {
    const opt = document.createElement('option');
    opt.value = type;
    opt.textContent = type;
    if (type === suggested) opt.selected = true;
    select.appendChild(opt);
  }
  controls.appendChild(select);

  const room = document.createElement('input');
  room.type = 'text';
  room.placeholder = 'room';
  room.value = candidate.suggested_room ? String(candidate.suggested_room) : '';
  room.autocomplete = 'off';
  room.spellcheck = false;
  controls.appendChild(room);

  const enroll = document.createElement('button');
  enroll.type = 'button';
  enroll.className = 'btn';
  enroll.textContent = 'Enroll';
  enroll.addEventListener('click', async () => {
    await setupPost('/api/setup/enroll', {
      candidate_id: candidate.candidate_id,
      device_type: select.value,
      room: room.value.trim(),
    });
  });
  controls.appendChild(enroll);

  card.appendChild(controls);
  container.appendChild(card);
}

function renderSetupDiscovery(container) {
  const provider = setupObj().provider || {};
  const discovery = setupObj().discovery || {};
  const enrolled = Array.isArray(discovery.enrolled) ? discovery.enrolled : [];
  const enrolledIds = new Set(enrolled.map((e) => e && e.candidate_id));

  if (provider.configured !== true) {
    container.appendChild(setupText('No home provider is connected yet.'));
    container.appendChild(setupText(
      'HAVEN can also discover devices through supported local providers, such as ' +
      'Bluetooth and network discovery, as those providers are enabled.'));
    container.appendChild(setupText('You can skip this and add devices later.'));
  }

  const scan = document.createElement('button');
  scan.type = 'button';
  scan.className = 'btn';
  scan.textContent = provider.configured === true ? 'Scan' : 'Check for available devices';
  scan.addEventListener('click', async () => {
    await setupPost('/api/setup/discovery/scan', {});
  });
  container.appendChild(scan);

  const skipDevices = document.createElement('button');
  skipDevices.type = 'button';
  skipDevices.className = 'btn';
  skipDevices.textContent = 'Skip devices';
  skipDevices.addEventListener('click', () => setupGotoStep(6));
  container.appendChild(skipDevices);

  const candidates = Array.isArray(discovery.candidates) ? discovery.candidates : [];
  if (!candidates.length) {
    container.appendChild(setupText('No candidates yet \u2014 run a scan.'));
    return;
  }
  for (const candidate of candidates) {
    if (!candidate || typeof candidate !== 'object') continue;
    renderSetupCandidate(container, candidate, enrolledIds);
  }
}

function renderSetupConnections(container) {
  container.appendChild(setupMicroHeading('Home Assistant'));
  container.appendChild(setupText(
    'Home Assistant is one optional connection for the devices and state ' +
    'around you. HAVEN also works without it.'));
  renderSetupProvider(container);

  container.appendChild(setupMicroHeading('Devices'));
  renderSetupDiscovery(container);
}

/* --- step 3: you and authority --- */

/* setupPost re-renders the step on success, so the name input reseeds from
   here — entering several sensors for one person is the common case. */
let setupHouseholdName = '';

function setupMicroHeading(text) {
  const h = document.createElement('div');
  h.className = 'micro';
  h.textContent = text;
  return h;
}

/* Dotted-leader row (ctx-row idiom) with a trailing Remove button; the
   endpoint always takes a single id and removes the whole declaration. */
function makeSetupHouseholdRow(label, value, removePath, removeKey, removeId) {
  const row = document.createElement('div');
  row.className = 'ctx-row';
  const l = document.createElement('span');
  l.className = 'ctx-label';
  l.textContent = label;
  const dots = document.createElement('span');
  dots.className = 'ctx-dots';
  const v = document.createElement('span');
  v.className = 'ctx-value';
  v.textContent = value;
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'btn setup-remove';
  btn.textContent = 'Remove';
  btn.addEventListener('click', async () => {
    await setupPost(removePath, { [removeKey]: removeId });
  });
  row.appendChild(l);
  row.appendChild(dots);
  row.appendChild(v);
  row.appendChild(btn);
  return row;
}

function makeSetupHouseholdInput(placeholder) {
  const input = document.createElement('input');
  input.type = 'text';
  input.placeholder = placeholder;
  input.autocomplete = 'off';
  input.spellcheck = false;
  return input;
}

function renderSetupHousehold(container) {
  const household = setupObj().household || {};
  const people = Array.isArray(household.people) ? household.people : [];
  const contexts = Array.isArray(household.contexts) ? household.contexts : [];

  const peopleSection = document.createElement('div');
  peopleSection.className = 'setup-household-section';
  peopleSection.appendChild(setupMicroHeading('Who uses this HAVEN?'));
  peopleSection.appendChild(setupText(
    'HAVEN needs to know who owns this installation so it knows who can ' +
    'approve important actions.'));
  if (!people.length) {
    peopleSection.appendChild(setupText('No people declared yet.'));
  }
  for (const person of people) {
    if (!person || typeof person !== 'object') continue;
    const card = document.createElement('div');
    card.className = 'setup-person';
    const nameEl = document.createElement('div');
    nameEl.className = 'setup-person-name';
    nameEl.textContent = String(person.name || person.person_id || 'unknown');
    if (person.role === 'owner') {
      const badge = document.createElement('span');
      badge.className = 'setup-person-owner micro';
      badge.textContent = 'OWNER';
      nameEl.appendChild(badge);
    }
    card.appendChild(nameEl);
    const sources = Array.isArray(person.sources) ? person.sources : [];
    for (const source of sources) {
      if (!source || typeof source !== 'object') continue;
      card.appendChild(makeSetupHouseholdRow(
        String(source.entity_id || '\u2014'),
        String(source.room_id || '\u2014'),
        '/api/setup/household/people/remove',
        'person_id', person.person_id));
    }
    peopleSection.appendChild(card);
  }

  const personForm = document.createElement('form');
  personForm.className = 'setup-provider-form';
  const personName = makeSetupHouseholdInput('Your name');
  personName.value = setupHouseholdName;
  const personRole = document.createElement('select');
  personRole.className = 'setup-person-role';
  for (const [value, label] of [['owner', 'Owner'], ['member', 'Member']]) {
    const option = document.createElement('option');
    option.value = value;
    option.textContent = label;
    personRole.appendChild(option);
  }
  personRole.value = people.length ? 'member' : 'owner';
  const addPerson = document.createElement('button');
  addPerson.type = 'submit';
  addPerson.textContent = 'Add person';
  personForm.appendChild(personName);
  personForm.appendChild(personRole);
  personForm.appendChild(addPerson);
  personForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    setupHouseholdName = personName.value;
    await setupPost('/api/setup/household/people', {
      name: personName.value.trim(),
      role: personRole.value,
    });
  });
  peopleSection.appendChild(personForm);
  container.appendChild(peopleSection);

  const sensorAdvanced = document.createElement('details');
  sensorAdvanced.className = 'setup-household-section setup-advanced';
  const sensorSummary = document.createElement('summary');
  sensorSummary.textContent = 'Connect presence sensors';
  sensorAdvanced.appendChild(sensorSummary);
  sensorAdvanced.appendChild(setupText(
    'Tell HAVEN which occupancy sensors report who. A person appears in a ' +
    'room when their sensor says they are there.'));
  if (!people.length) {
    sensorAdvanced.appendChild(setupText('Add a person above first.'));
  } else {
    const sensorForm = document.createElement('form');
    sensorForm.className = 'setup-provider-form';
    const sensorPerson = document.createElement('select');
    sensorPerson.setAttribute('aria-label', 'Person');
    for (const person of people) {
      if (!person || typeof person !== 'object') continue;
      const opt = document.createElement('option');
      opt.value = person.person_id;
      opt.textContent = String(person.name || person.person_id);
      opt.dataset.name = person.name || '';
      opt.dataset.role = person.role || 'member';
      sensorPerson.appendChild(opt);
    }
    const sensorEntity = makeSetupHouseholdInput(
      'occupancy sensor entity id, e.g. binary_sensor.sample_owner_office_occupancy');
    const sensorRoom = makeSetupHouseholdInput('room');
    const addSensor = document.createElement('button');
    addSensor.type = 'submit';
    addSensor.textContent = 'Add sensor';
    sensorForm.appendChild(sensorPerson);
    sensorForm.appendChild(sensorEntity);
    sensorForm.appendChild(sensorRoom);
    sensorForm.appendChild(addSensor);
    sensorForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const opt = sensorPerson.options[sensorPerson.selectedIndex];
      if (!opt) return;
      await setupPost('/api/setup/household/people', {
        name: opt.dataset.name,
        entity_id: sensorEntity.value.trim(),
        room_id: sensorRoom.value.trim(),
        role: opt.dataset.role,
      });
    });
    sensorAdvanced.appendChild(sensorForm);
  }
  container.appendChild(sensorAdvanced);

  const contextsSection = document.createElement('details');
  contextsSection.className = 'setup-household-section setup-advanced';
  const contextsSummary = document.createElement('summary');
  contextsSummary.textContent = 'Advanced household context';
  contextsSection.appendChild(contextsSummary);
  contextsSection.appendChild(setupText(
    'Name the household states HAVEN should track \u2014 an input_boolean ' +
    'that means working late, vacation mode, and so on.'));
  if (!contexts.length) {
    contextsSection.appendChild(setupText('No contexts declared yet.'));
  }
  for (const context of contexts) {
    if (!context || typeof context !== 'object') continue;
    contextsSection.appendChild(makeSetupHouseholdRow(
      String(context.label || context.context_id || 'unknown'),
      String(context.entity_id || '\u2014'),
      '/api/setup/household/contexts/remove',
      'context_id', context.context_id));
  }

  const contextForm = document.createElement('form');
  contextForm.className = 'setup-provider-form';
  const contextLabel = makeSetupHouseholdInput('label, e.g. Working late');
  const contextEntity = makeSetupHouseholdInput(
    'entity id, e.g. input_boolean.working_late');
  const addContext = document.createElement('button');
  addContext.type = 'submit';
  addContext.textContent = 'Add context';
  contextForm.appendChild(contextLabel);
  contextForm.appendChild(contextEntity);
  contextForm.appendChild(addContext);
  contextForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    await setupPost('/api/setup/household/contexts', {
      label: contextLabel.value.trim(),
      entity_id: contextEntity.value.trim(),
    });
  });
  contextsSection.appendChild(contextForm);
  container.appendChild(contextsSection);
}

/* --- step 6: intelligence and voice --- */

function setupPrefChecked(container, key) {
  const input = container.querySelector('input[data-pref="' + key + '"]');
  return !!(input && input.checked);
}

function makeSetupPref(container, key, label, detail, checked) {
  const row = document.createElement('label');
  row.className = 'pending-auto setup-pref';
  const checkbox = document.createElement('input');
  checkbox.type = 'checkbox';
  checkbox.dataset.pref = key;
  checkbox.checked = checked === true;
  checkbox.addEventListener('change', async () => {
    await setupPost('/api/setup/preferences', {
      voice: setupPrefChecked(container, 'voice'),
      intelligence: setupPrefChecked(container, 'intelligence'),
    });
  });
  row.appendChild(checkbox);
  const text = document.createElement('span');
  text.className = 'setup-pref-text';
  const name = document.createElement('span');
  name.textContent = label;
  const sub = document.createElement('span');
  sub.className = 'muted';
  sub.textContent = detail;
  text.appendChild(name);
  text.appendChild(sub);
  row.appendChild(text);
  return row;
}

function renderSetupComputerAccess(container) {
  const computer = setupObj().computer || {};
  const roots = Array.isArray(computer.allowed_roots) ? computer.allowed_roots : [];

  container.appendChild(setupMicroHeading('Computer access'));
  container.appendChild(setupText(
    'Choose the folders HAVEN may read and index for search, recall, and ' +
    'document understanding. Computer access is separate from permission ' +
    'to change files.'));
  container.appendChild(setupText(
    'Reading is the safe default. File organization is an explicit second ' +
    'choice, and every change still crosses HAVEN authority.'));

  if (!roots.length) {
    container.appendChild(setupText('No folders added yet.'));
  }
  for (const root of roots) {
    container.appendChild(makeSetupHouseholdRow(
      root, '', '/api/setup/computer/roots/remove', 'path', root));
  }

  const form = document.createElement('form');
  form.className = 'setup-provider-form';
  const input = document.createElement('input');
  input.type = 'text';
  input.placeholder = 'folder path, e.g. C:/Users/you/Documents';
  input.autocomplete = 'off';
  input.spellcheck = false;
  const addBtn = document.createElement('button');
  addBtn.type = 'submit';
  addBtn.textContent = 'Add folder';
  form.appendChild(input);
  form.appendChild(addBtn);
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    await setupPost('/api/setup/computer/roots', { path: input.value.trim() });
    input.value = '';
  });
  container.appendChild(form);

  if (hostSupports('folder_picker')) {
    const chooseFolder = document.createElement('button');
    chooseFolder.type = 'button';
    chooseFolder.className = 'btn';
    chooseFolder.textContent = 'Browse for folder…';
    chooseFolder.addEventListener('click', async () => {
      const result = await pickHostFolder();
      if (!result) {
        showSetupError('Native folder picker unavailable. You can enter a path above.');
        return;
      }
      if (result.cancelled) return;
      if (!result.ok || typeof result.path !== 'string' || !result.path.trim()) {
        showSetupError(typeof result.error === 'string'
          ? result.error
          : 'Native folder picker unavailable. You can enter a path above.');
        return;
      }
      await setupPost('/api/setup/computer/roots', { path: result.path.trim() });
    });
    container.appendChild(chooseFolder);
  }

  const enableRow = document.createElement('label');
  enableRow.className = 'pending-auto setup-pref';
  const enableBox = document.createElement('input');
  enableBox.type = 'checkbox';
  enableBox.checked = computer.enabled === true;
  enableBox.disabled = !roots.length;
  enableBox.setAttribute('aria-label', 'Allow HAVEN to read and index these folders');
  enableRow.appendChild(enableBox);
  const enableText = document.createElement('span');
  enableText.className = 'setup-pref-text';
  const enableName = document.createElement('span');
  enableName.textContent = 'Allow HAVEN to read/index these folders';
  const enableSub = document.createElement('span');
  enableSub.className = 'muted';
  enableSub.textContent = roots.length
    ? 'Scans the folders above so HAVEN can search and recall them.'
    : 'Add a folder above first.';
  enableText.appendChild(enableName);
  enableText.appendChild(enableSub);
  enableRow.appendChild(enableText);
  container.appendChild(enableRow);

  const organizeRow = document.createElement('label');
  organizeRow.className = 'pending-auto setup-pref';
  const organizeBox = document.createElement('input');
  organizeBox.type = 'checkbox';
  organizeBox.checked = computer.read_only !== true;
  organizeBox.disabled = !computer.enabled;
  organizeBox.setAttribute('aria-label', 'Allow HAVEN to organize files');
  organizeRow.appendChild(organizeBox);
  const organizeText = document.createElement('span');
  organizeText.className = 'setup-pref-text';
  const organizeName = document.createElement('span');
  organizeName.textContent = 'Allow HAVEN to organize files';
  const organizeSub = document.createElement('span');
  organizeSub.className = 'muted';
  organizeSub.textContent = 'Enables write capabilities; each action still requires authority and approval.';
  organizeText.appendChild(organizeName);
  organizeText.appendChild(organizeSub);
  organizeRow.appendChild(organizeText);
  container.appendChild(organizeRow);

  enableBox.addEventListener('change', async () => {
    await setupPost('/api/setup/computer', {
      enabled: enableBox.checked,
      read_only: !organizeBox.checked,
    });
  });
  organizeBox.addEventListener('change', async () => {
    await setupPost('/api/setup/computer', {
      enabled: enableBox.checked,
      read_only: !organizeBox.checked,
    });
  });

  if (computer.enabled === true) {
    const scanBtn = document.createElement('button');
    scanBtn.type = 'button';
    scanBtn.className = 'btn';
    scanBtn.textContent = 'Scan now';
    scanBtn.addEventListener('click', async () => {
      await setupPost('/api/setup/computer/scan', {});
    });
    container.appendChild(scanBtn);
  }
}

function renderSetupPreferences(container) {
  const prefs = setupObj().preferences || {};
  container.appendChild(setupMicroHeading('Intelligence & voice'));
  container.appendChild(setupText(
    'Choose which optional capabilities HAVEN should use on this machine. ' +
    'Models can be installed or connected later.'));
  container.appendChild(makeSetupPref(
    container, 'voice', 'Enable voice',
    'Use a microphone, wake-word model, speech recognition, and speech ' +
    'output when those components are available.',
    prefs.voice === true));
  container.appendChild(makeSetupPref(
    container, 'intelligence', 'Enable model intelligence',
    'Allow HAVEN to use assigned local models or model endpoints for ' +
    'conversation and understanding. HAVEN\u2019s authority system remains ' +
    'separate from whichever model you use.',
    prefs.intelligence === true));
}

/* --- step 7: finish --- */

function renderSetupFinish(container) {
  const s = setupObj();
  container.appendChild(setupMicroHeading('HAVEN is ready'));
  const dataDir = (s.data_dir && typeof s.data_dir === 'object') ? s.data_dir : {};
  container.appendChild(makeCtxRow(
    'Data folder',
    dataDir.source === 'chosen' ? 'custom' : 'default'));
  const provider = (s.provider && typeof s.provider === 'object') ? s.provider : {};
  container.appendChild(makeCtxRow(
    'Home',
    provider.configured === true
      ? 'connected \u00b7 ' + (provider.base_url || '')
      : 'not connected'));
  const discovery = (s.discovery && typeof s.discovery === 'object') ? s.discovery : {};
  const enrolled = Array.isArray(discovery.enrolled) ? discovery.enrolled.length : 0;
  container.appendChild(makeCtxRow(
    'Devices enrolled', String(enrolled)));
  const computer = (s.computer && typeof s.computer === 'object') ? s.computer : {};
  const roots = Array.isArray(computer.allowed_roots) ? computer.allowed_roots : [];
  container.appendChild(makeCtxRow(
    'Computer',
    computer.enabled === true
      ? 'ready · ' + roots.length + (roots.length === 1 ? ' folder' : ' folders')
      : 'not connected'));
  const household = (s.household && typeof s.household === 'object') ? s.household : {};
  const people = Array.isArray(household.people) ? household.people : [];
  const owner = people.find((p) => p && typeof p === 'object' && p.role === 'owner');
  container.appendChild(makeCtxRow(
    'Owner', owner ? String(owner.name || owner.person_id) : 'not declared'));
  const contextsCount = Array.isArray(household.contexts) ? household.contexts.length : 0;
  container.appendChild(makeCtxRow(
    'Household',
    (people.length === 0 && contextsCount === 0)
      ? 'not declared'
      : people.length + ' people \u00b7 ' + contextsCount + ' contexts declared'));
  const prefs = (s.preferences && typeof s.preferences === 'object') ? s.preferences : {};
  container.appendChild(makeCtxRow('Voice control', prefs.voice === true ? 'on' : 'off'));
  container.appendChild(makeCtxRow(
    'Model intelligence', prefs.intelligence === true ? 'on' : 'off'));
  container.appendChild(setupText('You can change any of these later from Settings.'));
}

const SETUP_STEP_RENDERERS = {
  1: renderSetupWelcome,
  2: renderSetupDataDir,
  3: renderSetupHousehold,
  4: renderSetupComputerAccess,
  5: renderSetupConnections,
  6: renderSetupPreferences,
  7: renderSetupFinish,
};

function setupRender() {
  if (!setupState.open) return;
  hideSetupError();
  renderSetupIndicator();
  els.setupWarning.hidden = !setupState.configError;
  if (setupState.configError) els.setupWarning.textContent = setupState.configError;

  els.setupBody.textContent = '';
  const render = SETUP_STEP_RENDERERS[setupState.step] || renderSetupWelcome;
  render(els.setupBody);

  els.setupBack.hidden = setupState.step === 1;
  els.setupNext.textContent = setupState.step === SETUP_STEP_COUNT ? 'Enter HAVEN' : 'Next';
}

async function onSetupNext() {
  if (setupState.step < SETUP_STEP_COUNT) {
    setupGotoStep(setupState.step + 1);
    return;
  }
  const done = await setupPost('/api/setup/complete', {});
  if (!done) return;
  setSetupOpen(false);
  // Setup may have registered providers — resync the app state.
  try {
    const res = await fetch('/api/state');
    if (res.ok) renderState(await res.json());
  } catch {
    // SSE will deliver the next full state on its own.
  }
}

async function refreshSetupOnBoot() {
  const resp = await fetchSetupStatus();
  if (!resp) return; // backend not there yet — no wizard until next load
  setupState.setup = resp.setup;
  setupState.configError = typeof resp.config_error === 'string'
    ? resp.config_error : null;
  if (resp.setup.completed === true) {
    setSetupOpen(false);
    return;
  }
  setupState.step = 1;
  setupState.furthest = 1;
  setSetupOpen(true);
}


/* ---------- people, automations, system views ---------- */

function authoringButton(label, handler, extraClass) {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'btn' + (extraClass ? ' ' + extraClass : '');
  button.textContent = label;
  button.addEventListener('click', handler);
  return button;
}

function authoringField(form, labelText, input) {
  const field = document.createElement('div');
  field.className = 'authoring-field';
  const label = document.createElement('label');
  label.htmlFor = input.id;
  label.textContent = labelText;
  field.appendChild(label);
  field.appendChild(input);
  form.appendChild(field);
  return input;
}

function authoringInput(id, type, value, placeholder) {
  const input = document.createElement('input');
  input.id = id;
  input.name = id;
  input.type = type;
  input.value = value == null ? '' : String(value);
  if (placeholder) input.placeholder = placeholder;
  input.autocomplete = 'off';
  return input;
}

function authoringTextarea(id, value, placeholder) {
  const input = document.createElement('textarea');
  input.id = id;
  input.name = id;
  input.value = value == null ? '' : String(value);
  if (placeholder) input.placeholder = placeholder;
  return input;
}

function authoringSelect(id, options, selected) {
  const select = document.createElement('select');
  select.id = id;
  select.name = id;
  for (const option of options) {
    const row = document.createElement('option');
    row.value = String(option.value);
    row.textContent = option.label;
    row.selected = String(option.value) === String(selected);
    select.appendChild(row);
  }
  return select;
}

function appendWeekdayField(form, selectedDays) {
  const field = document.createElement('div');
  field.className = 'authoring-field';
  const label = document.createElement('span');
  label.textContent = 'Days (leave all unchecked for every day)';
  field.appendChild(label);
  const days = document.createElement('div');
  days.className = 'authoring-weekdays';
  const names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  for (let index = 0; index < names.length; index += 1) {
    const wrapper = document.createElement('label');
    wrapper.className = 'authoring-weekday';
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.name = 'weekday';
    checkbox.value = String(index);
    checkbox.checked = Array.isArray(selectedDays) && selectedDays.includes(index);
    wrapper.appendChild(checkbox);
    wrapper.appendChild(document.createTextNode(names[index]));
    days.appendChild(wrapper);
  }
  field.appendChild(days);
  form.appendChild(field);
}

function selectedWeekdays(form) {
  return Array.from(form.querySelectorAll('input[name="weekday"]:checked'))
    .map((input) => Number(input.value));
}

function showAuthoringError(text) {
  els.authoringError.hidden = !text;
  els.authoringError.textContent = text || '';
}

function closeAuthoringDialog() {
  app.authoring = null;
  els.authoringPanel.hidden = true;
  els.authoringScrim.hidden = true;
  els.authoringForm.textContent = '';
  showAuthoringError('');
}

async function applyAuthoringResponse(response) {
  if (!response || response.httpOk !== true || response.ok !== true) {
    showAuthoringError(
      (response && (response.error || response.detail)) ||
      'HAVEN could not save that change.'
    );
    return false;
  }
  closeAuthoringDialog();
  if (response.state) renderState(response.state);
  else await refreshLiveState();
  await refreshAuthoringDirectories();
  return true;
}

async function submitAuthoring(url, body, method) {
  const response = method === 'PATCH'
    ? await patchJSONDetailed(url, body)
    : method === 'DELETE'
      ? await deleteJSONDetailed(url, body)
      : await postJSONDetailed(url, body);
  await applyAuthoringResponse(response);
}

async function openAuthoringDialog(kind, record) {
  app.authoring = { kind: kind, record: record || null };
  els.authoringPanel.hidden = false;
  els.authoringScrim.hidden = false;
  els.authoringForm.textContent = '';
  showAuthoringError('');

  const editing = !!record;
  const titles = {
    room: editing ? 'Edit room' : 'Add room',
    person: editing ? 'Edit person' : 'Add person',
    context: editing ? 'Edit context' : 'Add context',
    automation: editing ? 'Edit proposed automation' : 'Add automation',
    'resource-automation': 'Add resource automation',
  };
  els.authoringTitle.textContent = titles[kind] || 'Add to your world';
  els.authoringNote.textContent = kind === 'automation'
    ? (editing
      ? 'This proposal is not approved yet. Editing creates a new audited draft; approved automations stay immutable.'
      : 'HAVEN will propose this rule first. An owner must approve it before the scheduler can act.')
    : kind === 'resource-automation'
      ? 'This cross-domain rule is only a proposal until an owner approves it. Email and other confirmation-required actions remain blocked when unattended.'
    : 'This is a household declaration. It remains yours even when a provider is unavailable.';

  const form = els.authoringForm;
  if (kind === 'resource-automation') {
    const optionsResponse = await refreshResourceAutomationOptions();
    const options = app.resourceAutomationOptions;
    if (!options) {
      showAuthoringError('HAVEN could not load the executable automation vocabulary.');
      return;
    }
    const source = authoringField(form, 'What should this rule mean?', authoringTextarea(
      'resource-authoring-source', '', 'e.g. When the project deadline arrives, open the brief'
    ));
    const triggerKind = authoringField(form, 'Trigger', authoringSelect(
      'resource-automation-trigger',
      (options.trigger_kinds || []).map((value) => ({ value, label: value })),
      'time'
    ));
    const timeOfDay = authoringField(form, 'Time (HH:MM)', authoringInput(
      'resource-authoring-time', 'time', '09:00'
    ));
    const weekdays = authoringField(form, 'Weekdays (0=Mon, comma-separated; blank = every day)', authoringInput(
      'resource-authoring-weekdays', 'text', '', 'e.g. 0,1,2,3,4'
    ));
    const eventName = authoringField(form, 'Event name (for event trigger)', authoringInput(
      'resource-authoring-event', 'text', '', 'e.g. task.status_changed'
    ));
    const deadlineSourceKind = authoringField(form, 'Deadline source kind', authoringInput(
      'resource-authoring-deadline-kind', 'text', '', 'e.g. task or calendar'
    ));
    const deadlineSourceId = authoringField(form, 'Deadline source id', authoringInput(
      'resource-authoring-deadline-id', 'text', '', 'optional exact source id'
    ));
    const deadlineOffset = authoringField(form, 'Deadline offset (minutes)', authoringInput(
      'resource-authoring-deadline-offset', 'number', '0'
    ));
    const evidenceKind = authoringField(form, 'Evidence kind (for evidence trigger)', authoringInput(
      'resource-authoring-evidence-kind', 'text', '', 'presence, context, or device'
    ));
    const evidenceConfidence = authoringField(form, 'Minimum evidence confidence', authoringInput(
      'resource-authoring-evidence-confidence', 'number', '0', '0 through 1'
    ));
    const externalProvider = authoringField(form, 'Provider id (for external condition)', authoringInput(
      'resource-authoring-external-provider', 'text', '', 'e.g. home_assistant'
    ));
    const externalCondition = authoringField(form, 'Condition name', authoringInput(
      'resource-authoring-external-condition', 'text', '', 'e.g. reachable'
    ));
    const externalValue = authoringField(form, 'Condition value (JSON)', authoringInput(
      'resource-authoring-external-value', 'text', 'true', 'true, false, a number, or a quoted string'
    ));
    const selector = authoringField(form, 'Selector filters (JSON object, optional)', authoringTextarea(
      'resource-authoring-selector', '{}', '{"project_id":"project-1"}'
    ));
    const domainValues = Array.isArray(options.actions) ? options.actions : [];
    const domain = authoringField(form, 'Action domain', authoringSelect(
      'resource-authoring-domain',
      domainValues.map((item) => ({ value: item.domain, label: item.domain })),
      domainValues[0] && domainValues[0].domain
    ));
    const action = authoringField(form, 'Action', authoringSelect(
      'resource-authoring-action', [], ''
    ));
    const syncActions = () => {
      const selected = domainValues.find((item) => item.domain === domain.value);
      action.textContent = '';
      for (const value of (selected && selected.actions) || []) {
        const option = document.createElement('option');
        option.value = value;
        option.textContent = value;
        action.appendChild(option);
      }
    };
    domain.addEventListener('change', syncActions);
    syncActions();
    const consequence = authoringField(form, 'Consequence class', authoringSelect(
      'resource-authoring-consequence',
      (options.consequence_classes || []).map((value) => ({ value, label: value })),
      'reversible_local'
    ));
    const resourceId = authoringField(form, 'Resource id (optional)', authoringInput(
      'resource-authoring-resource', 'text', '', 'current resource id when the action names one'
    ));
    const parameters = authoringField(form, 'Action parameters (JSON object, optional)', authoringTextarea(
      'resource-automation-parameters', '{}', '{"destination":"/briefs"}'
    ));
    const note = document.createElement('p');
    note.className = 'authoring-inline-note muted';
    note.textContent = 'Parameter bags are passed to the existing governed domain adapter. Creation never approves or executes the rule.';
    form.appendChild(note);
    const actions = document.createElement('div');
    actions.className = 'authoring-form-actions';
    actions.appendChild(authoringButton('Cancel', closeAuthoringDialog));
    actions.appendChild(authoringButton('Propose resource automation', async () => {
      try {
        const parseObject = (text, label) => {
          const parsed = JSON.parse(text || '{}');
          if (!parsed || Array.isArray(parsed) || typeof parsed !== 'object') {
            throw new Error(label + ' must be a JSON object.');
          }
          return parsed;
        };
        const weekdayValues = weekdays.value.split(',').map((value) => value.trim()).filter(Boolean);
        const weekdayNumbers = weekdayValues.map((value) => Number(value));
        if (weekdayNumbers.some((value) => !Number.isInteger(value) || value < 0 || value > 6)) {
          throw new Error('Weekdays must be integers from 0 through 6.');
        }
        let triggerParameters;
        if (triggerKind.value === 'time') {
          triggerParameters = [['time_of_day', timeOfDay.value.trim()], ['weekdays', weekdayNumbers], ['window_minutes', 5]];
        } else if (triggerKind.value === 'event') {
          triggerParameters = [['event_name', eventName.value.trim()]];
        } else if (triggerKind.value === 'evidence') {
          const confidence = Number(evidenceConfidence.value || 0);
          if (!evidenceKind.value.trim()) throw new Error('An evidence kind is required for an evidence trigger.');
          if (!Number.isFinite(confidence) || confidence < 0 || confidence > 1) {
            throw new Error('Minimum evidence confidence must be between 0 and 1.');
          }
          triggerParameters = [['evidence_kind', evidenceKind.value.trim()], ['min_confidence', confidence]];
        } else if (triggerKind.value === 'deadline') {
          triggerParameters = [
            ...(deadlineSourceKind.value.trim() ? [['source_kind', deadlineSourceKind.value.trim()]] : []),
            ...(deadlineSourceId.value.trim() ? [['source_id', deadlineSourceId.value.trim()]] : []),
            ['offset_minutes', Number(deadlineOffset.value || 0)],
          ];
        } else {
          if (!externalProvider.value.trim() || !externalCondition.value.trim()) {
            throw new Error('Provider id and condition are required for an external-condition trigger.');
          }
          triggerParameters = [
            ['provider_id', externalProvider.value.trim()],
            ['condition', externalCondition.value.trim()],
            ['value', JSON.parse(externalValue.value || 'null')],
          ];
        }
        if (triggerKind.value === 'event' && !eventName.value.trim()) {
          throw new Error('An event name is required for an event trigger.');
        }
        const actionParameters = parseObject(parameters.value, 'Action parameters');
        if (resourceId.value.trim()) actionParameters.resource_id = resourceId.value.trim();
        const specId = (window.crypto && window.crypto.randomUUID)
          ? window.crypto.randomUUID() : 'web-' + Date.now();
        const response = await postJSONDetailed('/api/resource-automations', {
          rule_id: 'resource-' + specId,
          spec: {
            spec_id: specId,
            household_id: options.household_id,
            trigger: { kind: triggerKind.value, parameters: triggerParameters },
            selector: { parameters: Object.entries(parseObject(selector.value, 'Selector')) },
            action: {
              domain: domain.value,
              action: action.value,
              consequence_class: consequence.value,
              parameters: Object.entries(actionParameters),
            },
            source_text: source.value.trim(),
            created_by: options.created_by,
          },
        });
        if (!response || response.httpOk !== true || response.ok !== true) {
          throw new Error((response && (response.error || response.detail)) || 'HAVEN refused the proposal.');
        }
        closeAuthoringDialog();
        await refreshResourceAutomations();
      } catch (error) {
        showAuthoringError(error instanceof Error ? error.message : 'HAVEN could not create the proposal.');
      }
    }, 'btn-approve'));
    form.appendChild(actions);
  } else if (kind === 'room') {
    const name = authoringField(form, 'Room name', authoringInput('authoring-name', 'text', record && record.name, 'e.g. Office'));
    const actions = document.createElement('div');
    actions.className = 'authoring-form-actions';
    actions.appendChild(authoringButton('Cancel', closeAuthoringDialog));
    actions.appendChild(authoringButton(editing ? 'Save room' : 'Add room', async () => {
      await submitAuthoring(
        editing ? '/api/rooms/' + encodeURIComponent(record.id || record.room_id) : '/api/rooms',
        { name: name.value.trim() },
        editing ? 'PATCH' : 'POST'
      );
    }, 'btn-approve'));
    form.appendChild(actions);
  } else if (kind === 'person') {
    const personId = record && (record.person_id || record.id);
    const name = authoringField(form, 'Name', authoringInput('authoring-name', 'text', record && record.name, 'e.g. Sample Owner'));
    const role = authoringField(form, 'Role', authoringSelect(
      'authoring-role',
      [{ value: 'member', label: 'Member' }, { value: 'owner', label: 'Owner' }],
      record && record.role ? record.role : 'member'
    ));
    const actions = document.createElement('div');
    actions.className = 'authoring-form-actions';
    actions.appendChild(authoringButton('Cancel', closeAuthoringDialog));
    actions.appendChild(authoringButton(editing ? 'Save person' : 'Add person', async () => {
      await submitAuthoring(
        editing ? '/api/people/' + encodeURIComponent(personId) : '/api/people',
        editing ? { name: name.value.trim(), role: role.value } : { name: name.value.trim(), role: role.value },
        editing ? 'PATCH' : 'POST'
      );
    }, 'btn-approve'));
    form.appendChild(actions);
  } else if (kind === 'context') {
    const contextId = record && record.context_id;
    const label = authoringField(form, 'Context name', authoringInput('authoring-label', 'text', record && record.label, 'e.g. Working late'));
    const entity = authoringField(form, 'Provider entity', authoringInput('authoring-entity', 'text', record && record.entity_id, 'e.g. input_boolean.working_late'));
    const actions = document.createElement('div');
    actions.className = 'authoring-form-actions';
    actions.appendChild(authoringButton('Cancel', closeAuthoringDialog));
    actions.appendChild(authoringButton(editing ? 'Save context' : 'Add context', async () => {
      await submitAuthoring(
        editing ? '/api/contexts/' + encodeURIComponent(contextId) : '/api/contexts',
        { label: label.value.trim(), entity_id: entity.value.trim() },
        editing ? 'PATCH' : 'POST'
      );
    }, 'btn-approve'));
    form.appendChild(actions);
  } else if (kind === 'automation') {
    const rule = record || {};
    const schedule = rule.schedule || {};
    const source = authoringField(form, 'What should HAVEN do?', authoringTextarea(
      'authoring-source', rule.summary, 'e.g. Turn off the office light'
    ));
    const time = authoringField(form, 'At', authoringInput('authoring-time', 'time', schedule.time_of_day || '22:00'));
    appendWeekdayField(form, Array.isArray(schedule.weekdays) ? schedule.weekdays : []);
    let target = null;
    let capability = null;
    let options = [];
    if (!editing) {
      const optionResponse = await requestJSON('/api/automations/options');
      options = optionResponse && optionResponse.ok === true && Array.isArray(optionResponse.options)
        ? optionResponse.options : [];
      if (!options.length) {
        const unavailable = document.createElement('p');
        unavailable.className = 'authoring-inline-note muted';
        unavailable.textContent = 'No writable device capabilities are available yet.';
        form.appendChild(unavailable);
      } else {
        target = authoringField(form, 'Device', authoringSelect(
          'authoring-target',
          options.map((option, index) => ({
            value: index,
            label: (option.room ? option.room + ' · ' : '') + option.device_id,
          })),
          0
        ));
        capability = authoringField(form, 'Control', authoringSelect('authoring-capability', [], 0));
        const syncCapabilities = () => {
          capability.textContent = '';
          const selected = options[Number(target.value)];
          if (selected) {
            const row = document.createElement('option');
            row.value = selected.capability;
            row.textContent = selected.capability + ' · ' + selected.service;
            capability.appendChild(row);
          }
        };
        target.addEventListener('change', syncCapabilities);
        syncCapabilities();
      }
    }
    const actions = document.createElement('div');
    actions.className = 'authoring-form-actions';
    actions.appendChild(authoringButton('Cancel', closeAuthoringDialog));
    actions.appendChild(authoringButton(editing ? 'Save proposal' : 'Propose automation', async () => {
      const body = {
        source_text: source.value.trim(),
        time_of_day: time.value,
        weekdays: selectedWeekdays(form),
        interpretation: source.value.trim(),
        justification: editing ? 'edited automation in HAVEN' : undefined,
      };
      if (editing) {
        await submitAuthoring('/api/automations/' + encodeURIComponent(rule.rule_id), body, 'PATCH');
        return;
      }
      const selected = options[Number(target && target.value)];
      if (!selected) {
        showAuthoringError('Choose a writable device capability first.');
        return;
      }
      body.target_device_id = selected.device_id;
      body.capability = selected.capability;
      body.service = selected.service;
      await submitAuthoring('/api/automations', body, 'POST');
    }, 'btn-approve'));
    form.appendChild(actions);
  }
}

function renderPeople(payload) {
  const people = Array.isArray(app.peopleDirectory)
    ? app.peopleDirectory
    : (Array.isArray(payload.people) ? payload.people : []);
  els.peopleCount.textContent =
    people.length + (people.length === 1 ? ' person' : ' people');
  els.peopleList.textContent = '';
  if (!people.length) {
    const empty = document.createElement('div');
    empty.className = 'feed-empty muted';
    empty.textContent = 'No people declared yet.';
    els.peopleList.appendChild(empty);
  } else {
    for (const person of people) {
      const personId = person.person_id || person.id;
      const present = person.present === true || !!person.room;
      const card = document.createElement('div');
      card.className = 'person-card';

      const name = document.createElement('div');
      name.className = 'room-name';
      name.textContent = person.name || 'Unknown';
      card.appendChild(name);

      const role = document.createElement('div');
      role.className = 'room-sub';
      role.textContent = (person.role || 'member') + (person.room ? ' · ' + person.room : '');
      card.appendChild(role);

      const status = document.createElement('span');
      status.className = 'person-status micro' + (present ? ' present' : '');
      status.textContent = present ? 'PRESENT' : 'AWAY';
      card.appendChild(status);

      const actions = document.createElement('div');
      actions.className = 'authoring-actions';
      actions.appendChild(authoringButton('Edit', () => openAuthoringDialog('person', person)));
      actions.appendChild(authoringButton('Delete', async () => {
        if (!window.confirm('Remove ' + (person.name || personId) + ' from this HAVEN?')) return;
        await submitAuthoring('/api/people/' + encodeURIComponent(personId), {}, 'DELETE');
      }));
      card.appendChild(actions);
      els.peopleList.appendChild(card);
    }
  }
  renderContextsAuthoring();
}

function renderContextsAuthoring() {
  if (!els.contextsList) return;
  const contexts = Array.isArray(app.contextsDirectory) ? app.contextsDirectory : [];
  els.contextsList.textContent = '';
  if (!contexts.length) {
    const empty = document.createElement('p');
    empty.className = 'feed-empty muted';
    empty.textContent = 'No contexts declared yet.';
    els.contextsList.appendChild(empty);
    return;
  }
  for (const context of contexts) {
    const row = document.createElement('div');
    row.className = 'feed-row';
    row.appendChild(makeCtxRow(context.label, context.entity_id));
    const actions = document.createElement('span');
    actions.className = 'authoring-actions';
    actions.appendChild(authoringButton('Edit', () => openAuthoringDialog('context', context)));
    actions.appendChild(authoringButton('Delete', async () => {
      if (!window.confirm('Remove the ' + (context.label || 'context') + ' declaration?')) return;
      await submitAuthoring('/api/contexts/' + encodeURIComponent(context.context_id), {}, 'DELETE');
    }));
    row.appendChild(actions);
    els.contextsList.appendChild(row);
  }
}

const AUTO_BADGE_CLASS = {
  approved: 'approved',
  proposed: 'proposed',
  revoked: 'revoked',
};

function renderAutomations(payload) {
  const rules = Array.isArray(payload.automations) ? payload.automations : [];
  if (app.automationFocus && !rules.some((rule) => rule.rule_id === app.automationFocus)) {
    app.automationFocus = null;
  }
  els.automationsCount.textContent =
    rules.length + (rules.length === 1 ? ' rule' : ' rules');
  els.automationsList.textContent = '';
  if (!rules.length) {
    const empty = document.createElement('div');
    empty.className = 'feed-empty muted';
    empty.textContent = 'No automations yet.';
    els.automationsList.appendChild(empty);
    return;
  }
  for (const rule of rules) {
    const row = document.createElement('div');
    row.className = 'feed-row automation-row' +
      (app.automationFocus === rule.rule_id ? ' focused' : '');

    const action = document.createElement('span');
    action.className = 'feed-type micro';
    action.textContent = rule.action || '';

    const body = document.createElement('span');
    body.className = 'feed-text';
    body.textContent = rule.summary || '';

    row.appendChild(action);
    row.appendChild(body);

    if (rule.target) {
      const target = document.createElement('span');
      target.className = 'feed-target muted';
      target.textContent = rule.target;
      row.appendChild(target);
    }

    const dots = document.createElement('span');
    dots.className = 'ctx-dots';
    row.appendChild(dots);

    const status = document.createElement('span');
    status.className = 'auto-badge ' + (AUTO_BADGE_CLASS[rule.status] || '');
    status.textContent = rule.status || 'unknown';
    row.appendChild(status);

    const stamp = document.createElement('span');
    stamp.className = 'feed-stamp';
    stamp.textContent = fmtDateTime(rule.approved_at);
    row.appendChild(stamp);

    const actions = document.createElement('span');
    actions.className = 'automation-actions';
    actions.appendChild(authoringButton(
      app.automationFocus === rule.rule_id ? 'Focused' : 'Focus',
      () => {
        app.automationFocus = app.automationFocus === rule.rule_id ? null : rule.rule_id;
        renderAutomations(payload);
        renderFocusLabel();
      }
    ));
    if (rule.status === 'proposed') {
      actions.appendChild(authoringButton('Edit', () => openAuthoringDialog('automation', rule)));
      actions.appendChild(authoringButton('Approve', async () => {
        await applyAuthoringResponse(await postJSONDetailed(
          '/api/automations/' + encodeURIComponent(rule.rule_id) + '/approve',
          { justification: 'owner approved automation from HAVEN' }
        ));
      }, 'btn-approve'));
    }
    if (rule.status === 'approved') {
      const scheduler = (app.data && Array.isArray(app.data.scheduler))
        ? app.data.scheduler.find((item) => item.rule_id === rule.rule_id) : null;
      const toggle = authoringButton(scheduler && scheduler.enabled === false ? 'Enable' : 'Disable', async () => {
        await applyAuthoringResponse(await patchJSONDetailed(
          '/api/automations/' + encodeURIComponent(rule.rule_id),
          { enabled: !(scheduler && scheduler.enabled === false) }
        ));
      });
      actions.appendChild(toggle);
    }
    if (rule.status === 'proposed' || rule.status === 'approved') {
      actions.appendChild(authoringButton(rule.status === 'proposed' ? 'Discard' : 'Revoke', async () => {
        if (!window.confirm('Revoke this automation?')) return;
        await applyAuthoringResponse(await deleteJSONDetailed(
          '/api/automations/' + encodeURIComponent(rule.rule_id),
          { justification: 'owner revoked automation from HAVEN' }
        ));
      }));
    }
    if (actions.childNodes.length) row.appendChild(actions);

    els.automationsList.appendChild(row);
  }
}

function makeSysSection(title) {
  const sec = document.createElement('section');
  sec.className = 'sys-section';
  const h = document.createElement('h3');
  h.className = 'micro';
  h.textContent = title;
  sec.appendChild(h);
  return sec;
}

function makeSysUnavailable() {
  const p = document.createElement('p');
  p.className = 'sys-unavailable muted';
  p.textContent = 'unavailable';
  return p;
}

function makeProviderRow(provider) {
  const row = document.createElement('div');
  row.className = 'feed-row';

  const kind = document.createElement('span');
  kind.className = 'feed-type micro';
  kind.textContent = provider.kind || '';

  const id = document.createElement('span');
  id.className = 'feed-text';
  id.textContent = provider.provider_id || '';

  row.appendChild(kind);
  row.appendChild(id);

  const caps = Array.isArray(provider.capabilities) ? provider.capabilities : [];
  if (caps.length) {
    const shown = caps.slice(0, 4).join(', ') +
      (caps.length > 4 ? ' +' + (caps.length - 4) : '');
    const list = document.createElement('span');
    list.className = 'muted';
    list.textContent = shown;
    row.appendChild(list);
  }

  return row;
}

function renderSystem(payload) {
  const sys = (payload.system && typeof payload.system === 'object') ? payload.system : null;
  els.systemBody.textContent = '';

  const core = makeSysSection('CORE');
  const engine = makeSysSection('ENGINE');
  const providers = makeSysSection('PROVIDERS');

  if (!sys) {
    core.appendChild(makeSysUnavailable());
    engine.appendChild(makeSysUnavailable());
    providers.appendChild(makeSysUnavailable());
  } else {
    core.appendChild(makeCtxRow('Revision', sys.revision != null ? String(sys.revision) : '—'));
    const events = sys.event_count != null ? sys.event_count : 0;
    core.appendChild(makeCtxRow('Events', String(events)));
    const memories = sys.memory_count != null ? sys.memory_count : 0;
    core.appendChild(makeCtxRow('Memories', String(memories)));

    const eng = (sys.engine && typeof sys.engine === 'object') ? sys.engine : {};
    const mins = eng.human_override_minutes;
    engine.appendChild(makeCtxRow('Human override', mins != null ? mins + ' min' : '—'));
    const conf = eng.minimum_confidence;
    engine.appendChild(makeCtxRow('Minimum evidence confidence',
      conf != null ? (Number.isInteger(conf) ? conf.toFixed(1) : String(conf)) : '—'));

    const list = Array.isArray(sys.providers) ? sys.providers : [];
    if (!list.length) {
      const none = document.createElement('p');
      none.className = 'sys-unavailable muted';
      none.textContent = 'No providers registered.';
      providers.appendChild(none);
    } else {
      for (const provider of list) providers.appendChild(makeProviderRow(provider));
    }
  }

  const setupSec = makeSysSection('SETUP');
  const setupInfo = setupObj();
  const setupDone = setupInfo.completed === true;
  setupSec.appendChild(makeCtxRow('Setup state', setupDone ? 'complete' : 'not complete'));
  const setupBtn = document.createElement('button');
  setupBtn.type = 'button';
  setupBtn.className = 'btn';
  setupBtn.textContent = setupDone ? 'Reopen setup' : 'Open setup';
  setupBtn.addEventListener('click', async () => {
    if (setupDone) {
      const ok = await setupPost('/api/setup/reopen', {});
      if (!ok) return;
      setupState.step = SETUP_STEP_COUNT;
      setupState.furthest = SETUP_STEP_COUNT;
    }
    setSetupOpen(true);
  });
  setupSec.appendChild(setupBtn);

  els.systemBody.appendChild(core);
  els.systemBody.appendChild(engine);
  els.systemBody.appendChild(providers);
  els.systemBody.appendChild(makeProviderPackagesSection());
  els.systemBody.appendChild(setupSec);
  els.systemBody.appendChild(makeDiagnosticsSection());
  els.systemBody.appendChild(makeBackupSection());
  els.systemBody.appendChild(makeServiceSection());
}

/* ---------- system diagnostics & backup ---------- */

/* Diagnostics + backup state lives outside the SSE payload: fetched on
   System view entry and after backup actions; both sections re-render from
   this state on every renderSystem call. Missing keys render muted '—'. */
const diagState = {
  diagnostics: null, // last GET /api/system/diagnostics payload
  probe: null,       // {tone, text} inline probe result
  probeBusy: false,
  backups: null,     // array | null (null = not fetched yet)
  backupNote: null,  // {tone, text} quiet confirmation
  backupError: null, // section-scoped error string
  busy: new Set(),   // backup ids with an in-flight action
  service: null,     // last GET /api/system/service payload (the .service object)
  serviceBusy: false,
  serviceNote: null, // {tone, text} inline install/uninstall result
  providerPackages: null,   // array | null (null = not fetched yet)
  providerBusy: new Set(),  // entry_point_name / provider_id with an in-flight action
  providerNotes: {},        // entry_point_name -> {tone, text}, per-package feedback
  providerDrafts: {},       // entry_point_name -> {fieldName: value}, in-progress config form input
};

/* postJSON swallows non-2xx bodies; the diagnostics endpoints signal
   failure with 400 + {ok:false,error}, so parse the envelope regardless
   of status. */
async function diagPost(url, body) {
  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body == null ? {} : body),
    });
    const data = await res.json().catch(() => null);
    return { status: res.status, data: data };
  } catch {
    return null;
  }
}

function diagNumber(v) {
  return (typeof v === 'number' && Number.isFinite(v)) ? v : null;
}

/* 'N ua · M ub', '—' when either count is missing. */
function diagPair(a, ua, b, ub) {
  if (a == null || b == null) return '—';
  return a + ' ' + ua + ' · ' + b + ' ' + ub;
}

/* seconds → '42 s' | '5 min' | '2 h 10 min'; '—' when absent. */
function fmtUptime(seconds) {
  const total = diagNumber(seconds);
  if (total == null || total < 0) return '—';
  const s = Math.floor(total);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (h && m) return h + ' h ' + m + ' min';
  if (h) return h + ' h';
  if (m) return m + ' min';
  return s + ' s';
}

function makeDiagNote(tone, text) {
  const p = document.createElement('p');
  p.className = 'diag-note' + (tone ? ' ' + tone : '');
  p.textContent = text;
  return p;
}

function diagRerender() {
  if (app.data) renderSystem(app.data);
}

function makeDiagnosticsSection() {
  const sec = makeSysSection('DIAGNOSTICS');
  const d = diagState.diagnostics;
  if (!d || typeof d !== 'object') {
    sec.appendChild(makeSysUnavailable());
    return sec;
  }

  const world = (d.world && typeof d.world === 'object') ? d.world : {};
  const worldLabel = world.mode === 'demo'
    ? 'Simulated household'
    : world.mode === 'home_assistant'
      ? 'Home Assistant'
      : 'Local HAVEN';
  sec.appendChild(makeCtxRow('World', worldLabel));

  const dirRow = makeCtxRow('Data dir',
    typeof d.data_dir === 'string' && d.data_dir ? d.data_dir : '—');
  dirRow.lastElementChild.className = 'ctx-value diag-mono muted';
  sec.appendChild(dirRow);

  const provider = (d.provider && typeof d.provider === 'object') ? d.provider : {};
  const providerText = provider.configured === true
    ? (typeof provider.base_url === 'string' && provider.base_url ? provider.base_url : 'configured')
    : 'not configured';
  const providerRow = makeCtxRow('Provider', providerText);
  const probeBtn = document.createElement('button');
  probeBtn.type = 'button';
  probeBtn.className = 'btn btn-sm';
  probeBtn.textContent = diagState.probeBusy ? 'Testing…' : 'Test connection';
  probeBtn.disabled = diagState.probeBusy;
  probeBtn.addEventListener('click', runProbe);
  providerRow.appendChild(probeBtn);
  sec.appendChild(providerRow);

  const operational = providerOperationalSummary(provider.operational);
  if (operational) {
    sec.appendChild(makeCtxRow('Provider capabilities', operational));
  }
  if (provider.operational && typeof provider.operational === 'object') {
    if (typeof provider.operational.offline_behavior === 'string' && provider.operational.offline_behavior) {
      sec.appendChild(makeCtxRow('Provider offline behavior', provider.operational.offline_behavior));
    }
    if (typeof provider.operational.refresh_strategy === 'string' && provider.operational.refresh_strategy) {
      sec.appendChild(makeCtxRow('Provider refresh', provider.operational.refresh_strategy));
    }
  }

  if (diagState.probe) {
    sec.appendChild(makeDiagNote(diagState.probe.tone, diagState.probe.text));
  }

  const hh = (d.household && typeof d.household === 'object') ? d.household : {};
  sec.appendChild(makeCtxRow('Household',
    diagPair(diagNumber(hh.people), 'people', diagNumber(hh.contexts), 'contexts')));

  const dev = (d.devices && typeof d.devices === 'object') ? d.devices : {};
  sec.appendChild(makeCtxRow('Devices',
    diagPair(diagNumber(dev.enrolled), 'enrolled', diagNumber(dev.registered), 'registered')));

  const rules = (d.rules && typeof d.rules === 'object') ? d.rules : {};
  const rt = diagNumber(rules.total);
  const ra = diagNumber(rules.approved);
  const rp = diagNumber(rules.proposed);
  sec.appendChild(makeCtxRow('Rules',
    rt != null && ra != null && rp != null
      ? rt + ' total · ' + ra + ' approved · ' + rp + ' proposed'
      : '—'));

  const sched = (d.scheduler && typeof d.scheduler === 'object') ? d.scheduler : {};
  sec.appendChild(makeCtxRow('Scheduler',
    diagPair(diagNumber(sched.entries), 'entries', diagNumber(sched.enabled), 'enabled')));

  const events = diagNumber(d.events);
  sec.appendChild(makeCtxRow('Events', events != null ? String(events) : '—'));

  const models = (d.models && typeof d.models === 'object') ? d.models : {};
  sec.appendChild(makeCtxRow('Models',
    diagPair(diagNumber(models.registered), 'registered', diagNumber(models.loaded), 'loaded')));

  const voice = (d.voice && typeof d.voice === 'object') ? d.voice : {};
  const voiceText = voice.enabled === true
    ? 'enabled' + (typeof voice.state === 'string' && voice.state ? ' · ' + voice.state : '')
    : 'disabled';
  sec.appendChild(makeCtxRow('Voice', voiceText));

  sec.appendChild(makeCtxRow('Uptime', fmtUptime(d.uptime_seconds)));

  if (typeof d.config_error === 'string' && d.config_error) {
    sec.appendChild(makeDiagNote('diag-warn', d.config_error));
  }
  return sec;
}

async function runProbe() {
  if (diagState.probeBusy) return;
  diagState.probeBusy = true;
  diagRerender();
  const resp = await diagPost('/api/system/diagnostics/probe', {});
  diagState.probeBusy = false;
  const data = resp && resp.data && typeof resp.data === 'object' ? resp.data : null;
  if (data && data.ok === false) {
    diagState.probe = {
      tone: 'diag-warn',
      text: typeof data.error === 'string' && data.error ? data.error : 'probe failed',
    };
  } else if (data && data.ok === true && data.reachable === true) {
    diagState.probe = { tone: 'diag-ok', text: 'reachable' };
  } else if (data && data.ok === true) {
    const detail = typeof data.detail === 'string' && data.detail ? data.detail : 'no detail';
    diagState.probe = { tone: 'diag-warn', text: 'unreachable: ' + detail };
  } else {
    diagState.probe = { tone: 'diag-warn', text: 'probe failed' };
  }
  diagRerender();
}

/* System view entry + after every backup action. No polling. */
async function refreshSystemDetails() {
  try {
    const res = await fetch('/api/system/diagnostics');
    if (res.ok) {
      const data = await res.json();
      if (data && data.ok && data.diagnostics && typeof data.diagnostics === 'object') {
        diagState.diagnostics = data.diagnostics;
      }
    }
  } catch {
    // Backend may not be up yet — muted '—' rows render below.
  }
  try {
    const res = await fetch('/api/system/backups');
    if (res.ok) {
      const data = await res.json();
      if (data && data.ok && Array.isArray(data.backups)) diagState.backups = data.backups;
    }
  } catch {
    // Same — the list renders 'unavailable' until fetched.
  }
  try {
    const res = await fetch('/api/system/service');
    if (res.ok) {
      const data = await res.json();
      if (data && data.ok && data.service && typeof data.service === 'object') {
        diagState.service = data.service;
      }
    }
  } catch {
    // Same — the status row renders '—' until fetched.
  }
  try {
    const res = await fetch('/api/setup/providers/packages');
    if (res.ok) {
      const data = await res.json();
      if (data && data.ok && Array.isArray(data.providers)) diagState.providerPackages = data.providers;
    }
  } catch {
    // Same — the list renders 'unavailable' until fetched.
  }
  diagRerender();
}

function makeBackupSection() {
  const sec = makeSysSection('BACKUP');

  const createBtn = document.createElement('button');
  createBtn.type = 'button';
  createBtn.className = 'btn';
  createBtn.textContent = 'Create backup';
  createBtn.addEventListener('click', createBackup);
  sec.appendChild(createBtn);

  if (diagState.backupError) {
    sec.appendChild(makeDiagNote('diag-warn', diagState.backupError));
  }
  if (diagState.backupNote) {
    sec.appendChild(makeDiagNote(diagState.backupNote.tone, diagState.backupNote.text));
  }

  const backups = diagState.backups;
  if (!backups) {
    sec.appendChild(makeSysUnavailable());
  } else if (!backups.length) {
    const none = document.createElement('p');
    none.className = 'sys-unavailable muted';
    none.textContent = 'No backups yet.';
    sec.appendChild(none);
  } else {
    for (const backup of backups) sec.appendChild(makeBackupRow(backup));
  }
  return sec;
}

function makeBackupRow(backup) {
  const b = (backup && typeof backup === 'object') ? backup : {};
  const id = typeof b.id === 'string' && b.id ? b.id : null;
  const row = document.createElement('div');
  row.className = 'feed-row';

  const idEl = document.createElement('span');
  idEl.className = 'feed-text diag-mono';
  idEl.textContent = id || 'unknown';
  row.appendChild(idEl);

  const when = document.createElement('span');
  when.className = 'muted';
  when.textContent = typeof b.created_at === 'string' && b.created_at ? b.created_at : '—';
  row.appendChild(when);

  const files = Array.isArray(b.files) ? b.files.length : 0;
  const count = document.createElement('span');
  count.className = 'muted';
  count.textContent = files + (files === 1 ? ' file' : ' files');
  row.appendChild(count);

  const busy = id != null && diagState.busy.has(id);
  const restoreBtn = document.createElement('button');
  restoreBtn.type = 'button';
  restoreBtn.className = 'btn btn-sm';
  restoreBtn.textContent = 'Restore';
  restoreBtn.disabled = busy;
  restoreBtn.addEventListener('click', () => { if (id != null) restoreBackup(id); });
  row.appendChild(restoreBtn);

  const deleteBtn = document.createElement('button');
  deleteBtn.type = 'button';
  deleteBtn.className = 'btn btn-sm';
  deleteBtn.textContent = 'Delete';
  deleteBtn.disabled = busy;
  deleteBtn.addEventListener('click', () => { if (id != null) deleteBackup(id); });
  row.appendChild(deleteBtn);

  return row;
}

function diagBackupError(resp, fallback) {
  const data = resp && resp.data && typeof resp.data === 'object' ? resp.data : null;
  if (data && typeof data.error === 'string' && data.error) return data.error;
  return fallback;
}

async function createBackup() {
  diagState.backupError = null;
  const resp = await diagPost('/api/system/backup', {});
  const data = resp && resp.data && typeof resp.data === 'object' ? resp.data : null;
  if (data && data.ok === true && data.backup && typeof data.backup.id === 'string') {
    diagState.backupNote = { tone: 'diag-ok', text: 'Backup ' + data.backup.id + ' created' };
  } else {
    diagState.backupNote = null;
    diagState.backupError = diagBackupError(resp, 'Backup failed');
  }
  await refreshSystemDetails();
}

async function restoreBackup(id) {
  diagState.backupError = null;
  diagState.busy.add(id);
  diagRerender();
  const resp = await diagPost('/api/system/backup/restore', { id: id });
  diagState.busy.delete(id);
  const data = resp && resp.data && typeof resp.data === 'object' ? resp.data : null;
  if (data && data.ok === true) {
    const result = data.result && typeof data.result === 'object' ? data.result : {};
    diagState.backupNote = result.restart_required === true
      ? { tone: 'diag-warn', text: 'Restored. Restart HAVEN to apply.' }
      : { tone: 'diag-ok', text: 'Restored.' };
  } else {
    diagState.backupNote = null;
    diagState.backupError = diagBackupError(resp, 'Restore failed');
  }
  await refreshSystemDetails();
}

async function deleteBackup(id) {
  diagState.backupError = null;
  diagState.busy.add(id);
  diagRerender();
  const resp = await diagPost('/api/system/backup/delete', { id: id });
  diagState.busy.delete(id);
  const data = resp && resp.data && typeof resp.data === 'object' ? resp.data : null;
  if (!data || data.ok !== true) {
    diagState.backupError = diagBackupError(resp, 'Delete failed');
  }
  await refreshSystemDetails();
}

/* Logon-start (per-user Task Scheduler task) status + install/remove. The
   task only affects the NEXT sign-in — the running server is untouched.
   Missing keys render muted '—'; nothing here throws on a null envelope. */
function makeServiceSection() {
  const sec = makeSysSection('SERVICE');
  const svc = diagState.service;
  if (!svc || typeof svc !== 'object') {
    const row = makeCtxRow('Status', '—');
    row.lastElementChild.className = 'ctx-value muted';
    sec.appendChild(row);
    return sec;
  }

  const installed = svc.installed === true;
  const running = svc.running === true;
  const statusText = !installed
    ? 'Not installed'
    : running ? 'Installed · running' : 'Installed · starts at next logon';
  const statusRow = makeCtxRow('Status', statusText);
  statusRow.lastElementChild.className = installed && running ? 'ctx-value ok' : 'ctx-value muted';
  sec.appendChild(statusRow);

  if (typeof svc.detail === 'string' && svc.detail) {
    sec.appendChild(makeDiagNote(null, svc.detail));
  }

  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'btn';
  btn.textContent = diagState.serviceBusy
    ? 'Working…'
    : installed ? 'Remove' : 'Install — start at logon';
  btn.disabled = diagState.serviceBusy;
  btn.addEventListener('click', () => runServiceAction(installed ? 'uninstall' : 'install'));
  sec.appendChild(btn);

  if (diagState.serviceNote) {
    sec.appendChild(makeDiagNote(diagState.serviceNote.tone, diagState.serviceNote.text));
  }

  const explainer = document.createElement('p');
  explainer.className = 'diag-note';
  explainer.textContent = 'Runs HAVEN at sign-in as this user. The current session is unaffected.';
  sec.appendChild(explainer);
  return sec;
}

async function runServiceAction(action) {
  if (diagState.serviceBusy) return;
  diagState.serviceBusy = true;
  diagState.serviceNote = null;
  diagRerender();
  const resp = await diagPost('/api/system/service/' + action, {});
  diagState.serviceBusy = false;
  const data = resp && resp.data && typeof resp.data === 'object' ? resp.data : null;
  if (data && data.ok === true) {
    diagState.serviceNote = {
      tone: 'diag-ok',
      text: typeof data.detail === 'string' && data.detail ? data.detail : 'done',
    };
  } else {
    diagState.serviceNote = { tone: 'diag-warn', text: diagBackupError(resp, 'Request failed') };
  }
  await refreshSystemDetails();
}

/* ---------- provider packages (installable community providers) ---------- */
/* GET /api/setup/providers/packages lists every `haven.providers` entry
   point discovered on this machine, each with its manifest (capabilities,
   permissions, config fields) -- see haven/providers/loader.py. Installing
   one calls POST /api/setup/providers/install with whatever config fields
   the manifest declared; the household reviews permissions before that
   happens, matching the model manager's inspect-before-install shape. */

function makeProviderPackagesSection() {
  const sec = makeSysSection('PROVIDER PACKAGES');
  const packages = diagState.providerPackages;
  if (!packages) {
    sec.appendChild(makeSysUnavailable());
    return sec;
  }
  if (!packages.length) {
    const none = document.createElement('p');
    none.className = 'sys-unavailable muted';
    none.textContent = 'No provider packages installed in this Python environment.';
    sec.appendChild(none);
    return sec;
  }
  for (const row of packages) sec.appendChild(makeProviderPackageRow(row));
  return sec;
}

function providerConfigDraft(entryPointName) {
  if (!diagState.providerDrafts[entryPointName]) diagState.providerDrafts[entryPointName] = {};
  return diagState.providerDrafts[entryPointName];
}

function providerOperationalSummary(profile) {
  if (!profile || typeof profile !== 'object') return null;
  const capabilities = [
    ['discovery', 'discovery'],
    ['observation', 'observation'],
    ['read', 'read'],
    ['mutation', 'mutation'],
    ['webhook_push', 'webhook push'],
  ].filter(([key]) => profile[key] === true).map(([, label]) => label);
  const parts = capabilities.length ? [capabilities.join(', ')] : ['no declared capabilities'];
  const consequences = Array.isArray(profile.destructive_action_classes)
    ? profile.destructive_action_classes.filter((value) => typeof value === 'string' && value)
    : [];
  if (consequences.length) parts.push('outcomes: ' + consequences.join(', '));
  if (Array.isArray(profile.required_credential_scopes) && profile.required_credential_scopes.length) {
    parts.push('scopes: ' + profile.required_credential_scopes.join(', '));
  }
  return parts.join(' · ');
}

function makeProviderPackageRow(row) {
  const wrap = document.createElement('div');
  wrap.className = 'provider-pkg';

  const entryPointName = typeof row.entry_point_name === 'string' ? row.entry_point_name : '';

  if (row.error) {
    const head = document.createElement('div');
    head.className = 'ctx-row';
    const name = document.createElement('span');
    name.className = 'ctx-label';
    name.textContent = entryPointName || 'unknown package';
    head.appendChild(name);
    wrap.appendChild(head);
    wrap.appendChild(makeDiagNote('diag-warn', 'Could not load: ' + row.error));
    return wrap;
  }

  const manifest = (row.manifest && typeof row.manifest === 'object') ? row.manifest : {};
  const head = document.createElement('div');
  head.className = 'ctx-row';
  const name = document.createElement('span');
  name.className = 'ctx-label';
  name.textContent = manifest.display_name || entryPointName;
  head.appendChild(name);
  if (row.active) {
    const badge = document.createElement('span');
    badge.className = 'ctx-value ok';
    badge.textContent = 'ACTIVE';
    head.appendChild(badge);
  } else if (row.installed) {
    const badge = document.createElement('span');
    badge.className = 'ctx-value muted';
    badge.textContent = row.enabled ? 'installed' : 'disabled';
    head.appendChild(badge);
  }
  wrap.appendChild(head);

  if (manifest.description) {
    const desc = document.createElement('p');
    desc.className = 'diag-note';
    desc.textContent = manifest.description;
    wrap.appendChild(desc);
  }

  const caps = Array.isArray(manifest.capabilities) ? manifest.capabilities : [];
  if (caps.length) {
    const capsEl = document.createElement('p');
    capsEl.className = 'muted';
    capsEl.textContent = 'Capabilities: ' + caps.join(', ');
    wrap.appendChild(capsEl);
  }

  const perms = Array.isArray(manifest.permissions) ? manifest.permissions : [];
  if (perms.length) {
    const permsEl = document.createElement('p');
    permsEl.className = 'muted';
    permsEl.textContent = 'Needs: ' + perms.join('; ');
    wrap.appendChild(permsEl);
  }

  const operational = providerOperationalSummary(manifest.operational);
  if (operational) {
    const operationalEl = document.createElement('p');
    operationalEl.className = 'muted';
    operationalEl.textContent = 'Operational: ' + operational;
    wrap.appendChild(operationalEl);
  }
  if (manifest.operational && typeof manifest.operational === 'object') {
    for (const key of ['offline_behavior', 'refresh_strategy']) {
      if (typeof manifest.operational[key] !== 'string' || !manifest.operational[key]) continue;
      const detail = document.createElement('p');
      detail.className = 'diag-note';
      detail.textContent = (key === 'offline_behavior' ? 'Offline: ' : 'Refresh: ') + manifest.operational[key];
      wrap.appendChild(detail);
    }
  }

  const note = diagState.providerNotes[entryPointName];
  if (note) wrap.appendChild(makeDiagNote(note.tone, note.text));

  const busy = diagState.providerBusy.has(entryPointName) || (row.manifest && diagState.providerBusy.has(manifest.provider_id));

  if (!row.installed) {
    const fields = Array.isArray(manifest.config_fields) ? manifest.config_fields : [];
    const draft = providerConfigDraft(entryPointName);
    const form = document.createElement('div');
    form.className = 'model-form';
    for (const field of fields) {
      const input = document.createElement('input');
      input.type = field.secret ? 'password' : 'text';
      input.placeholder = field.label + (field.required ? '' : ' (optional)');
      input.autocomplete = 'off';
      input.value = draft[field.name] || '';
      input.addEventListener('input', () => { draft[field.name] = input.value; });
      form.appendChild(input);
    }
    const installBtn = document.createElement('button');
    installBtn.type = 'button';
    installBtn.textContent = busy ? 'Installing…' : 'Install';
    installBtn.disabled = busy;
    installBtn.addEventListener('click', () => installProviderPackage(entryPointName, fields, draft));
    form.appendChild(installBtn);
    wrap.appendChild(form);
  } else {
    const providerId = manifest.provider_id;
    const toggleBtn = document.createElement('button');
    toggleBtn.type = 'button';
    toggleBtn.className = 'btn btn-sm';
    toggleBtn.textContent = busy ? 'Working…' : (row.enabled ? 'Disable' : 'Enable');
    toggleBtn.disabled = busy;
    toggleBtn.addEventListener('click', () => toggleProviderPackage(entryPointName, providerId, !row.enabled));
    wrap.appendChild(toggleBtn);

    const uninstallBtn = document.createElement('button');
    uninstallBtn.type = 'button';
    uninstallBtn.className = 'btn btn-sm';
    uninstallBtn.textContent = 'Uninstall';
    uninstallBtn.disabled = busy;
    uninstallBtn.addEventListener('click', () => uninstallProviderPackage(entryPointName, providerId));
    wrap.appendChild(uninstallBtn);
  }

  return wrap;
}

async function installProviderPackage(entryPointName, fields, draft) {
  for (const field of fields) {
    if (field.required && !draft[field.name]) {
      diagState.providerNotes[entryPointName] = { tone: 'diag-warn', text: field.label + ' is required' };
      diagRerender();
      return;
    }
  }
  diagState.providerBusy.add(entryPointName);
  diagState.providerNotes[entryPointName] = null;
  diagRerender();
  const resp = await diagPost('/api/setup/providers/install', { entry_point_name: entryPointName, config: draft });
  diagState.providerBusy.delete(entryPointName);
  const data = resp && resp.data && typeof resp.data === 'object' ? resp.data : null;
  if (data && data.ok === true) {
    diagState.providerNotes[entryPointName] = { tone: 'diag-ok', text: 'Installed and activated.' };
    delete diagState.providerDrafts[entryPointName];
  } else {
    diagState.providerNotes[entryPointName] = { tone: 'diag-warn', text: diagBackupError(resp, 'Install failed') };
  }
  await refreshSystemDetails();
}

async function toggleProviderPackage(entryPointName, providerId, enabled) {
  diagState.providerBusy.add(entryPointName);
  diagRerender();
  const resp = await diagPost('/api/setup/providers/enable', { provider_id: providerId, enabled });
  diagState.providerBusy.delete(entryPointName);
  const data = resp && resp.data && typeof resp.data === 'object' ? resp.data : null;
  if (!(data && data.ok === true)) {
    diagState.providerNotes[entryPointName] = { tone: 'diag-warn', text: diagBackupError(resp, 'Request failed') };
  }
  await refreshSystemDetails();
}

async function uninstallProviderPackage(entryPointName, providerId) {
  diagState.providerBusy.add(entryPointName);
  diagRerender();
  const resp = await diagPost('/api/setup/providers/uninstall', { provider_id: providerId });
  diagState.providerBusy.delete(entryPointName);
  const data = resp && resp.data && typeof resp.data === 'object' ? resp.data : null;
  if (!(data && data.ok === true)) {
    diagState.providerNotes[entryPointName] = { tone: 'diag-warn', text: diagBackupError(resp, 'Request failed') };
  }
  await refreshSystemDetails();
}

/* ---------- models view ---------- */
/* Model-manager surface: GET /api/models for state, POST endpoints for
   mutations. Not part of the SSE demo state — refreshed only on view
   entry and after actions. Missing keys render as empty/muted. */

const MODEL_KINDS = [
  ['intelligence', 'Intelligence'],
  ['vision', 'Vision'],
  ['speech', 'Speech'],
  ['embeddings', 'Embeddings'],
  ['prediction', 'Prediction'],
  ['specialized', 'Specialized'],
];

const MODEL_LOADABLE = new Set(['ready', 'registered', 'verified']);
const MODEL_STATE_CLASS = {
  loaded: 'state-loaded',
  ready: '',
  registered: '',
  verified: '',
  hash_mismatch: 'state-amber',
  backend_missing: 'state-amber',
  load_failed: 'state-amber',
  unreachable: 'state-amber',
  incomplete: 'state-dim',
  unsupported: 'state-dim',
  license_unknown: 'state-dim',
};

/* Role assignment: six fixed roles; a model can serve a role when its
   kind/capabilities match. Defensive substring matching on capability
   names — chat by intelligence family, speech roles by capability name,
   vision by vision family. */
const ROLE_LABEL = {
  chat: 'chat',
  asr: 'asr',
  tts: 'tts',
  wake_word: 'wake',
  vad: 'vad',
  vision: 'vision',
};

const ROLE_CAP_PATTERN = {
  asr: /asr|transcrib|speech[ _-]?to[ _-]?text/i,
  tts: /tts|text[ _-]?to[ _-]?speech|synth/i,
  wake_word: /wake/i,
  vad: /\bvad\b|voice[ _-]?activity/i,
};

function modelServableRoles(model) {
  if (!model || typeof model !== 'object') return [];
  const kind = String(model.kind || '').toLowerCase();
  const caps = (Array.isArray(model.capabilities) ? model.capabilities : [])
    .map((c) => String(c).toLowerCase());
  const hay = caps.join(' ');
  const roles = [];
  if (kind === 'intelligence' || /chat|instruct|generat|completion|llm/.test(hay)) {
    roles.push('chat');
  }
  for (const role of ['asr', 'tts', 'wake_word', 'vad']) {
    const re = ROLE_CAP_PATTERN[role];
    if (re && caps.some((c) => re.test(c))) roles.push(role);
  }
  if (kind === 'vision' || /vision|image|object[ _-]?det|caption|ocr/.test(hay)) {
    roles.push('vision');
  }
  return roles;
}

/* Detail string when the model's backend is registered but unavailable;
   null when available or unknown — callers render the plain button. */
function backendMissingDetail(backend) {
  if (!backend) return null;
  const entry = modelsState.backends.find((b) => b && b.backend === backend);
  if (!entry || entry.available !== false) return null;
  return (typeof entry.detail === 'string' && entry.detail) ? entry.detail : 'runtime not available';
}

const modelsState = {
  models: [],
  roots: [],
  catalog: [],
  discovered: [],
  inspectedUrl: null,
  jobs: [],
  backends: [],    // [{backend, available, detail}] from GET /api/models
  assignments: {}, // role -> model_id | null
  readyTimers: new Map(), // job_id -> timeout dropping a `ready` job from the active list
  noteTimer: null,        // auto-hide for the "Download started" note
};

const modelPanels = {
  download: () => [els.panelDownload, els.panelErrorDownload],
  local: () => [els.panelLocal, els.panelErrorLocal],
  endpoint: () => [els.panelEndpoint, els.panelErrorEndpoint],
};

function modelBadge(text, extraClass) {
  const badge = document.createElement('span');
  badge.className = 'model-badge ' + (extraClass || '');
  badge.textContent = text;
  return badge;
}

function capsText(caps) {
  const list = Array.isArray(caps) ? caps : [];
  if (!list.length) return '';
  return list.slice(0, 4).join(', ') + (list.length > 4 ? ' +' + (list.length - 4) : '');
}

function folderName(path) {
  const parts = String(path || '').split(/[\\/]/).filter(Boolean);
  return parts.length ? parts[parts.length - 1] : (path || 'unknown');
}

function activeModelPanelError() {
  for (const key of Object.keys(modelPanels)) {
    const [panel, err] = modelPanels[key]();
    if (!panel.hidden) return err;
  }
  return null;
}

function showModelError(errEl, msg) {
  const target = errEl || activeModelPanelError();
  if (!target) return;
  target.textContent = msg;
  target.hidden = false;
}

function clearModelError(errEl) {
  const target = errEl || activeModelPanelError();
  if (!target) return;
  target.textContent = '';
  target.hidden = true;
}

function toggleModelPanel(name) {
  for (const key of Object.keys(modelPanels)) {
    const [panel] = modelPanels[key]();
    panel.hidden = key === name ? !panel.hidden : true;
  }
  for (const key of Object.keys(modelPanels)) {
    const [, err] = modelPanels[key]();
    clearModelError(err);
  }
}

function closeModelPanels() {
  for (const key of Object.keys(modelPanels)) {
    const [panel, err] = modelPanels[key]();
    panel.hidden = true;
    clearModelError(err);
  }
}

async function refreshModels() {
  try {
    const res = await fetch('/api/models');
    if (res.ok) {
      const data = await res.json();
      if (data && data.ok && Array.isArray(data.models)) {
        modelsState.models = data.models;
        modelsState.roots = Array.isArray(data.roots) ? data.roots : [];
        modelsState.catalog = Array.isArray(data.catalog) ? data.catalog : [];
        modelsState.backends = Array.isArray(data.backends) ? data.backends : [];
        modelsState.assignments =
          (data.assignments && typeof data.assignments === 'object') ? data.assignments : {};
      }
    }
  } catch {
    // Backend may not be up yet — empty/muted states render below.
  }
  renderModels();
}

/* Successful POSTs return the models+roots payload — replace local state. */
function applyModelsResponse(resp, errEl) {
  if (!resp) return false; // 404 / network — quiet no-op, per postJSON
  if (!resp.ok) {
    showModelError(errEl, typeof resp.error === 'string' ? resp.error : 'Request failed');
    return false;
  }
  if (Array.isArray(resp.models)) modelsState.models = resp.models;
  if (Array.isArray(resp.roots)) modelsState.roots = resp.roots;
  if (Array.isArray(resp.backends)) modelsState.backends = resp.backends;
  if (resp.assignments && typeof resp.assignments === 'object') {
    modelsState.assignments = resp.assignments;
  }
  renderModels();
  return true;
}

function renderModels() {
  const models = modelsState.models;
  els.modelsCount.textContent =
    models.length + (models.length === 1 ? ' model' : ' models');

  els.modelsList.textContent = '';
  if (!models.length) {
    const empty = document.createElement('p');
    empty.className = 'sys-unavailable muted';
    empty.textContent = 'No models installed.';
    els.modelsList.appendChild(empty);
  } else {
    for (const [kind, label] of MODEL_KINDS) {
      const family = models.filter((m) => m && m.kind === kind);
      if (!family.length) continue;
      const sec = makeSysSection(label.toUpperCase());
      for (const model of family) sec.appendChild(makeModelRow(model));
      els.modelsList.appendChild(sec);
    }
  }

  renderCatalog();
  renderRoots();
  renderDiscovered();
  renderRuntimes();
}

/* Runtime availability strip — quiet, informational. Missing backends key
   or an empty list simply hides the strip. */
function renderRuntimes() {
  const backends = modelsState.backends;
  els.runtimesStrip.textContent = '';
  if (!backends.length) {
    els.runtimesStrip.hidden = true;
    return;
  }
  const label = document.createElement('span');
  label.className = 'micro';
  label.textContent = 'RUNTIMES';
  els.runtimesStrip.appendChild(label);
  for (const b of backends) {
    if (!b || typeof b !== 'object') continue;
    const available = b.available === true;
    const chip = document.createElement('span');
    chip.className = 'runtime-chip ' + (available ? 'rt-ready' : 'rt-missing');
    chip.textContent = String(b.backend || 'unknown') + ' ' + (available ? 'ready' : 'missing');
    if (typeof b.detail === 'string' && b.detail) chip.title = b.detail;
    els.runtimesStrip.appendChild(chip);
  }
  els.runtimesStrip.hidden = false;
}

function makeModelRow(model) {
  const row = document.createElement('div');
  row.className = 'model-row';

  const main = document.createElement('div');
  main.className = 'model-main';

  const id = document.createElement('span');
  id.className = 'model-id';
  id.textContent = model.id || 'unknown';
  main.appendChild(id);

  const metaParts = [];
  if (model.architecture) metaParts.push(model.architecture);
  if (model.backend) metaParts.push(model.backend);
  if (metaParts.length) {
    const meta = document.createElement('span');
    meta.className = 'model-meta';
    meta.textContent = metaParts.join(' · ');
    main.appendChild(meta);
  }

  const caps = capsText(model.capabilities);
  if (caps) {
    const capsEl = document.createElement('span');
    capsEl.className = 'model-caps';
    capsEl.textContent = caps;
    main.appendChild(capsEl);
  }

  const extraParts = [];
  if (model.device) extraParts.push(model.device);
  if (model.license) extraParts.push(model.license);
  if (extraParts.length) {
    const extras = document.createElement('span');
    extras.className = 'model-extras';
    extras.textContent = extraParts.join(' · ');
    main.appendChild(extras);
  }

  const roles = modelServableRoles(model);
  if (roles.length) {
    const roleRow = document.createElement('div');
    roleRow.className = 'model-roles';
    for (const role of roles.slice(0, 3)) roleRow.appendChild(makeRoleToken(model, role));
    if (roles.length > 3) {
      const more = document.createElement('span');
      more.className = 'role-token role-more';
      more.textContent = '+' + (roles.length - 3);
      roleRow.appendChild(more);
    }
    main.appendChild(roleRow);
  }

  row.appendChild(main);

  const badges = document.createElement('div');
  badges.className = 'model-badges';
  const source = String(model.source || '').toLowerCase();
  if (source === 'local') badges.appendChild(modelBadge('LOCAL', 'src-local'));
  else if (source === 'downloaded') badges.appendChild(modelBadge('DOWNLOADED', ''));
  else if (source === 'endpoint') badges.appendChild(modelBadge('ENDPOINT', 'src-endpoint'));
  const state = String(model.state || 'unknown');
  badges.appendChild(modelBadge(state.toUpperCase(), MODEL_STATE_CLASS[state] || 'state-dim'));
  row.appendChild(badges);

  const actions = document.createElement('div');
  actions.className = 'model-actions';

  let runtimeMissing = null;
  if (state === 'loaded') {
    actions.appendChild(makeModelAction(model.id, 'unload', 'Unload'));
  } else if (MODEL_LOADABLE.has(state)) {
    runtimeMissing = backendMissingDetail(model.backend);
    const load = makeModelAction(model.id, 'load', 'Load');
    if (runtimeMissing != null) {
      load.classList.add('btn-runtime-missing');
      load.title = runtimeMissing;
    }
    actions.appendChild(load);
  }
  actions.appendChild(makeModelAction(model.id, 'remove', 'Remove'));

  const actCol = document.createElement('div');
  actCol.className = 'model-act';
  actCol.appendChild(actions);
  if (runtimeMissing != null) {
    const note = document.createElement('span');
    note.className = 'model-runtime-note micro';
    note.textContent = 'runtime missing';
    actCol.appendChild(note);
  }
  row.appendChild(actCol);
  return row;
}

/* Role token: click assigns the model to the role; clicking the ACTIVE
   token clears it (id: null). Responses flow through applyModelsResponse,
   so a successful assign re-renders and ACTIVE moves to the new model. */
function makeRoleToken(model, role) {
  const assigned = modelsState.assignments[role] === model.id;
  const token = document.createElement('button');
  token.type = 'button';
  token.className = 'role-token' + (assigned ? ' role-active' : '');
  token.textContent = ROLE_LABEL[role] || role;
  token.title = assigned ? role + ' — click to clear' : 'assign to ' + role;
  token.addEventListener('click', async () => {
    clearModelError(null);
    const resp = await postJSON('/api/models/assign', {
      role: role,
      id: assigned ? null : model.id,
    });
    applyModelsResponse(resp, null);
  });
  return token;
}

function makeModelAction(id, action, label) {
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'btn';
  btn.textContent = label;
  btn.addEventListener('click', async () => {
    clearModelError(null);
    const resp = await postJSON('/api/models/' + action, { id: id });
    applyModelsResponse(resp, null);
  });
  return btn;
}

function renderCatalog() {
  els.catalogList.textContent = '';
  const catalog = modelsState.catalog;
  if (!catalog.length) {
    const empty = document.createElement('p');
    empty.className = 'sys-unavailable muted';
    empty.textContent = 'Catalog unavailable.';
    els.catalogList.appendChild(empty);
    return;
  }
  for (const entry of catalog) {
    const row = document.createElement('div');
    row.className = 'feed-row';

    const kind = document.createElement('span');
    kind.className = 'feed-type micro';
    kind.textContent = entry.kind || '';
    row.appendChild(kind);

    const body = document.createElement('span');
    body.className = 'feed-text';
    body.textContent = entry.id || '';
    row.appendChild(body);

    const dots = document.createElement('span');
    dots.className = 'ctx-dots';
    row.appendChild(dots);

    if (entry.description) {
      const desc = document.createElement('span');
      desc.className = 'muted';
      desc.textContent = entry.description;
      row.appendChild(desc);
    }

    const hints = [];
    if (entry.size_hint_mb != null) hints.push(entry.size_hint_mb + ' MB');
    if (entry.license) hints.push(entry.license);
    if (hints.length) {
      const hint = document.createElement('span');
      hint.className = 'feed-stamp';
      hint.textContent = hints.join(' · ');
      row.appendChild(hint);
    }

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'btn';
    btn.textContent = 'Download';
    btn.addEventListener('click', async () => {
      await startModelDownload(entry.manifest_url, els.panelErrorDownload);
    });
    row.appendChild(btn);

    els.catalogList.appendChild(row);
  }
}

function renderRoots() {
  els.rootsList.textContent = '';
  if (!modelsState.roots.length) {
    const empty = document.createElement('p');
    empty.className = 'sys-unavailable muted';
    empty.textContent = 'No roots configured.';
    els.rootsList.appendChild(empty);
    return;
  }
  for (const root of modelsState.roots) {
    const row = document.createElement('div');
    row.className = 'feed-row';
    const body = document.createElement('span');
    body.className = 'feed-text';
    body.textContent = root;
    row.appendChild(body);
    els.rootsList.appendChild(row);
  }
}

function renderDiscovered() {
  els.discoveredList.textContent = '';
  const discovered = modelsState.discovered;
  if (!discovered.length) return;

  const head = document.createElement('h3');
  head.className = 'micro';
  head.textContent = 'DISCOVERED';
  els.discoveredList.appendChild(head);

  for (const cand of discovered) {
    const row = document.createElement('div');
    row.className = 'feed-row';

    const known = cand.id && cand.kind;
    const name = document.createElement('span');
    name.className = 'feed-text';
    name.textContent = known ? cand.id : folderName(cand.path);
    row.appendChild(name);

    if (known) {
      const kind = document.createElement('span');
      kind.className = 'feed-type micro';
      kind.textContent = cand.kind;
      row.appendChild(kind);
    }

    const dots = document.createElement('span');
    dots.className = 'ctx-dots';
    row.appendChild(dots);

    if (Array.isArray(cand.problems) && cand.problems.length) {
      const problems = document.createElement('span');
      problems.className = 'muted';
      problems.textContent = cand.problems.join(', ');
      row.appendChild(problems);
    }

    const state = String(cand.state || 'unknown');
    row.appendChild(modelBadge(state.toUpperCase(), MODEL_STATE_CLASS[state] || 'state-dim'));

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'btn';
    btn.textContent = 'Register';
    btn.addEventListener('click', async () => {
      clearModelError(els.panelErrorLocal);
      const resp = await postJSON('/api/models/register', { path: cand.path });
      if (!applyModelsResponse(resp, els.panelErrorLocal)) return;
      modelsState.discovered = modelsState.discovered.filter((c) => c !== cand);
      renderDiscovered();
    });
    row.appendChild(btn);

    els.discoveredList.appendChild(row);
  }
}

function renderInspection(inspection, url) {
  els.inspectionBox.textContent = '';
  els.inspectInstall.hidden = true;
  modelsState.inspectedUrl = null;

  const info = (inspection && typeof inspection === 'object') ? inspection : {};
  const box = document.createElement('div');
  box.className = 'sys-section';
  box.style.marginBottom = '0';

  const add = (label, value) => box.appendChild(makeCtxRow(label, value));
  add('Id', info.id || '—');
  add('Kind', info.kind || '—');
  add('Backend', info.backend || '—');
  add('Architecture', info.architecture || '—');
  add('Version', info.version || '—');
  add('License', info.license || '—');
  add('Languages', Array.isArray(info.languages) && info.languages.length ? info.languages.join(', ') : '—');
  add('Files', info.file_count != null ? String(info.file_count) : '—');
  add('Hash verification', info.hash_verification ? 'available' : 'not available');
  add('Remote code', info.remote_code === 'none' ? 'none' : (info.remote_code || '—'));

  els.inspectionBox.appendChild(box);
  modelsState.inspectedUrl = url;
  els.inspectInstall.hidden = false;
}

/* ---------- download jobs ---------- */
/* Job feed: SSE /api/models/events while the models view is active.
   `jobs` replaces the list; `model_job` upserts one job. `ready` jobs
   fade out of the active list after a few seconds; failed/cancelled
   stay visible in amber until the next full replace. */

const JOB_STATE_BADGE = {
  downloading: 'src-local',
  verifying: 'src-local',
  ready: 'src-local',
  queued: '',
  failed: 'state-amber',
  cancelled: 'state-amber',
};

let modelsJobSource = null; // module-scoped EventSource, null when the models view is not active

function isJobLike(j) {
  return !!j && typeof j === 'object' && typeof j.job_id === 'string';
}

function jobName(job) {
  if (job.manifest_id) return job.manifest_id;
  try {
    return new URL(job.url).host;
  } catch {
    return job.url || 'unknown';
  }
}

function clearReadyTimer(jobId) {
  const timer = modelsState.readyTimers.get(jobId);
  if (timer != null) {
    clearTimeout(timer);
    modelsState.readyTimers.delete(jobId);
  }
}

function scheduleReadyFade(job) {
  if (job.state !== 'ready') return;
  clearReadyTimer(job.job_id);
  modelsState.readyTimers.set(job.job_id, setTimeout(() => {
    modelsState.readyTimers.delete(job.job_id);
    modelsState.jobs = modelsState.jobs.filter((j) => j.job_id !== job.job_id);
    renderJobs();
  }, 5000));
}

function upsertJob(job) {
  if (!isJobLike(job)) return;
  const list = modelsState.jobs;
  const i = list.findIndex((j) => j.job_id === job.job_id);
  if (i >= 0) list[i] = job;
  else list.push(job);
  if (job.state === 'ready') scheduleReadyFade(job);
  else clearReadyTimer(job.job_id);
  // Jobs finish asynchronously — resync the installed list on terminal states.
  if (job.state === 'ready' || job.state === 'failed') refreshModels();
  renderJobs();
}

function renderJobs() {
  const jobs = modelsState.jobs;
  els.jobsSection.hidden = jobs.length === 0;
  els.jobsList.textContent = '';
  for (const job of jobs) {
    if (isJobLike(job)) els.jobsList.appendChild(makeJobRow(job));
  }
}

function makeJobRow(job) {
  const row = document.createElement('div');
  row.className = 'job-row';

  const head = document.createElement('div');
  head.className = 'job-row-head';

  const name = document.createElement('span');
  name.className = 'job-name';
  name.textContent = jobName(job);
  head.appendChild(name);

  const state = String(job.state || 'queued');
  head.appendChild(modelBadge(state.toUpperCase(), JOB_STATE_BADGE[state] || ''));

  const received = Number(job.received_bytes) || 0;
  const total = typeof job.total_bytes === 'number' && job.total_bytes > 0 ? job.total_bytes : 0;

  if (state === 'queued' || state === 'downloading' || state === 'verifying') {
    const measure = document.createElement('span');
    measure.className = 'job-bytes muted';
    if (total > 0) {
      measure.textContent = Math.min(100, (received / total) * 100).toFixed(0) + '%';
    } else {
      measure.textContent = (received / 1048576).toFixed(1) + ' MB';
    }
    head.appendChild(measure);

    const bar = document.createElement('div');
    bar.className = 'job-progress' + (total > 0 ? '' : ' indeterminate');
    const fill = document.createElement('span');
    if (total > 0) fill.style.width = Math.min(100, (received / total) * 100).toFixed(1) + '%';
    bar.appendChild(fill);
    row.appendChild(bar);
  }

  if (state === 'queued' || state === 'downloading') {
    const cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.className = 'btn';
    cancel.textContent = 'Cancel';
    cancel.addEventListener('click', async () => {
      const resp = await postJSON('/api/models/jobs/' + encodeURIComponent(job.job_id) + '/cancel', {});
      if (resp && resp.ok && isJobLike(resp.job)) upsertJob(resp.job);
      else refreshJobs();
    });
    head.appendChild(cancel);
  }

  row.appendChild(head);

  if (job.current_file) {
    const file = document.createElement('div');
    file.className = 'job-file muted';
    file.textContent = job.current_file;
    row.appendChild(file);
  }

  if (state === 'failed' && job.error) {
    const err = document.createElement('div');
    err.className = 'job-file muted';
    err.textContent = job.error;
    row.appendChild(err);
  }

  return row;
}

async function refreshJobs() {
  try {
    const res = await fetch('/api/models/jobs');
    if (!res.ok) return;
    const data = await res.json();
    if (!data || data.ok === false || !Array.isArray(data.jobs)) return;
    for (const timer of modelsState.readyTimers.values()) clearTimeout(timer);
    modelsState.readyTimers.clear();
    modelsState.jobs = data.jobs.filter(isJobLike);
    for (const job of modelsState.jobs) scheduleReadyFade(job);
    renderJobs();
  } catch {
    // Backend may not be up yet — the SSE stream will deliver state later.
  }
}

function startJobsStream() {
  stopJobsStream();
  refreshJobs(); // defensive fetch alongside the stream's initial `jobs` event
  const es = new EventSource('/api/models/events');
  modelsJobSource = es;

  es.addEventListener('jobs', (e) => {
    try {
      const data = JSON.parse(e.data);
      if (!data || data.ok === false || !Array.isArray(data.jobs)) return;
      for (const timer of modelsState.readyTimers.values()) clearTimeout(timer);
      modelsState.readyTimers.clear();
      modelsState.jobs = data.jobs.filter(isJobLike);
      for (const job of modelsState.jobs) scheduleReadyFade(job);
      renderJobs();
    } catch {
      // malformed payload — wait for the next event
    }
  });

  es.addEventListener('model_job', (e) => {
    try {
      upsertJob(JSON.parse(e.data));
    } catch {
      // malformed payload — wait for the next event
    }
  });

  // EventSource auto-reconnects; nothing to do but stay alive.
  es.addEventListener('error', () => {});
}

function stopJobsStream() {
  if (modelsJobSource) {
    modelsJobSource.close();
    modelsJobSource = null;
  }
}

/* POST /api/models/download — returns a job, not a models payload.
   On ok, a muted note confirms the start and the jobs section carries
   progress; terminal job events resync the installed list. */
async function startModelDownload(url, errEl) {
  clearModelError(errEl);
  const resp = await postJSON('/api/models/download', { url: url });
  if (!resp) return false; // 404 / network — quiet no-op, per postJSON
  if (!resp.ok) {
    showModelError(errEl, typeof resp.error === 'string' ? resp.error : 'Download failed');
    return false;
  }
  els.downloadNote.textContent = 'Download started';
  els.downloadNote.hidden = false;
  clearTimeout(modelsState.noteTimer);
  modelsState.noteTimer = setTimeout(() => {
    els.downloadNote.hidden = true;
  }, 4000);
  refreshJobs();
  return true;
}

/* ---------- plugins ----------
   A plugin never runs inside HAVEN and never receives live household
   state (docs/plugin-boundary.md). This panel only shows what the Hub's
   signed catalog says exists and lets the household opt a plugin in or
   out — GET /api/plugins never touches the network, POST
   /api/plugins/refresh does. */

const pluginsState = { plugins: [], catalogVersion: null, catalogError: null };

async function refreshPlugins({ forceCatalogFetch = false } = {}) {
  try {
    const resp = forceCatalogFetch
      ? await postJSON('/api/plugins/refresh', {})
      : await (await fetch('/api/plugins')).json();
    if (resp && resp.ok) {
      pluginsState.plugins = Array.isArray(resp.plugins) ? resp.plugins : [];
      pluginsState.catalogVersion = resp.catalog_version || null;
      pluginsState.catalogError = resp.catalog_error || null;
    }
  } catch {
    // Network hiccup — the last-known state stays on screen below.
  }
  renderPlugins();
}

function renderPlugins() {
  const plugins = pluginsState.plugins;
  els.pluginsCount.textContent = plugins.length + (plugins.length === 1 ? ' export consumer' : ' export consumers');

  if (pluginsState.catalogError) {
    els.pluginsCatalogError.textContent = 'Catalog unavailable (' + pluginsState.catalogError + '); showing the last known list.';
    els.pluginsCatalogError.hidden = false;
  } else {
    els.pluginsCatalogError.hidden = true;
  }

  els.pluginsList.textContent = '';
  if (!plugins.length) {
    const empty = document.createElement('p');
    empty.className = 'sys-unavailable muted';
    empty.textContent = 'No export consumers in the catalog yet. Try "Refresh catalog".';
    els.pluginsList.appendChild(empty);
    return;
  }
  for (const plugin of plugins) els.pluginsList.appendChild(makePluginRow(plugin));
}

function makePluginRow(plugin) {
  const row = document.createElement('div');
  row.className = 'model-row';

  const main = document.createElement('div');
  main.className = 'model-main';

  const name = document.createElement('span');
  name.className = 'model-id';
  name.textContent = plugin.display_name || plugin.plugin_id;
  main.appendChild(name);

  const meta = document.createElement('span');
  meta.className = 'model-meta';
  meta.textContent = [plugin.publisher, String(plugin.capability || '').replace(/_/g, ' ')]
    .filter(Boolean)
    .join(' · ');
  main.appendChild(meta);

  if (plugin.description) {
    const desc = document.createElement('span');
    desc.className = 'model-extras';
    desc.textContent = plugin.description;
    main.appendChild(desc);
  }

  const boundary = document.createElement('span');
  boundary.className = 'model-extras';
  boundary.textContent = 'Data boundary: ' + String(plugin.data_boundary || '').replace(/_/g, ' ');
  main.appendChild(boundary);

  row.appendChild(main);

  const badges = document.createElement('div');
  badges.className = 'model-badges';
  badges.appendChild(modelBadge(plugin.enabled ? 'ENABLED' : 'DISABLED', plugin.enabled ? 'src-local' : 'state-dim'));
  row.appendChild(badges);

  const actions = document.createElement('div');
  actions.className = 'model-actions';
  const toggleBtn = document.createElement('button');
  toggleBtn.type = 'button';
  toggleBtn.className = 'btn';
  toggleBtn.textContent = plugin.enabled ? 'Disable' : 'Enable';
  toggleBtn.addEventListener('click', async () => {
    const action = plugin.enabled ? 'disable' : 'enable';
    const resp = await postJSON('/api/plugins/' + encodeURIComponent(plugin.plugin_id) + '/' + action, {});
    if (!resp) return;
    if (!resp.ok) {
      els.pluginsCatalogError.textContent = typeof resp.error === 'string' ? resp.error : 'Request failed';
      els.pluginsCatalogError.hidden = false;
      return;
    }
    pluginsState.plugins = Array.isArray(resp.plugins) ? resp.plugins : pluginsState.plugins;
    pluginsState.catalogError = resp.catalog_error || null;
    renderPlugins();
  });
  actions.appendChild(toggleBtn);

  const actCol = document.createElement('div');
  actCol.className = 'model-act';
  actCol.appendChild(actions);
  row.appendChild(actCol);

  return row;
}

async function refreshResourceAutomations() {
  const response = await requestJSON('/api/resource-automations');
  if (response && response.httpOk === true && response.ok === true) {
    app.resourceAutomations = response;
  } else {
    app.resourceAutomations = {
      automations: [],
      scheduler: [],
      error: (response && (response.error || response.detail)) ||
        'HAVEN could not load resource automations.',
    };
  }
  renderResourceAutomations();
  return response;
}

async function refreshResourceAutomationOptions() {
  const response = await requestJSON('/api/resource-automations/options');
  if (response && response.httpOk === true && response.ok === true &&
      response.options && typeof response.options === 'object') {
    app.resourceAutomationOptions = response.options;
  } else {
    app.resourceAutomationOptions = null;
  }
  return response;
}

function renderResourceAutomations() {
  if (!els.resourceAutomationsList) return;
  const state = app.resourceAutomations;
  const rules = state && Array.isArray(state.automations) ? state.automations : [];
  const scheduler = state && Array.isArray(state.scheduler) ? state.scheduler : [];
  els.resourceAutomationsCount.textContent =
    state ? rules.length + (rules.length === 1 ? ' rule' : ' rules') : '\u2014';
  els.resourceAutomationsList.textContent = '';
  els.resourceAutomationsError.hidden = !(state && state.error);
  els.resourceAutomationsError.textContent = state && state.error ? state.error : '';
  if (!state) {
    const loading = document.createElement('div');
    loading.className = 'feed-empty muted';
    loading.textContent = 'Loading resource automations...';
    els.resourceAutomationsList.appendChild(loading);
    return;
  }
  if (!rules.length) {
    const empty = document.createElement('div');
    empty.className = 'feed-empty muted';
    empty.textContent = 'No cross-domain resource automations yet.';
    els.resourceAutomationsList.appendChild(empty);
    return;
  }
  for (const rule of rules) {
    const spec = rule && rule.spec && typeof rule.spec === 'object' ? rule.spec : {};
    const action = spec.action && typeof spec.action === 'object' ? spec.action : {};
    const trigger = spec.trigger && typeof spec.trigger === 'object' ? spec.trigger : {};
    const status = typeof rule.status === 'string' ? rule.status : 'unknown';
    const ruleId = typeof rule.rule_id === 'string' ? rule.rule_id : '';
    const operational = scheduler.find((row) => row && row.rule_id === ruleId) || {};
    const reviewRequired = operational.review_required === true;
    const reviewUnavailable = status === 'approved' && typeof operational.review_required !== 'boolean';
    const row = document.createElement('div');
    row.className = 'feed-row automation-row resource-automation-row';

    const type = document.createElement('span');
    type.className = 'feed-type micro';
    type.textContent = action.domain && action.action
      ? action.domain + '.' + action.action : 'resource action';
    row.appendChild(type);

    const badge = document.createElement('span');
    badge.className = 'auto-badge ' + (reviewRequired || reviewUnavailable ? 'proposed' : status);
    badge.textContent = reviewRequired ? 'REVIEW REQUIRED'
      : reviewUnavailable ? 'REVIEW STATUS UNAVAILABLE' : status.toUpperCase();
    row.appendChild(badge);

    const text = document.createElement('span');
    text.className = 'feed-text';
    text.textContent = spec.source_text || ruleId;
    row.appendChild(text);

    const meta = document.createElement('span');
    meta.className = 'feed-target';
    const triggerKind = trigger.kind || 'unknown trigger';
    const outcome = operational.last_outcome ? ' · last ' + operational.last_outcome : '';
    meta.textContent = reviewRequired
      ? triggerKind + ' · cannot run; revoke and create a new rule for owner approval' + outcome
      : reviewUnavailable ? triggerKind + ' · could not verify review status' + outcome
      : triggerKind + (rule.enabled === false ? ' · paused' : '') + outcome;
    row.appendChild(meta);

    const actions = document.createElement('span');
    actions.className = 'automation-actions';
    if (status === 'proposed') {
      actions.appendChild(authoringButton('Approve', async () => {
        await applyResourceAutomationResponse(await postJSONDetailed(
          '/api/resource-automations/' + encodeURIComponent(ruleId) + '/approve',
          { justification: 'owner approved resource automation from HAVEN' }
        ));
      }, 'btn-approve'));
    }
    if (status === 'approved' && !reviewRequired && !reviewUnavailable) {
      actions.appendChild(authoringButton(rule.enabled === false ? 'Enable' : 'Pause', async () => {
        await applyResourceAutomationResponse(await postJSONDetailed(
          '/api/resource-automations/' + encodeURIComponent(ruleId) + '/enable',
          {
            enabled: rule.enabled === false,
            justification: (rule.enabled === false ? 'resume' : 'pause') +
              ' resource automation from HAVEN',
          }
        ));
      }));
    }
    if (status === 'proposed' || status === 'approved') {
      actions.appendChild(authoringButton('Revoke', async () => {
        if (!window.confirm('Revoke this resource automation?')) return;
        await applyResourceAutomationResponse(await postJSONDetailed(
          '/api/resource-automations/' + encodeURIComponent(ruleId) + '/revoke',
          { justification: 'owner revoked resource automation from HAVEN' }
        ));
      }));
    }
    if (actions.childNodes.length) row.appendChild(actions);
    els.resourceAutomationsList.appendChild(row);
  }
}

async function applyResourceAutomationResponse(response) {
  if (!response || response.httpOk !== true || response.ok !== true) {
    app.resourceAutomations = {
      ...(app.resourceAutomations || { automations: [], scheduler: [] }),
      error: (response && (response.error || response.reason || response.detail)) ||
        'HAVEN could not save that resource automation change.',
    };
    renderResourceAutomations();
    return false;
  }
  await refreshResourceAutomations();
  return true;
}

/* ---------- external agents ----------
   This is the owner-facing management projection for the same REST handlers
   used by the native Settings surface.  Credentials are write-only here;
   bindings and scopes stay visible as individual grants so an owner can see
   exactly what an external subject may request. */

const EXTERNAL_AGENT_SCOPES = [
  ['world.read', 'Read current world'],
  ['knowledge.read', 'Read durable knowledge'],
  ['knowledge.correct', 'Correct knowledge'],
  ['actions.request', 'Request governed actions'],
  ['automations.propose', 'Propose automations'],
  ['automations.approve', 'Approve automations'],
  ['history.read', 'Read history'],
  ['connections.manage', 'Manage connections'],
];

const externalAgentsState = {
  connections: [],
  details: new Map(),
  audit: [],
};

function showExternalAgentsError(message) {
  if (!els.externalAgentsError) return;
  els.externalAgentsError.textContent = message || '';
  els.externalAgentsError.hidden = !message;
}

function externalAgentActionButton(label, handler, extraClass = '') {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'btn ' + extraClass;
  button.textContent = label;
  button.addEventListener('click', handler);
  return button;
}

function externalAgentScopePicker(selected = []) {
  const chosen = new Set(selected);
  const picker = document.createElement('div');
  picker.className = 'external-agent-scopes';
  for (const [value, label] of EXTERNAL_AGENT_SCOPES) {
    const item = document.createElement('label');
    item.className = 'external-agent-scope';
    const input = document.createElement('input');
    input.type = 'checkbox';
    input.value = value;
    input.dataset.scope = value;
    input.checked = chosen.has(value);
    const text = document.createElement('span');
    text.textContent = label + ' · ' + value;
    item.appendChild(input);
    item.appendChild(text);
    picker.appendChild(item);
  }
  return picker;
}

function selectedExternalAgentScopes(picker) {
  return Array.from(picker.querySelectorAll('input[data-scope]:checked'))
    .map((input) => input.dataset.scope);
}

async function refreshExternalAgents() {
  const response = await requestJSON('/api/external-agents/connections');
  if (!response || response.httpOk !== true || response.ok !== true) {
    showExternalAgentsError((response && response.error) || 'External-agent connections are unavailable.');
    renderExternalAgents();
    return;
  }
  showExternalAgentsError('');
  externalAgentsState.connections = Array.isArray(response.connections) ? response.connections : [];
  renderExternalAgents();
}

async function refreshExternalAgentAudit() {
  const response = await requestJSON('/api/external-agents/audit?limit=50');
  if (!response || response.httpOk !== true || response.ok !== true) {
    els.externalAgentsAuditStatus.textContent = (response && response.error) || 'Audit unavailable';
    return;
  }
  externalAgentsState.audit = Array.isArray(response.audit) ? response.audit : [];
  els.externalAgentsAuditStatus.textContent = externalAgentsState.audit.length + ' entries';
  els.externalAgentsAuditList.textContent = '';
  if (!externalAgentsState.audit.length) {
    const empty = document.createElement('p');
    empty.className = 'feed-empty muted';
    empty.textContent = 'No management actions recorded yet.';
    els.externalAgentsAuditList.appendChild(empty);
    return;
  }
  for (const entry of externalAgentsState.audit) {
    const row = document.createElement('div');
    row.className = 'feed-row';
    const kind = document.createElement('span');
    kind.className = 'feed-type micro';
    kind.textContent = entry.kind || 'event';
    const detail = document.createElement('span');
    detail.className = 'feed-text';
    detail.textContent = [entry.connection_id, entry.actor].filter(Boolean).join(' · ') || 'HAVEN';
    const stamp = document.createElement('span');
    stamp.className = 'feed-stamp';
    stamp.textContent = fmtDateTime(entry.occurred_at);
    row.appendChild(kind);
    row.appendChild(detail);
    row.appendChild(stamp);
    els.externalAgentsAuditList.appendChild(row);
  }
}

async function loadExternalAgentDetails(connection, detail) {
  detail.textContent = '';
  const loading = document.createElement('p');
  loading.className = 'muted';
  loading.textContent = 'Loading bindings and observed subjects…';
  detail.appendChild(loading);
  const id = encodeURIComponent(connection.connection_id);
  const [bindings, subjects] = await Promise.all([
    requestJSON('/api/external-agents/connections/' + id + '/bindings'),
    requestJSON('/api/external-agents/connections/' + id + '/observed-subjects'),
  ]);
  if (!bindings || bindings.httpOk !== true || bindings.ok !== true ||
      !subjects || subjects.httpOk !== true || subjects.ok !== true) {
    detail.textContent = '';
    const error = document.createElement('p');
    error.className = 'model-error';
    error.textContent = 'Could not load this connection’s details.';
    detail.appendChild(error);
    return;
  }
  renderExternalAgentDetails(connection, detail, {
    bindings: Array.isArray(bindings.bindings) ? bindings.bindings : [],
    subjects: Array.isArray(subjects.subjects) ? subjects.subjects : [],
  });
}

function renderExternalAgentDetails(connection, detail, data) {
  detail.textContent = '';
  const subjects = document.createElement('div');
  subjects.className = 'external-agent-detail-section';
  const subjectsTitle = document.createElement('h3');
  subjectsTitle.className = 'micro';
  subjectsTitle.textContent = 'OBSERVED SUBJECTS';
  subjects.appendChild(subjectsTitle);
  if (!data.subjects.length) {
    const empty = document.createElement('p');
    empty.className = 'muted';
    empty.textContent = 'No external subjects have been observed through this connection.';
    subjects.appendChild(empty);
  } else {
    for (const subject of data.subjects) {
      const row = document.createElement('div');
      row.className = 'external-agent-subject';
      row.textContent = (subject.subject_label || subject.subject_key || 'unknown') +
        ' · ' + (subject.subject_key || 'no stable key');
      subjects.appendChild(row);
    }
  }
  detail.appendChild(subjects);

  const bindings = document.createElement('div');
  bindings.className = 'external-agent-detail-section';
  const bindingsTitle = document.createElement('h3');
  bindingsTitle.className = 'micro';
  bindingsTitle.textContent = 'SUBJECT BINDINGS';
  bindings.appendChild(bindingsTitle);
  for (const binding of data.bindings) {
    const row = document.createElement('div');
    row.className = 'external-agent-binding';
    const info = document.createElement('div');
    info.className = 'external-agent-binding-info';
    const label = document.createElement('span');
    label.className = 'model-id';
    label.textContent = binding.subject_label || binding.subject_key;
    const meta = document.createElement('span');
    meta.className = 'model-meta';
    meta.textContent = (binding.principal_id || 'unknown person') + ' · ' +
      (Array.isArray(binding.scopes) && binding.scopes.length ? binding.scopes.join(', ') : 'no scopes');
    info.appendChild(label);
    info.appendChild(meta);
    row.appendChild(info);
    if (!binding.revoked_at) {
      row.appendChild(externalAgentActionButton('Revoke', async () => {
        if (!window.confirm('Revoke this external subject binding?')) return;
        const response = await postJSONDetailed(
          '/api/external-agents/bindings/' + encodeURIComponent(binding.binding_id) + '/revoke', {});
        if (response.httpOk !== true || response.ok !== true) {
          showExternalAgentsError(response.error || 'Could not revoke the binding.');
          return;
        }
        await loadExternalAgentDetails(connection, detail);
        await refreshExternalAgentAudit();
      }));
    }
    bindings.appendChild(row);
  }
  if (!data.bindings.length) {
    const empty = document.createElement('p');
    empty.className = 'muted';
    empty.textContent = 'No subjects are bound to a HAVEN person.';
    bindings.appendChild(empty);
  }
  detail.appendChild(bindings);

  const people = Array.isArray(app.peopleDirectory) ? app.peopleDirectory : [];
  const form = document.createElement('form');
  form.className = 'external-agent-binding-form';
  const subjectKey = document.createElement('input');
  subjectKey.required = true;
  subjectKey.placeholder = 'stable subject key';
  subjectKey.autocomplete = 'off';
  const subjectLabel = document.createElement('input');
  subjectLabel.required = true;
  subjectLabel.placeholder = 'subject label';
  subjectLabel.autocomplete = 'off';
  const principal = document.createElement('select');
  principal.required = true;
  principal.setAttribute('aria-label', 'HAVEN person');
  for (const person of people) {
    const option = document.createElement('option');
    option.value = person.person_id || '';
    option.textContent = person.name || person.person_id || 'unknown person';
    principal.appendChild(option);
  }
  const scopes = externalAgentScopePicker();
  const submit = document.createElement('button');
  submit.type = 'submit';
  submit.textContent = 'Bind subject';
  form.appendChild(subjectKey);
  form.appendChild(subjectLabel);
  form.appendChild(principal);
  form.appendChild(scopes);
  form.appendChild(submit);
  if (!people.length) {
    const note = document.createElement('p');
    note.className = 'model-note';
    note.textContent = 'Declare a household person before creating a binding.';
    form.appendChild(note);
    submit.disabled = true;
  }
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const response = await postJSONDetailed(
      '/api/external-agents/connections/' + encodeURIComponent(connection.connection_id) + '/bindings', {
        subject_key: subjectKey.value.trim(),
        subject_label: subjectLabel.value.trim(),
        principal_id: principal.value,
        scopes: selectedExternalAgentScopes(scopes),
      });
    if (response.httpOk !== true || response.ok !== true) {
      showExternalAgentsError(response.error || 'Could not create the subject binding.');
      return;
    }
    showExternalAgentsError('');
    await loadExternalAgentDetails(connection, detail);
    await refreshExternalAgentAudit();
  });
  detail.appendChild(form);
}

function renderExternalAgents() {
  const connections = externalAgentsState.connections;
  els.externalAgentsCount.textContent = connections.length +
    (connections.length === 1 ? ' connection' : ' connections');
  els.externalAgentsList.textContent = '';
  if (!connections.length) {
    const empty = document.createElement('p');
    empty.className = 'feed-empty muted';
    empty.textContent = 'No external-agent connections configured.';
    els.externalAgentsList.appendChild(empty);
    return;
  }
  for (const connection of connections) {
    const card = document.createElement('article');
    card.className = 'external-agent-card';
    const head = document.createElement('div');
    head.className = 'external-agent-head';
    const main = document.createElement('div');
    main.className = 'model-main';
    const name = document.createElement('span');
    name.className = 'model-id';
    name.textContent = connection.display_name || connection.connection_id;
    const meta = document.createElement('span');
    meta.className = 'model-meta';
    meta.textContent = String(connection.provider || 'unknown').replace(/_/g, ' ') +
      ' · created ' + fmtDateTime(connection.created_at);
    main.appendChild(name);
    main.appendChild(meta);
    if (Array.isArray(connection.unbound_scopes) && connection.unbound_scopes.length) {
      const unbound = document.createElement('span');
      unbound.className = 'model-extras';
      unbound.textContent = 'Unbound read scopes: ' + connection.unbound_scopes.join(', ');
      main.appendChild(unbound);
    }
    head.appendChild(main);
    const badges = document.createElement('div');
    badges.className = 'model-badges';
    const status = connection.revoked_at ? 'REVOKED' : (connection.active ? 'ACTIVE' : 'DISABLED');
    badges.appendChild(modelBadge(status, connection.revoked_at ? 'state-danger' : (connection.active ? 'src-local' : 'state-dim')));
    head.appendChild(badges);
    card.appendChild(head);

    const actions = document.createElement('div');
    actions.className = 'external-agent-actions';
    if (!connection.revoked_at) {
      actions.appendChild(externalAgentActionButton(connection.enabled ? 'Disable' : 'Enable', async () => {
        const response = await postJSONDetailed(
          '/api/external-agents/connections/' + encodeURIComponent(connection.connection_id) + '/enable',
          { enabled: !connection.enabled });
        if (response.httpOk !== true || response.ok !== true) {
          showExternalAgentsError(response.error || 'Could not update the connection.');
          return;
        }
        await refreshExternalAgents();
        await refreshExternalAgentAudit();
      }));
      actions.appendChild(externalAgentActionButton('Revoke', async () => {
        if (!window.confirm('Revoke this external-agent connection and its future requests?')) return;
        const response = await postJSONDetailed(
          '/api/external-agents/connections/' + encodeURIComponent(connection.connection_id) + '/revoke', {});
        if (response.httpOk !== true || response.ok !== true) {
          showExternalAgentsError(response.error || 'Could not revoke the connection.');
          return;
        }
        await refreshExternalAgents();
        await refreshExternalAgentAudit();
      }, 'btn-danger'));
    }
    const detail = document.createElement('div');
    detail.className = 'external-agent-detail';
    detail.hidden = true;
    const manage = externalAgentActionButton('Manage bindings', async () => {
      detail.hidden = !detail.hidden;
      if (!detail.hidden) await loadExternalAgentDetails(connection, detail);
    });
    actions.appendChild(manage);
    card.appendChild(actions);
    card.appendChild(detail);
    els.externalAgentsList.appendChild(card);
  }
}

/* ---------- appearance mode (System / Light / Dark) ----------
   The segmented control in the topbar pins a mode; "System" follows the OS
   through matchMedia. Persistence is shared with the native shell through
   /api/latch/appearance, which reads and rewrites the same settings file
   the native ThemeService owns (HAVEN_LATCH_SETTINGS_PATH overrides it for
   isolated tests): the chosen mode is persisted, and theme/density/motion
   are carried over semantically - the file is JSON, not preserved
   byte-for-byte. There is deliberately no browser-side theme store: one
   settings file is the single owner of appearance across native and
   WebUI. */

const appearanceState = {
  mode: 'system', // system | light | dark
  media: window.matchMedia ? window.matchMedia('(prefers-color-scheme: light)') : null,
};

function applyAppearanceMode(mode) {
  const resolved = mode === 'system'
    ? (appearanceState.media && appearanceState.media.matches ? 'light' : 'dark')
    : mode;
  document.documentElement.dataset.appearance = resolved;
  if (els.themeSegmented) {
    for (const button of els.themeSegmented.querySelectorAll('[data-appearance-mode]')) {
      button.setAttribute('aria-checked', button.dataset.appearanceMode === mode ? 'true' : 'false');
    }
  }
}

async function setAppearanceMode(mode, { persist = true } = {}) {
  if (!['system', 'light', 'dark'].includes(mode)) return;
  appearanceState.mode = mode;
  applyAppearanceMode(mode);
  if (!persist || !els.themeSegmented) return;
  const resp = await requestJSON('/api/latch/appearance', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mode: mode }),
  });
  // Honest persistence: when the shared appearance service cannot persist,
  // the chosen mode still applies for this session and the control says so.
  els.themeSegmented.dataset.persisted = resp.httpOk ? 'true' : 'false';
  els.themeSegmented.title = resp.httpOk
    ? ''
    : 'Appearance applies for this session; the shared appearance service is unavailable.';
}

async function loadAppearance() {
  const resp = await requestJSON('/api/latch/appearance');
  const mode = resp && resp.httpOk && typeof resp.mode === 'string' ? resp.mode : 'system';
  appearanceState.mode = ['system', 'light', 'dark'].includes(mode) ? mode : 'system';
  applyAppearanceMode(appearanceState.mode);
}

if (appearanceState.media && appearanceState.media.addEventListener) {
  // System mode re-resolves live when the OS flips its preference.
  appearanceState.media.addEventListener('change', () => {
    if (appearanceState.mode === 'system') applyAppearanceMode('system');
  });
}

/* ---------- latch hasp mark ----------
   One shared vector asset (latch-hasp.svg) serves the full heading mark and
   the simplified navigation mark, injected inline so it themes from the
   shell's CSS tokens. A failed fetch degrades to the text label only. */

async function injectLatchHasp() {
  let text = null;
  try {
    const res = await fetch('/latch-hasp.svg');
    if (res.ok) text = await res.text();
  } catch {
    text = null;
  }
  if (!text) return;
  const template = document.createElement('template');
  template.innerHTML = text.trim();
  const source = template.content.querySelector('svg');
  if (!source) return;
  // One shared style for the whole document, kept out of the injected marks
  // so its text never leaks into links' accessible names.
  const sharedStyle = source.querySelector('style');
  if (sharedStyle && !document.getElementById('latch-hasp-style')) {
    sharedStyle.id = 'latch-hasp-style';
    document.head.appendChild(sharedStyle);
  }
  for (const host of document.querySelectorAll('[data-latch-hasp]')) {
    const svg = source.cloneNode(true);
    const cloneStyle = svg.querySelector('style');
    if (cloneStyle) cloneStyle.remove();
    svg.setAttribute('aria-hidden', 'true');
    svg.removeAttribute('role');
    svg.removeAttribute('aria-label');
    if (host.dataset.latchHasp === 'simplified') svg.classList.add('simplified');
    host.textContent = '';
    host.appendChild(svg);
  }
}

/* ---------- latch view: read + propose only ----------
   Authority boundary: this page renders Latch API records and can propose a
   cancellation plan. It has no authorization, execution or verification
   path at all - authorization is handed off to Latch's own desktop action
   flow through the /api/latch/handoff deep link (?plan_id=), and only when
   Latch's own UI is actually served. Plan states stay distinct end to end
   and transport success (needs_verification) is never shown as complete.
   Every row comes from the /api/latch adapter routes - nothing is
   fabricated and no dates are computed; Latch's fields render verbatim. */

const latchState = {
  tab: 'ledger', // ledger | access | proposals
  records: new Map(), // "com:<id>" | "acc:<id>" | "prop:<id>" | "act:<id>" -> record
  evidence: new Map(), // evidence id -> record Latch served (immutable)
  evidenceUnavailable: new Set(), // evidence ids Latch could not serve
  lastGoodAt: null,
  loaded: false,
  refreshSeq: 0, // refresh-race token: only the latest refresh renders
  detailsSeq: 0, // details-selection race token: fast re-selects never cross-paint
  planInFlight: false, // repeated-click guard for the proposal button
  handoffAvailable: null, // null unknown | true | false (service-level probe)
  config: null, // { base_url, demo }
  selectedKey: null,
};

/* -- projection: pure shaping of Latch's real wire records (never
   fabricated; renewal/cancel-by instants pass through verbatim) -- */

function latchItems(root) {
  if (Array.isArray(root)) return root;
  if (!root || typeof root !== 'object') return [];
  if (Array.isArray(root.items)) return root.items;
  for (const key of ['commitments', 'access', 'grants', 'proposals', 'plans', 'actions']) {
    if (Array.isArray(root[key])) return root[key];
  }
  return [];
}

function latchTryString(obj, prop) {
  const value = obj && typeof obj === 'object' ? obj[prop] : null;
  return typeof value === 'string' ? value : null;
}

function latchSentence(value) {
  return value ? value.charAt(0).toUpperCase() + value.slice(1) : value;
}

function latchNormalizeState(value) {
  let text = value.replace(/_/g, ' ').trim();
  if (text.length > 1 && text === text.toUpperCase()) text = text.toLowerCase();
  return latchSentence(text);
}

function latchFormatCost(commitment) {
  const economics = commitment && commitment.economics;
  if (economics && typeof economics === 'object') {
    const amount = economics.amount_minor;
    if (typeof amount !== 'number') return null;
    const currency = latchTryString(economics, 'currency') || '';
    const cadence = latchTryString(economics, 'cadence');
    const cost = (amount / 100).toFixed(2) + (currency ? ' ' + currency : '');
    return cadence ? cost + ' · ' + cadence : cost;
  }
  return latchTryString(commitment, 'cost') || latchTryString(commitment, 'price');
}

function latchFormatConfidence(commitment) {
  const confidence = commitment && commitment.confidence;
  const raw = confidence && typeof confidence === 'object'
    ? latchTryString(confidence, 'overall')
    : latchTryString(commitment, 'confidence_state');
  return raw ? latchNormalizeState(raw) : 'Unknown';
}

function latchEvidenceIds(record) {
  const ids = [];
  const evidence = record ? record.evidence : null;
  if (Array.isArray(evidence)) {
    for (const entry of evidence) {
      const id = typeof entry === 'string' ? entry
        : entry && typeof entry === 'object' ? latchTryString(entry, 'evidence_id') : null;
      if (id && id.trim()) ids.push(id);
    }
  } else if (typeof evidence === 'string') {
    ids.push(evidence);
  }
  return ids;
}

function latchLedgerRow(commitment) {
  const facts = commitment && commitment.facts;
  const factsEvidence = [];
  if (facts && typeof facts === 'object' && !Array.isArray(facts)) {
    for (const predicate of Object.keys(facts)) {
      const fact = facts[predicate];
      if (fact && typeof fact === 'object') {
        const id = latchTryString(fact, 'evidence_id');
        if (id) factsEvidence.push(id);
      }
    }
  }
  const evidence = latchEvidenceIds(commitment);
  const temporal = commitment && commitment.temporal;
  return {
    id: latchTryString(commitment, 'id') || '',
    provider: latchTryString(commitment, 'provider') || latchTryString(commitment, 'subject'),
    cost: latchFormatCost(commitment),
    // Latch-computed instants, passed through verbatim - never recomputed here.
    renewalAt: temporal && typeof temporal === 'object' ? latchTryString(temporal, 'renewal_at') : null,
    cancelBefore: temporal && typeof temporal === 'object' ? latchTryString(temporal, 'cancel_before') : null,
    confidence: latchFormatConfidence(commitment),
    // Facts can cite the same evidence under several predicates; merge
    // without duplicating.
    evidenceIds: evidence.length > 0
      ? evidence
      : factsEvidence.filter((id, index) => factsEvidence.indexOf(id) === index),
  };
}

function latchEntityLabel(entity) {
  if (typeof entity === 'string') return entity.trim() ? entity : null;
  if (!entity || typeof entity !== 'object') return null;
  for (const key of ['display_name', 'name', 'label', 'email', 'address', 'id']) {
    const value = latchTryString(entity, key);
    if (value) return value;
  }
  return null;
}

function latchAccessRow(grant) {
  return {
    id: latchTryString(grant, 'id') || latchTryString(grant, 'grant_id') || '',
    grantee: latchEntityLabel(grant && grant.grantee) || 'unknown grantee',
    resource: latchEntityLabel(grant && grant.resource) || 'unknown resource',
    stale: Boolean(grant && grant.stale),
    staleReason: grant && grant.stale ? latchTryString(grant, 'stale_reason') : null,
    sourceConnector: latchTryString(grant, 'source_connector'),
    sourceObjectId: latchTryString(grant, 'source_object_id'),
    updatedAt: latchTryString(grant, 'updated_at'),
  };
}

function latchCollectTargetIds(target, ids) {
  if (typeof target === 'string') {
    if (target.trim() && !ids.includes(target)) ids.push(target);
    return;
  }
  if (!target || typeof target !== 'object') return;
  for (const key of ['access_grant_id', 'commitment_id', 'id', 'target_id']) {
    const id = latchTryString(target, key);
    if (id && !ids.includes(id)) ids.push(id);
  }
}

function latchProposalRow(proposal) {
  const targets = [];
  if (proposal && proposal.target) latchCollectTargetIds(proposal.target, targets);
  for (const key of ['target_id', 'commitment_id', 'access_grant_id']) {
    const id = latchTryString(proposal, key);
    if (id && !targets.includes(id)) targets.push(id);
  }
  const evidence = [];
  if (Array.isArray(proposal && proposal.evidence)) {
    for (const entry of proposal.evidence) {
      if (entry && typeof entry === 'object') {
        evidence.push({
          source: latchTryString(entry, 'source'),
          description: latchTryString(entry, 'description'),
          evidenceId: latchTryString(entry, 'evidence_id'),
          acquiredAt: latchTryString(entry, 'acquired_at'),
          freshness: latchTryString(entry, 'freshness'),
        });
      }
    }
  }
  return {
    id: latchTryString(proposal, 'id') || latchTryString(proposal, 'proposal_id') || '',
    scheduleId: latchTryString(proposal, 'schedule_id'),
    kind: latchTryString(proposal, 'kind'),
    status: latchTryString(proposal, 'status'),
    createdAt: latchTryString(proposal, 'created_at'),
    reason: latchTryString(proposal, 'reason'),
    targetIds: targets,
    evidence: evidence,
  };
}

/* Plan states stay distinct end to end: only succeeded/verified is complete
   and needs_verification (transport success) is explicitly not. */
function latchActionPresentation(raw) {
  switch (raw) {
    case 'proposed': return { label: 'Proposed', complete: false, state: 'proposed' };
    case 'authorized': return { label: 'Authorized', complete: false, state: 'authorized' };
    case 'executed': return { label: 'Executed', complete: false, state: 'executed' };
    case 'needs_verification':
      return { label: 'Executed — awaiting verification', complete: false, state: 'awaiting' };
    case 'succeeded':
    case 'verified': return { label: 'Verified', complete: true, state: 'verified' };
    case 'failed': return { label: 'Failed', complete: false, state: 'failed' };
    default: return { label: raw ? latchSentence(raw) : 'Unknown', complete: false, state: 'unknown' };
  }
}

function latchStageStates(done, current) {
  return ['Proposed', 'Authorized', 'Executed', 'Verified'].map((name, index) => ({
    name,
    state: index < done && index !== current ? 'done' : index === current ? 'current' : 'pending',
  }));
}

/* The four lifecycle stages as a progress display, derived purely from
   Latch's status: needs_verification parks on Executed with Verified still
   pending - never shown as complete. */
function latchActionStages(status) {
  switch (status) {
    case 'authorized': return latchStageStates(1, 1);
    case 'executed':
    case 'needs_verification': return latchStageStates(2, 2);
    case 'succeeded':
    case 'verified': return latchStageStates(4, -1);
    case 'failed':
      return [
        { name: 'Proposed', state: 'done' },
        { name: 'Authorized', state: 'done' },
        { name: 'Executed', state: 'done' },
        { name: 'Verified', state: 'failed' },
      ];
    default: return latchStageStates(0, 0);
  }
}

/* -- small DOM helpers -- */

function latchEl(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

function latchShortId(id) { return id.length <= 16 ? id : id.slice(0, 13) + '…'; }

function latchChip(text, kind) {
  return latchEl('span', 'latch-chip latch-chip-' + kind, text);
}

function latchStatusChip(presentation) {
  const kind = {
    proposed: 'accent',
    authorized: 'violet',
    executed: 'accent',
    awaiting: 'warning',
    verified: 'success',
    failed: 'danger',
  }[presentation.state] || 'neutral';
  return latchChip(presentation.label, kind);
}

/* -- refresh and honest state surfaces -- */

function latchStartupGuidance() {
  return "Start Latch's daemon from the Latch repository: "
    + './build/bin/latchd --socket /tmp/latchd.sock --db ~/.latch/latch.db '
    + '--http-port 8787 --web-root apps/desktop '
    + '(on Windows, build\\bin\\latchd.exe with equivalent paths). The --web-root apps/desktop '
    + "argument is what serves Latch's own desktop UI - the only place actions get authorized. "
    + 'You can point HAVEN at another loopback address with HAVEN_LATCH_BASE_URL.';
}

function showLatchAdapterUnavailable() {
  els.latchDisconnectedText.textContent =
    "HAVEN's Latch adapter routes (/api/latch) are not being served, so this page cannot read "
    + 'or propose anything yet. Start HAVEN with the Latch adapter enabled, then retry. '
    + latchStartupGuidance();
  showLatchDisconnectedCommon();
}

function showLatchDisconnected(detail) {
  const base = (latchState.config && latchState.config.base_url) || 'http://127.0.0.1:8787';
  els.latchDisconnectedText.textContent =
    "HAVEN can't reach Latch at " + base + '. ' + latchStartupGuidance();
  if (detail) els.latchDisconnectedText.textContent += ' (' + detail + ')';
  showLatchDisconnectedCommon();
}

function showLatchDisconnectedCommon() {
  els.latchLoading.hidden = true;
  els.latchDisconnected.hidden = false;
  if (latchState.records.size > 0 && latchState.lastGoodAt) {
    // Disconnected with last-good data: keep it visible, say so.
    els.latchStaleBanner.textContent = 'Disconnected - showing last successful data from '
      + fmtClock(latchState.lastGoodAt) + '.';
    els.latchStaleBanner.hidden = false;
    renderLatch();
  } else {
    latchState.records.clear();
    latchState.selectedKey = null;
    renderLatch();
    els.latchEmpty.hidden = true;
    renderLatchDetailsBase(null);
  }
  els.latchStatus.textContent = 'Disconnected from Latch.';
}

function showLatchRefreshError(message) {
  els.latchLoading.hidden = true;
  els.latchError.textContent = 'Could not refresh Latch data: ' + message;
  els.latchError.hidden = false;
  if (latchState.records.size > 0 && latchState.lastGoodAt) {
    // Last-good rule: a failed refresh never blanks good data; it is
    // labeled stale instead.
    els.latchStaleBanner.textContent = 'Showing last successful data from '
      + fmtClock(latchState.lastGoodAt) + ' - this refresh failed: ' + message;
    els.latchStaleBanner.hidden = false;
    renderLatch();
  } else {
    els.latchEmpty.textContent = 'Latch data is unavailable right now.';
    els.latchEmpty.hidden = false;
  }
}

async function refreshLatch({ silent = false } = {}) {
  // Every refresh claims a fresh token; any response that arrives after a
  // newer refresh started is discarded untouched.
  const token = ++latchState.refreshSeq;
  els.latchError.hidden = true;
  if (!silent) {
    els.latchLoading.hidden = false;
    els.latchDisconnected.hidden = true;
  }
  try {
    const config = await requestJSON('/api/latch/config');
    if (token !== latchState.refreshSeq) return;
    if (!config.httpOk) {
      showLatchAdapterUnavailable();
      return;
    }
    latchState.config = config;
    els.latchBaseUrl.textContent = config.base_url || '';
    // IsDemoMode only labels synthetic demo data; the rows still come from
    // Latch, never from here.
    els.latchDemoChip.hidden = !config.demo;
    const [commitments, access, proposals, actions] = await Promise.all([
      requestJSON('/api/latch/commitments'),
      requestJSON('/api/latch/access?stale_only=1'),
      requestJSON('/api/latch/schedules/proposals'),
      requestJSON('/api/latch/actions'),
    ]);
    if (token !== latchState.refreshSeq) return;
    const failed = [commitments, access, proposals, actions].find((resp) => !resp.httpOk);
    if (failed) {
      showLatchDisconnected(failed.error || ('Latch returned HTTP ' + failed.status + '.'));
      return;
    }
    adoptLatchSnapshot(commitments, access, proposals, actions);
    latchState.lastGoodAt = new Date();
    els.latchStaleBanner.hidden = true;
    els.latchDisconnected.hidden = true;
    renderLatch();
    enrichLatchEvidence(token);
  } finally {
    if (token === latchState.refreshSeq) els.latchLoading.hidden = true;
  }
}

function adoptLatchSnapshot(commitments, access, proposals, actions) {
  latchState.records.clear();
  for (const commitment of latchItems(commitments)) {
    const id = latchTryString(commitment, 'id');
    if (id) latchState.records.set('com:' + id, commitment);
  }
  for (const grant of latchItems(access)) {
    const id = latchTryString(grant, 'id') || latchTryString(grant, 'grant_id');
    if (id) latchState.records.set('acc:' + id, grant);
  }
  for (const proposal of latchItems(proposals)) {
    const row = latchProposalRow(proposal);
    const id = row.id || (row.scheduleId ? row.scheduleId + ':' + String(latchTryString(proposal, 'target_key') || 'target') : null);
    if (id) latchState.records.set('prop:' + id, proposal);
  }
  for (const action of latchItems(actions)) {
    const id = latchTryString(action, 'plan_id') || latchTryString(action, 'id');
    if (id) latchState.records.set('act:' + id, action);
  }
}

async function loadLatch() {
  await refreshLatch({ silent: latchState.loaded });
  latchState.loaded = true;
}

/* -- evidence metadata for the ledger's source-observation column --------
   Best-effort and non-blocking: rows say "unavailable" honestly when Latch
   can't serve a record, "loading…" while a fetch is pending, and never
   fabricate an observation. */

function latchSourceObservation(row) {
  for (const id of row.evidenceIds) {
    const evidence = latchState.evidence.get(id);
    if (evidence) {
      const connector = latchTryString(evidence, 'source_connector') || 'unknown connector';
      const acquiredAt = latchTryString(evidence, 'acquired_at');
      return acquiredAt ? connector + ' · ' + acquiredAt : connector;
    }
  }
  if (row.evidenceIds.length === 0) return '—';
  return row.evidenceIds.every((id) => latchState.evidenceUnavailable.has(id))
    ? 'unavailable'
    : 'loading…';
}

async function enrichLatchEvidence(token) {
  const ids = [];
  for (const [key, record] of latchState.records) {
    if (!key.startsWith('com:')) continue;
    for (const id of latchLedgerRow(record).evidenceIds) {
      if (!latchState.evidence.has(id)
        && !latchState.evidenceUnavailable.has(id)
        && !ids.includes(id)) {
        ids.push(id);
      }
    }
  }
  for (const id of ids.slice(0, 25)) {
    const resp = await requestJSON('/api/latch/evidence/' + encodeURIComponent(id));
    if (resp.httpOk && resp.id) latchState.evidence.set(id, resp);
    else latchState.evidenceUnavailable.add(id);
    if (token !== latchState.refreshSeq) return;
  }
  if (ids.length > 0 && token === latchState.refreshSeq && app.view === 'latch') {
    const selected = latchState.selectedKey;
    renderLatch();
    if (selected && latchState.records.has(selected)) selectLatchRow(selected, { scroll: false });
  }
}

/* -- tabs ---------------------------------------------------------------- */

function styleLatchTabs() {
  for (const tab of els.latchTabs) {
    const selected = tab.dataset.latchTab === latchState.tab;
    tab.setAttribute('aria-selected', selected ? 'true' : 'false');
    tab.tabIndex = selected ? 0 : -1;
  }
}

function selectLatchTab(tab) {
  latchState.tab = tab;
  styleLatchTabs();
  renderLatch();
  const selected = latchState.selectedKey;
  if (selected && latchState.records.has(selected)) renderLatchDetails(selected);
}

/* -- list rendering -------------------------------------------------------- */

function latchCell(text, strong) {
  return latchEl('span', 'latch-cell' + (strong ? ' latch-cell-strong' : ''), text || '—');
}

function latchProposalTargets(id) {
  for (const [key, record] of latchState.records) {
    if (!key.startsWith('prop:')) continue;
    if (latchProposalRow(record).targetIds.includes(id)) return true;
  }
  return false;
}

function buildLedgerRow(record) {
  const row = latchLedgerRow(record);
  if (!row.id) return null;
  const node = latchEl('div', 'latch-row-ledger');
  node.appendChild(latchCell(row.provider || row.id, true));
  node.appendChild(latchCell(row.cost));
  node.appendChild(latchCell(row.renewalAt));
  node.appendChild(latchCell(row.cancelBefore));
  node.appendChild(latchCell(latchSourceObservation(row)));
  node.appendChild(latchCell(row.confidence));
  node.setAttribute('aria-label', 'Commitment ' + (row.provider || row.id));
  return node;
}

function buildAccessRow(record) {
  const row = latchAccessRow(record);
  if (!row.id) return null;
  const node = latchEl('div', 'latch-row-stack');
  const headline = latchEl('div', 'latch-row-head');
  headline.appendChild(latchEl('span', 'latch-row-title', row.grantee + ' → ' + row.resource));
  if (row.stale) headline.appendChild(latchChip('Needs review', 'warning'));
  if (latchProposalTargets(row.id)) headline.appendChild(latchChip('Review proposed', 'violet'));
  const meta = [];
  if (row.staleReason) meta.push(row.staleReason);
  if (row.sourceConnector) {
    meta.push(row.sourceObjectId ? row.sourceConnector + ' · ' + row.sourceObjectId : row.sourceConnector);
  }
  if (row.updatedAt) meta.push('observed ' + row.updatedAt);
  node.appendChild(headline);
  node.appendChild(latchEl('div', 'latch-row-meta',
    meta.length > 0 ? meta.join(' · ') : 'No staleness metadata reported by Latch.'));
  node.setAttribute('aria-label', 'Access grant ' + row.grantee + ' to ' + row.resource);
  return node;
}

function buildProposalRow(record) {
  const row = latchProposalRow(record);
  if (!row.id) return null;
  const node = latchEl('div', 'latch-row-stack');
  const headline = latchEl('div', 'latch-row-head');
  headline.appendChild(latchEl('span', 'latch-row-title',
    row.kind ? latchSentence(row.kind.replace(/_/g, ' ')) : 'review'));
  if (row.status) headline.appendChild(latchChip(latchSentence(row.status), 'accent'));
  const meta = [];
  if (row.scheduleId) meta.push('schedule ' + latchShortId(row.scheduleId));
  for (const target of row.targetIds.slice(0, 3)) meta.push('target ' + latchShortId(target));
  if (row.evidence.length > 0) meta.push(row.evidence.length + ' evidence');
  if (row.createdAt) meta.push(row.createdAt);
  node.appendChild(headline);
  node.appendChild(latchEl('div', 'latch-row-meta', meta.join(' · ')));
  node.setAttribute('aria-label', 'Review proposal ' + (row.kind || row.id));
  return node;
}

function buildActionRow(record) {
  const status = latchActionPresentation(latchTryString(record, 'status'));
  const planId = latchTryString(record, 'plan_id') || latchTryString(record, 'id') || '';
  const node = latchEl('div', 'latch-row-stack');
  const headline = latchEl('div', 'latch-row-head');
  headline.appendChild(latchEl('span', 'latch-row-title',
    latchTryString(record, 'operation') || 'action plan'));
  headline.appendChild(latchStatusChip(status));
  const meta = [latchShortId(planId)];
  if (latchTryString(record, 'commitment_id')) {
    meta.push('commitment ' + latchShortId(latchTryString(record, 'commitment_id')));
  }
  if (latchTryString(record, 'authority_class')) {
    meta.push(latchSentence(latchTryString(record, 'authority_class').replace(/_/g, ' ')));
  }
  if (!status.complete && status.state !== 'failed') {
    meta.push(status.state === 'awaiting'
      ? 'transport succeeded; verification pending - not complete'
      : 'not complete');
  }
  node.appendChild(headline);
  node.appendChild(latchEl('div', 'latch-row-meta', meta.join(' · ')));
  node.setAttribute('aria-label', 'Action plan ' + (latchTryString(record, 'operation') || planId)
    + ', ' + status.label);
  return node;
}

function buildLatchRow(key, record) {
  if (key.startsWith('com:')) return buildLedgerRow(record);
  if (key.startsWith('acc:')) return buildAccessRow(record);
  if (key.startsWith('prop:')) return buildProposalRow(record);
  return buildActionRow(record);
}

function renderLatch() {
  styleLatchTabs();
  renderLatchList();
  const counts = { com: 0, acc: 0, prop: 0, act: 0 };
  for (const key of latchState.records.keys()) {
    const prefix = key.split(':', 1)[0];
    if (prefix in counts) counts[prefix] += 1;
  }
  const updated = latchState.lastGoodAt
    ? 'Updated ' + fmtClock(latchState.lastGoodAt)
    : 'Not refreshed yet';
  els.latchStatus.textContent = updated
    + ' · ' + counts.com + ' ledger'
    + ' · ' + counts.acc + ' access'
    + ' · ' + counts.prop + ' proposals'
    + ' · ' + counts.act + ' action plans';
}

function renderLatchList() {
  els.latchLedgerColumns.hidden = latchState.tab !== 'ledger';
  els.latchList.textContent = '';
  if (latchState.selectedKey && !latchState.records.has(latchState.selectedKey)) {
    latchState.selectedKey = null;
    renderLatchDetailsBase(null);
  }
  let keys;
  if (latchState.tab === 'ledger') {
    keys = [...latchState.records.keys()].filter((key) => key.startsWith('com:'));
  } else if (latchState.tab === 'access') {
    keys = [...latchState.records.keys()].filter((key) => key.startsWith('acc:'));
  } else {
    keys = [...latchState.records.keys()]
      .filter((key) => key.startsWith('prop:') || key.startsWith('act:'));
  }
  for (const key of keys) {
    const row = buildLatchRow(key, latchState.records.get(key));
    if (!row) continue;
    row.classList.add('latch-row');
    row.dataset.latchKey = key;
    row.setAttribute('role', 'option');
    row.setAttribute('aria-selected', key === latchState.selectedKey ? 'true' : 'false');
    row.tabIndex = key === latchState.selectedKey ? 0 : -1;
    row.addEventListener('click', () => selectLatchRow(key));
    els.latchList.appendChild(row);
  }
  els.latchEmpty.textContent = {
    ledger: 'No commitments recorded in Latch yet.',
    access: 'No access currently needs review.',
    proposals: 'No review proposals or action plans from Latch yet.',
  }[latchState.tab];
  els.latchEmpty.hidden = keys.length !== 0;
}

function selectLatchRow(key, { scroll = true } = {}) {
  latchState.selectedKey = key;
  for (const row of els.latchList.querySelectorAll('[data-latch-key]')) {
    const selected = row.dataset.latchKey === key;
    row.setAttribute('aria-selected', selected ? 'true' : 'false');
    row.tabIndex = selected ? 0 : -1;
  }
  if (scroll) {
    const active = els.latchList.querySelector('[data-latch-key="' + key + '"]');
    if (active) active.focus();
  }
  renderLatchDetails(key);
}

/* -- details rendering ----------------------------------------------------- */

function addLatchHeading(host, type, id) {
  host.appendChild(latchEl('h2', null, type));
  host.appendChild(latchEl('div', 'latch-details-id', id));
}

function addLatchSubheading(host, title) {
  host.appendChild(latchEl('div', 'latch-detail-label', title));
}

function addLatchField(host, label, value) {
  if (typeof value !== 'string' || !value.trim()) return;
  addLatchSubheading(host, label);
  host.appendChild(latchEl('div', 'latch-detail-value', value));
}

function addLatchVerbatim(host, record, skip) {
  if (!record || typeof record !== 'object') return;
  const skipSet = new Set((skip || []).map((name) => name.toLowerCase()));
  for (const name of Object.keys(record)) {
    if (skipSet.has(name.toLowerCase())) continue;
    const value = record[name];
    let text = null;
    if (typeof value === 'string') text = value;
    else if (typeof value === 'number' || typeof value === 'boolean') text = String(value);
    else if (value && typeof value === 'object') text = JSON.stringify(value);
    if (text && text.trim()) {
      host.appendChild(latchEl('div', 'latch-detail-verbatim', name + ': ' + text));
    }
  }
}

function addLatchFacts(host, record) {
  const facts = record && record.facts;
  if (facts && typeof facts === 'object' && !Array.isArray(facts)) {
    addLatchSubheading(host, 'Observed facts');
    addLatchVerbatim(host, facts);
  }
}

function renderLatchDetailsBase(key) {
  els.latchDetails.textContent = '';
  const record = key ? latchState.records.get(key) : null;
  if (!key || !record) {
    els.latchDetails.appendChild(latchEl('p', 'latch-details-hint',
      'Select a record to see its evidence, observed dates, reasoning, impact and actions.'));
    return;
  }
  if (key.startsWith('com:')) renderCommitmentDetails(record);
  else if (key.startsWith('acc:')) renderAccessDetails(record);
  else if (key.startsWith('prop:')) renderProposalDetails(record);
  else renderActionDetails(record);
}

function renderCommitmentDetails(commitment) {
  const host = els.latchDetails;
  const row = latchLedgerRow(commitment);
  addLatchHeading(host, 'Commitment', row.id);
  addLatchField(host, 'Provider', row.provider);
  const subject = latchTryString(commitment, 'subject');
  const account = latchTryString(commitment, 'account');
  addLatchField(host, 'Subject / account',
    subject && account ? subject + ' · ' + account : subject || account);
  addLatchField(host, 'Cost', row.cost);
  addLatchField(host, 'Renewal (from Latch)', row.renewalAt);
  addLatchField(host, 'Cancel by (from Latch)', row.cancelBefore);
  const lifecycle = latchTryString(commitment, 'lifecycle');
  addLatchField(host, 'Lifecycle', lifecycle ? latchSentence(lifecycle) : null);
  addLatchField(host, 'Confidence', row.confidence);
  addLatchField(host, 'Last observed', latchTryString(commitment, 'updated_at'));
  addLatchFacts(host, commitment);

  // Actual action plans Latch holds for this commitment, each with its
  // distinct state - and the handoff into Latch's own authorization flow.
  const plans = [];
  for (const [key, record] of latchState.records) {
    if (!key.startsWith('act:')) continue;
    if (latchTryString(record, 'commitment_id') !== row.id) continue;
    plans.push({
      id: latchTryString(record, 'plan_id') || latchTryString(record, 'id') || 'plan',
      status: latchActionPresentation(latchTryString(record, 'status')),
    });
  }
  if (plans.length > 0) {
    addLatchSubheading(host, 'Action plans');
    for (const plan of plans) {
      const line = latchEl('div', 'latch-row-head');
      line.appendChild(latchEl('span', null, latchShortId(plan.id)));
      line.appendChild(latchStatusChip(plan.status));
      host.appendChild(line);
    }
  }
  addLatchSubheading(host, 'Actions');
  const actions = latchEl('div', 'latch-actions-row');
  const propose = latchEl('button', 'btn', 'Propose cancellation');
  propose.type = 'button';
  propose.disabled = latchState.planInFlight;
  propose.setAttribute('aria-label', 'Propose cancellation plan');
  propose.addEventListener('click', () => onLatchProposeCancellation(row.id, propose));
  actions.appendChild(propose);
  actions.appendChild(latchEl('p', 'latch-actions-note',
    'Proposes an idempotent cancellation plan in Latch. HAVEN cannot authorize it: use '
    + '“Authorize in Latch…” on the proposed plan to continue in Latch\'s own desktop action flow.'));
  host.appendChild(actions);
}

function renderAccessDetails(grant) {
  const host = els.latchDetails;
  const row = latchAccessRow(grant);
  addLatchHeading(host, 'Access grant', row.id);
  addLatchField(host, 'Grantee', row.grantee);
  addLatchField(host, 'Resource', row.resource);
  addLatchField(host, 'Stale', row.stale ? 'yes' : 'no');
  addLatchField(host, 'Staleness reason', row.staleReason);
  addLatchField(host, 'Granted', latchTryString(grant, 'granted_at'));
  addLatchField(host, 'Last used', latchTryString(grant, 'last_used_at'));
  addLatchField(host, 'Last reviewed', latchTryString(grant, 'last_reviewed_at'));
  addLatchField(host, 'Parent commitment', latchTryString(grant, 'parent_commitment'));
  addLatchVerbatim(host, grant,
    ['grantor', 'grantee', 'resource', 'capabilities', 'stale', 'stale_reason']);

  // Connector-observation-only grants carry no backing evidence record;
  // say exactly that and show the observation itself - never invent
  // evidence, never block on a fetch that cannot exist.
  addLatchSubheading(host, 'Original evidence');
  host.appendChild(latchEl('p', 'latch-actions-note',
    'No backing evidence record - this grant is a connector observation.'));
  addLatchField(host, 'Observed by connector', row.sourceConnector);
  addLatchField(host, 'Source object', row.sourceObjectId);
  addLatchField(host, 'Observed at', row.updatedAt);

  const related = [];
  for (const [key, record] of latchState.records) {
    if (!key.startsWith('prop:')) continue;
    const proposal = latchProposalRow(record);
    if (proposal.targetIds.includes(row.id)) related.push(proposal);
  }
  if (related.length > 0) {
    addLatchSubheading(host, 'Review proposals for this grant');
    for (const proposal of related) {
      host.appendChild(latchEl('div', 'latch-detail-value',
        latchSentence((proposal.kind || 'review').replace(/_/g, ' ')) + ' · '
        + latchSentence(proposal.status || 'proposed') + (proposal.createdAt ? ' · ' + proposal.createdAt : '')));
    }
  }
}

function renderProposalDetails(proposal) {
  const host = els.latchDetails;
  const row = latchProposalRow(proposal);
  addLatchHeading(host, 'Scheduler review proposal', row.id);
  addLatchField(host, 'Schedule', row.scheduleId);
  addLatchField(host, 'Kind', row.kind ? latchSentence(row.kind.replace(/_/g, ' ')) : null);
  addLatchField(host, 'Status', row.status ? latchSentence(row.status) : null);
  addLatchField(host, 'Created', row.createdAt);
  addLatchField(host, 'Reasoning', row.reason);
  if (row.targetIds.length > 0) {
    addLatchSubheading(host, 'Targets');
    for (const target of row.targetIds) {
      host.appendChild(latchEl('div', 'latch-detail-verbatim', target));
    }
  }
  addLatchVerbatim(host, proposal,
    ['id', 'proposal_id', 'schedule_id', 'kind', 'status', 'created_at', 'reason', 'target', 'evidence']);
  // Evidence references are part of the scheduler's durable record; the
  // backing records (where they carry an evidence_id) load asynchronously
  // and are appended by appendLatchEvidenceDetails.
  if (row.evidence.length > 0) {
    addLatchSubheading(host, 'Evidence references');
    for (const ref of row.evidence) {
      const parts = [];
      if (ref.source) parts.push(ref.source);
      if (ref.acquiredAt) parts.push(ref.acquiredAt);
      if (ref.freshness) parts.push(ref.freshness);
      host.appendChild(latchEl('div', 'latch-detail-verbatim', parts.join(' · ')));
      if (ref.description) host.appendChild(latchEl('div', 'latch-detail-value', ref.description));
    }
  }
}

function renderActionDetails(action) {
  const host = els.latchDetails;
  const status = latchActionPresentation(latchTryString(action, 'status'));
  const planId = latchTryString(action, 'plan_id') || latchTryString(action, 'id') || '';
  addLatchHeading(host, 'Action plan', planId);

  // Lifecycle stages stay visually distinct: transport success parks on
  // "Executed" with "Verified" still pending - never shown as complete.
  const stageRow = latchEl('div', 'latch-stage-row');
  for (const stage of latchActionStages(latchTryString(action, 'status'))) {
    stageRow.appendChild(latchChip(stage.name, {
      done: 'success',
      current: 'warning',
      failed: 'danger',
    }[stage.state] || 'neutral'));
  }
  host.appendChild(stageRow);

  const chipRow = latchEl('div', 'latch-row-head');
  chipRow.appendChild(latchStatusChip(status));
  chipRow.appendChild(latchEl('span', 'latch-row-meta',
    status.complete
      ? 'Latch verified the outcome; this plan is complete.'
      : status.state === 'awaiting'
        ? 'The provider call reported success, but transport success is not verification - '
          + 'Latch still has to confirm the outcome. Not complete.'
        : status.state === 'failed'
          ? "Latch's verification found the intended change did not take effect."
          : 'Nothing has happened in the provider yet.'));
  host.appendChild(chipRow);

  addLatchField(host, 'Operation', latchTryString(action, 'operation'));
  addLatchField(host, 'Commitment', latchTryString(action, 'commitment_id'));
  const authority = latchTryString(action, 'authority_class');
  addLatchField(host, 'Authority class',
    authority ? latchSentence(authority.replace(/_/g, ' ')) : null);
  addLatchField(host, 'Proposed', latchTryString(action, 'created_at'));
  addLatchField(host, 'Last observed', latchTryString(action, 'updated_at'));
  if (action.impact && typeof action.impact === 'object') {
    addLatchSubheading(host, 'Impact (computed by Latch)');
    addLatchVerbatim(host, action.impact);
  }
  if (action.receipt && typeof action.receipt === 'object') {
    addLatchSubheading(host, 'Receipt');
    addLatchVerbatim(host, action.receipt);
  }

  // Authorization handoff: opens Latch's real desktop action flow, and
  // only when that UI is actually served - otherwise the button is
  // disabled with an honest explanation instead of opening a dead link.
  addLatchSubheading(host, 'Actions');
  const actions = latchEl('div', 'latch-actions-row');
  const handoff = latchEl('button', 'btn',
    status.state === 'proposed' ? 'Authorize in Latch…' : 'Open in Latch…');
  handoff.type = 'button';
  handoff.dataset.latchHandoff = planId;
  handoff.setAttribute('aria-label', 'Open authorization handoff in Latch');
  handoff.addEventListener('click', () => onLatchHandoff(planId, handoff));
  actions.appendChild(handoff);
  actions.appendChild(latchEl('p', 'latch-actions-note',
    "Continues in Latch's own desktop action flow (authorize → execute → verify). "
    + 'HAVEN never authorizes, executes or verifies anything itself.'));
  host.appendChild(actions);
  probeLatchHandoff(latchState.detailsSeq);
}

async function renderLatchDetails(key) {
  const token = ++latchState.detailsSeq;
  renderLatchDetailsBase(key);
  if (!key) return;
  let record = latchState.records.get(key);
  if (!record) return;
  if (key.startsWith('com:')) {
    // Re-render from the full record Latch serves for a single commitment
    // (richer than the list projection). A failure keeps the snapshot render.
    const resp = await requestJSON('/api/latch/commitments/' + encodeURIComponent(key.slice(4)));
    if (token !== latchState.detailsSeq || latchState.selectedKey !== key) return;
    if (resp.httpOk && resp.id) {
      latchState.records.set(key, resp);
      record = resp;
      renderLatchDetailsBase(key);
    }
  }
  let evidenceIds = [];
  if (key.startsWith('com:')) {
    evidenceIds = latchLedgerRow(latchState.records.get(key) || record).evidenceIds;
  } else if (key.startsWith('prop:')) {
    evidenceIds = latchProposalRow(latchState.records.get(key) || record)
      .evidence.map((ref) => ref.evidenceId).filter(Boolean);
  }
  if (evidenceIds.length === 0) return;
  const loaded = [];
  for (const id of evidenceIds.slice(0, 10)) {
    const resp = await requestJSON('/api/latch/evidence/' + encodeURIComponent(id) + '?content=1');
    if (token !== latchState.detailsSeq || latchState.selectedKey !== key) return;
    loaded.push({
      id,
      record: resp.httpOk && resp.id ? resp : null,
      error: resp.httpOk ? null : (resp.error || ('Latch returned HTTP ' + resp.status)),
    });
  }
  if (token !== latchState.detailsSeq || latchState.selectedKey !== key) return;
  appendLatchEvidenceDetails(loaded);
}

// Original evidence records Latch served for the selected commitment or
// proposal: connector, acquisition time, content hash and a bounded content
// preview. Unavailable records say so with Latch's error.
function appendLatchEvidenceDetails(loaded) {
  const host = els.latchDetails;
  addLatchSubheading(host, 'Original evidence');
  for (const item of loaded) {
    if (!item.record) {
      const line = latchEl('div', 'latch-detail-verbatim latch-evidence-error',
        latchShortId(item.id) + ': unavailable (' + (item.error || 'no response') + ')');
      host.appendChild(line);
      continue;
    }
    const evidence = item.record;
    let line = latchTryString(evidence, 'source_connector') || 'unknown connector';
    if (latchTryString(evidence, 'acquired_at')) line += ' · ' + latchTryString(evidence, 'acquired_at');
    host.appendChild(latchEl('div', 'latch-detail-value', line));
    addLatchField(host, 'Evidence id', latchTryString(evidence, 'id') || item.id);
    addLatchField(host, 'Source kind', latchTryString(evidence, 'source_kind'));
    addLatchField(host, 'Content hash', latchTryString(evidence, 'content_hash'));
    addLatchField(host, 'MIME type', latchTryString(evidence, 'mime_type'));
    const content = latchTryString(evidence, 'content');
    if (content) {
      const previewLimit = 1200;
      addLatchField(host, 'Content',
        content.length > previewLimit ? content.slice(0, previewLimit) + '… (truncated)' : content);
    }
  }
}

/* -- actions: propose + handoff (the whole authority boundary) ------------ */

async function onLatchProposeCancellation(commitmentId, button) {
  if (latchState.planInFlight) {
    // Repeated-click guard: one proposal in flight at a time; the plan
    // itself is idempotent server-side, double-submitting the UI is noise.
    return;
  }
  latchState.planInFlight = true;
  button.disabled = true;
  els.latchStatus.textContent = 'Proposing cancellation plan…';
  try {
    const resp = await postJSONDetailed('/api/latch/actions/plan', { commitment_id: commitmentId });
    if (resp.httpOk !== true || resp.ok === false) {
      els.latchError.textContent = 'Could not propose cancellation: '
        + (resp.error || ('Latch returned HTTP ' + resp.status));
      els.latchError.hidden = false;
      return;
    }
    // actions.plan is idempotent: the result may be a plan that already
    // advanced (Authorized/Executed/…). Say what Latch says, never assume
    // "Proposed".
    const plan = resp.plan && typeof resp.plan === 'object' ? resp.plan : resp;
    const planId = latchTryString(plan, 'plan_id') || latchTryString(plan, 'id');
    const status = latchActionPresentation(latchTryString(plan, 'status'));
    let message = planId
      ? 'Plan ' + planId + ' is ' + status.label + '.'
      : 'Latch accepted the cancellation proposal (' + status.label + ').';
    if (status.complete) message += ' Latch already verified this plan.';
    else if (status.state === 'failed') {
      message += " Latch's verification found it did not take effect.";
    } else if (status.state !== 'awaiting') {
      message += " Nothing further happens until it advances in Latch's own action flow.";
    }
    els.latchStatus.textContent = message;
    await refreshLatch({ silent: true });
    // The refresh re-renders the status line; restore the actual result so
    // it stays visible until the next refresh.
    els.latchStatus.textContent = message;
  } finally {
    latchState.planInFlight = false;
    button.disabled = false;
  }
}

async function onLatchHandoff(planId, button) {
  button.disabled = true;
  // Open the window synchronously from the click: popup blockers reject
  // window.open calls that run after an await. The blank window is
  // navigated to Latch's deep link only once the real handoff probe
  // succeeds, and closed when Latch's own UI is not served.
  const win = window.open('about:blank', '_blank');
  if (!win) {
    // Honest blocked-popup message: nothing was opened, nothing happened
    // in any provider.
    els.latchStatus.textContent = 'The browser blocked the handoff window. '
      + 'Allow popups for HAVEN and try again.';
    button.disabled = false;
    return;
  }
  // The blank tab must not keep a reference back to HAVEN.
  win.opener = null;
  try {
    // Probe Latch's own UI, not just its API: the deep link 404s unless
    // latchd runs with --web-root, so an API-only daemon must disable the
    // handoff with an honest message instead of opening a dead link.
    const resp = await requestJSON('/api/latch/handoff?plan_id=' + encodeURIComponent(planId));
    if (resp.httpOk && resp.available && resp.url) {
      // The deep link lands in Latch's real desktop action flow; status is
      // re-read on focus/visibility return. HAVEN never authorizes,
      // executes or verifies anything itself.
      win.location.replace(resp.url);
      button.disabled = false;
      return;
    }
    win.close();
    button.textContent = 'Latch UI unavailable';
    const base = (latchState.config && latchState.config.base_url) || 'http://127.0.0.1:8787';
    els.latchStatus.textContent = "Latch's own desktop UI is not served at " + base + '. '
      + 'Start latchd with --web-root apps/desktop (plus --http-port 8787) so the '
      + 'authorization flow is served, then try again.';
  } catch (err) {
    win.close();
    els.latchError.textContent = 'Could not open Latch: ' + String((err && err.message) || err);
    els.latchError.hidden = false;
    button.disabled = false;
  }
}

// Service-level probe so a visibly disabled button says "unavailable"
// before the click; the click re-probes anyway.
async function probeLatchHandoff(token) {
  const resp = await requestJSON('/api/latch/handoff');
  if (token !== latchState.detailsSeq) return;
  latchState.handoffAvailable = Boolean(resp.httpOk && resp.available);
  const button = els.latchDetails.querySelector('[data-latch-handoff]');
  if (button && !latchState.handoffAvailable) {
    button.disabled = true;
    button.textContent = 'Latch UI unavailable';
  }
}

/* -- keyboard: Ctrl+1/2/3 tabs, F5 refresh, arrows inside the list -------- */

function onLatchKeyDown(e) {
  if (app.view !== 'latch') return;
  if (e.ctrlKey && !e.shiftKey && !e.altKey && !e.metaKey) {
    const tab = { 1: 'ledger', 2: 'access', 3: 'proposals' }[e.key];
    if (tab) {
      e.preventDefault();
      selectLatchTab(tab);
    }
    return;
  }
  if (e.key === 'F5') {
    e.preventDefault();
    refreshLatch();
    return;
  }
  if (e.target !== els.latchList && !els.latchList.contains(e.target)) return;
  const keys = [...els.latchList.querySelectorAll('[data-latch-key]')];
  if (keys.length === 0) return;
  const index = keys.findIndex((row) => row.dataset.latchKey === latchState.selectedKey);
  let next = -1;
  if (e.key === 'ArrowDown') next = Math.min(index < 0 ? 0 : index + 1, keys.length - 1);
  else if (e.key === 'ArrowUp') next = index <= 0 ? 0 : index - 1;
  else if (e.key === 'Home') next = 0;
  else if (e.key === 'End') next = keys.length - 1;
  else return;
  e.preventDefault();
  selectLatchRow(keys[next].dataset.latchKey, { scroll: false });
  keys[next].focus();
}

// Returning to the window re-reads Latch: plans move Proposed → Authorized →
// Executed → Verified in Latch's own flow, and the page must reflect what
// Latch says now.
function onLatchWindowReturn() {
  if (app.view === 'latch' && latchState.loaded) refreshLatch({ silent: true });
}

async function refreshLocalFeatureLinks() {
  const section = document.getElementById('ghost-teacher-feature-link');
  if (!section) return;
  section.hidden = true;
  try {
    const result = await (await fetch('/api/features', {credentials:'same-origin', redirect:'error'})).json();
    section.hidden = !(result.ok && result.features?.some(row => row.feature_id === 'haven.ghost-teacher'));
    document.getElementById('traceglass-feature-link').hidden = !(result.ok && result.features?.some(row => row.feature_id === 'traceglass'));
  } catch (_) {}
}

/* ---------- nav views ---------- */

function switchView(view, label) {
  if (view === 'plugins') refreshLocalFeatureLinks();
  app.view = view;
  els.center.dataset.view = view;
  if (view !== 'memory') app.knowledgeClaims = null;
  if (view === 'memory') refreshKnowledge();
  if (view === 'people') refreshAuthoringDirectories();
  if (view === 'models') refreshModels();
  if (view === 'external-agents') {
    refreshAuthoringDirectories();
    refreshExternalAgents();
  }
  if (view === 'automations') refreshResourceAutomations();
  if (view === 'plugins') refreshPlugins({ forceCatalogFetch: true });
  if (view === 'system') refreshSystemDetails();
  if (view === 'latch') loadLatch();
  if (view === 'placeholder') {
    els.placeholderNote.textContent = (label || 'This view') + ' is not in this slice.';
  }
}

/* ---------- dev overlay ---------- */

async function fireWake() {
  const resp = await postJSON('/api/voice/wake', {});
  if (resp && resp.ok && resp.state) renderState(resp.state);
}

function updateDevButtons() {
  for (const btn of els.devButtons) {
    btn.classList.toggle('active', btn.dataset.preview === app.preview);
  }
}

/* ---------- notifications ----------
   Off-screen extension of the two attention meanings only: glow "permission"
   (HAVEN needs you) and glow "critical" (something is wrong). Never fires
   for acting/completed/idle. Opt-in only; failures never touch rendering. */

const NOTIF_STORE_KEY = 'haven.notifications.enabled';

const notifState = {
  enabled: false,
  permission: 'default',
  lastKey: null,
  btn: null,
};

function notifKey(state) {
  if (!state) return null;
  if (state.glow === 'permission') {
    const pending = state.pending;
    if (!Array.isArray(pending) || pending.length === 0) return null;
    const req = pending[0] || {};
    return 'permission:' + (req.request_id != null ? req.request_id : 'unknown');
  }
  if (state.glow === 'critical') {
    return 'critical:' + (state.revision != null ? state.revision : '0');
  }
  return null; // acting / completed / idle — ordinary activity stays quiet
}

function syncNotifBell() {
  if (!notifState.btn) return;
  const granted = notifState.permission === 'granted';
  const on = notifState.enabled && granted;
  notifState.btn.classList.toggle('on', on);
  notifState.btn.title = on
    ? 'Notifications on'
    : (notifState.permission === 'denied'
        ? 'Notifications blocked by the browser'
        : 'Enable notifications');
}

function maybeNotify(state) {
  try {
    if (!('Notification' in window)) return;
    notifState.permission = Notification.permission;
    syncNotifBell();
    const key = notifKey(state);
    if (!key || key === notifState.lastKey) return;
    if (!notifState.enabled || Notification.permission !== 'granted') return;
    let title = 'HAVEN';
    let body = 'Attention needed';
    if (key.indexOf('permission:') === 0) {
      const req = (state.pending && state.pending[0]) || {};
      title = req.title || 'Permission requested';
      body = req.detail || '';
    } else if (state.status && state.status.line) {
      body = state.status.line;
    }
    const n = new Notification(title, { body: body, tag: key, silent: false });
    n.onclick = () => { window.focus(); };
    notifState.lastKey = key;
  } catch {
    // best-effort by doctrine — a failed notification never breaks rendering
  }
}

function initNotifBell() {
  if (!('Notification' in window)) return; // unsupported — no button at all
  notifState.permission = Notification.permission;
  let stored = null;
  try {
    stored = localStorage.getItem(NOTIF_STORE_KEY);
  } catch {
    // private mode etc. — session-only opt-in
  }
  notifState.enabled = stored === '1';

  const host = els.pill ? els.pill.parentElement : null;
  if (!host) return;
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'notif-bell';
  btn.setAttribute('aria-label', 'Notifications');
  const svgNS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(svgNS, 'svg');
  svg.setAttribute('viewBox', '0 0 16 16');
  svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS(svgNS, 'path');
  path.setAttribute('d',
    'M8 1.8a3.3 3.3 0 0 0-3.3 3.3v2.7l-1.4 2.1h9.4l-1.4-2.1V5.1A3.3 3.3 0 0 0 8 1.8z' +
    'M6.4 11.9a1.6 1.6 0 0 0 3.2 0');
  svg.appendChild(path);
  btn.appendChild(svg);

  btn.addEventListener('click', async () => {
    try {
      if (Notification.permission === 'default') {
        const result = await Notification.requestPermission();
        notifState.permission = result;
        notifState.enabled = result === 'granted';
      } else if (Notification.permission === 'denied') {
        btn.title = 'Notifications blocked by the browser';
        return; // browsers require a settings change for denied
      }
      try {
        localStorage.setItem(NOTIF_STORE_KEY, notifState.enabled ? '1' : '0');
      } catch {
        // persistence best-effort
      }
      syncNotifBell();
    } catch {
      // never let the bell break the topbar
    }
  });

  notifState.btn = btn;
  host.insertBefore(btn, els.pill); // bell sits left of the state pill
  syncNotifBell();
}

/* ---------- events & boot ---------- */

function startClock() {
  const tick = () => {
    els.time.textContent = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };
  tick();
  setInterval(tick, 10000);
}

function wireEvents() {
  els.chatForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const text = els.chatInput.value.trim();
    if (!text) return;
    els.chatInput.value = '';
    showComposerFeedback('');
    if (app.searchMode) {
      await runSearch(text);
      return;
    }
    const resp = await postJSONDetailed('/api/chat', {
      text: text,
      focus: app.focus,
      automation_id: app.automationFocus,
    });
    if (!resp || resp.httpOk !== true || resp.ok !== true) {
      showComposerFeedback(
        (resp && (resp.error || resp.detail)) ||
        'HAVEN could not process that request.',
        true
      );
      return;
    }
    if (resp.state) {
      renderState(resp.state);
      // A declaration without live provider evidence is intentionally absent
      // from state.people, so refresh the declaration directory after a
      // composer mutation rather than waiting for a view change.
      if (resp.authoring) await refreshAuthoringDirectories();
    }
  });

  els.searchMode.addEventListener('click', () => setComposerMode(!app.searchMode));
  els.searchClear.addEventListener('click', clearSearchResults);

  els.roomsAdd.addEventListener('click', () => openAuthoringDialog('room'));
  els.peopleAdd.addEventListener('click', () => openAuthoringDialog('person'));
  els.contextsAdd.addEventListener('click', () => openAuthoringDialog('context'));
  els.automationsAdd.addEventListener('click', () => openAuthoringDialog('automation'));
  els.resourceAutomationsAdd.addEventListener('click', () => openAuthoringDialog('resource-automation'));
  els.resourceAutomationsRefresh.addEventListener('click', refreshResourceAutomations);
  els.authoringClose.addEventListener('click', closeAuthoringDialog);
  els.authoringScrim.addEventListener('click', closeAuthoringDialog);

  els.voiceWake.addEventListener('click', fireWake);
  els.demoWake.addEventListener('click', fireWake);

  els.voiceForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const text = els.voiceInput.value.trim();
    if (!text) return;
    els.voiceInput.value = '';
    const resp = await postJSON('/api/voice/utterance', { text: text });
    if (resp && resp.ok && resp.state) renderState(resp.state);
    // ok:false (e.g. no longer listening) — no-op, server state will resync
  });

  els.voiceStop.addEventListener('click', async () => {
    const resp = await postJSON('/api/voice/cancel', {});
    if (resp && resp.ok && resp.state) renderState(resp.state);
  });

  for (const btn of els.devButtons) {
    btn.addEventListener('click', () => {
      app.preview = btn.dataset.preview;
      updateDevButtons();
      setGlow(app.preview);
      if (app.preview === 'completed') scheduleCompletedFade();
    });
  }

  for (const item of els.navItems) {
    const link = item.querySelector('a');
    if (!link) continue; // group label — not a view switch
    link.addEventListener('click', (e) => {
      e.preventDefault();
      for (const li of els.navItems) li.classList.toggle('active', li === item);
      const label = item.querySelector('.nav-label').textContent;
      if (item.dataset.view === 'models') startJobsStream();
      else stopJobsStream();
      switchView(item.dataset.view, label);
    });
  }

  // Job stream lifecycle: never leave it open when the models view is not
  // active, and close it on page unload so refreshes don't pile up streams.
  window.addEventListener('pagehide', stopJobsStream);

  /* models view: panel toggles + actions */
  for (const btn of els.modelToggles) {
    btn.addEventListener('click', () => toggleModelPanel(btn.dataset.modelPanel));
  }

  els.inspectForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearModelError(els.panelErrorDownload);
    els.inspectionBox.textContent = '';
    els.inspectInstall.hidden = true;
    modelsState.inspectedUrl = null;
    const url = els.inspectUrl.value.trim();
    if (!url) return;
    const resp = await postJSON('/api/models/inspect', { url: url });
    if (!resp) return; // 404 — no-op per postJSON pattern
    if (!resp.ok) {
      showModelError(els.panelErrorDownload,
        typeof resp.error === 'string' ? resp.error : 'Inspect failed');
      return;
    }
    renderInspection(resp.inspection, url);
  });

  els.inspectInstall.addEventListener('click', async () => {
    if (!modelsState.inspectedUrl) return;
    const started = await startModelDownload(modelsState.inspectedUrl, els.panelErrorDownload);
    if (!started) return;
    els.inspectionBox.textContent = '';
    els.inspectInstall.hidden = true;
    modelsState.inspectedUrl = null;
  });

  els.installLocalForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearModelError(els.panelErrorLocal);
    const folder = els.installFolder.value.trim();
    if (!folder) return;
    const resp = await postJSON('/api/models/install-local', { folder: folder });
    if (!applyModelsResponse(resp, els.panelErrorLocal)) return;
    els.installFolder.value = '';
    closeModelPanels();
  });

  els.addRootForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearModelError(els.panelErrorLocal);
    const path = els.rootPath.value.trim();
    if (!path) return;
    const resp = await postJSON('/api/models/add-root', { path: path });
    if (!applyModelsResponse(resp, els.panelErrorLocal)) return;
    els.rootPath.value = '';
  });

  els.scanRoots.addEventListener('click', async () => {
    clearModelError(els.panelErrorLocal);
    const resp = await postJSON('/api/models/scan', {});
    if (!resp) return;
    if (!resp.ok) {
      showModelError(els.panelErrorLocal,
        typeof resp.error === 'string' ? resp.error : 'Scan failed');
      return;
    }
    if (Array.isArray(resp.models)) modelsState.models = resp.models;
    if (Array.isArray(resp.roots)) modelsState.roots = resp.roots;
    if (Array.isArray(resp.backends)) modelsState.backends = resp.backends;
    if (resp.assignments && typeof resp.assignments === 'object') {
      modelsState.assignments = resp.assignments;
    }
    modelsState.discovered = Array.isArray(resp.discovered) ? resp.discovered : [];
    renderModels();
  });

  els.endpointForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearModelError(els.panelErrorEndpoint);
    const url = els.endpointUrl.value.trim();
    if (!url) return;
    const resp = await postJSON('/api/models/add-endpoint', { url: url });
    if (!applyModelsResponse(resp, els.panelErrorEndpoint)) return;
    els.endpointUrl.value = '';
    closeModelPanels();
  });

  els.demoReset.addEventListener('click', async () => {
    const resp = await postJSON('/api/demo/reset', {});
    if (resp && resp.state) renderState(resp.state);
  });

  els.pluginsRefresh.addEventListener('click', () => refreshPlugins({ forceCatalogFetch: true }));

  /* appearance segmented control: shared persistence, session-honest fallback */
  if (els.themeSegmented) {
    for (const button of els.themeSegmented.querySelectorAll('[data-appearance-mode]')) {
      button.addEventListener('click', () => setAppearanceMode(button.dataset.appearanceMode));
    }
  }

  /* latch view: refresh/help/retry, tabs, list keyboard, window return */
  els.latchRefresh.addEventListener('click', () => refreshLatch());
  els.latchRetry.addEventListener('click', () => refreshLatch());
  els.latchHelpToggle.addEventListener('click', () => {
    const show = els.latchHelp.hidden;
    els.latchHelp.hidden = !show;
    els.latchHelpToggle.setAttribute('aria-expanded', show ? 'true' : 'false');
  });
  for (const tab of els.latchTabs) {
    tab.addEventListener('click', () => selectLatchTab(tab.dataset.latchTab));
  }
  document.addEventListener('keydown', onLatchKeyDown);
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) onLatchWindowReturn();
  });
  window.addEventListener('focus', onLatchWindowReturn);

  els.externalAgentsRefresh.addEventListener('click', () => refreshExternalAgents());
  els.externalAgentsAdd.addEventListener('click', () => {
    els.externalAgentsCreate.hidden = !els.externalAgentsCreate.hidden;
    if (!els.externalAgentsCreate.hidden) els.externalAgentsDisplayName.focus();
  });
  els.externalAgentsCreateCancel.addEventListener('click', () => {
    els.externalAgentsCreate.hidden = true;
    els.externalAgentsCreateForm.reset();
  });
  els.externalAgentsCreateForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const response = await postJSONDetailed('/api/external-agents/connections', {
      provider: els.externalAgentsProvider.value,
      display_name: els.externalAgentsDisplayName.value.trim(),
      credential: els.externalAgentsCredential.value.trim() || undefined,
    });
    if (response.httpOk !== true || response.ok !== true) {
      showExternalAgentsError(response.error || 'Could not create the connection.');
      return;
    }
    showExternalAgentsError('');
    els.externalAgentsCreate.hidden = true;
    els.externalAgentsCreateForm.reset();
    await refreshExternalAgents();
    await refreshExternalAgentAudit();
  });
  els.externalAgentsAuditRefresh.addEventListener('click', () => refreshExternalAgentAudit());

  els.demoCamDown.addEventListener('click', async () => {
    const resp = await postJSON('/api/demo/camera-down', {});
    if (resp && resp.state) renderState(resp.state);
  });

  els.demoCamUp.addEventListener('click', async () => {
    const resp = await postJSON('/api/demo/camera-up', {});
    if (resp && resp.state) renderState(resp.state);
  });

  /* trust chain slide-over: close affordances, one panel at a time */
  els.chainClose.addEventListener('click', closeChainPanel);
  els.chainScrim.addEventListener('click', closeChainPanel);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !els.chainPanel.hidden) closeChainPanel();
  });

  /* setup wizard: local navigation only — no Escape/scrim close, onboarding
     must be finished or the page closed */
  els.setupBack.addEventListener('click', () => setupGotoStep(setupState.step - 1));
  els.setupNext.addEventListener('click', onSetupNext);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !els.authoringPanel.hidden) closeAuthoringDialog();
  });
}

async function boot() {
  startClock();
  initNotifBell();
  wireEvents();
  loadAppearance();
  injectLatchHasp();

  try {
    const res = await fetch('/api/state');
    if (res.ok) renderState(await res.json());
  } catch {
    // Backend may not be up yet — the first SSE `state` event will render.
  }

  await refreshHostCapabilities();
  await refreshAuthoringDirectories();
  await refreshSetupOnBoot();

  const es = new EventSource('/events');

  es.addEventListener('state', (e) => {
    try {
      renderState(JSON.parse(e.data));
    } catch {
      // malformed payload — wait for the next event
    }
  });

  es.addEventListener('glow', (e) => {
    try {
      const data = JSON.parse(e.data);
      const glow = (data && typeof data === 'object') ? data.state : null;
      const target = (data && typeof data === 'object') ? (data.target || null) : null;
      if (app.preview) return; // preview override holds until a full `state` event
      setGlow(glow || 'idle', target);
      if (glow === 'completed') scheduleCompletedFade();
    } catch {
      // malformed payload — ignore
    }
  });

  es.addEventListener('external_agents.changed', () => {
    if (app.view === 'external-agents') {
      refreshExternalAgents();
      refreshExternalAgentAudit();
    }
  });

  es.addEventListener('resource_automations.changed', () => {
    if (app.view === 'automations') refreshResourceAutomations();
  });

  // EventSource auto-reconnects; nothing to do but stay alive.
  es.addEventListener('error', () => {});

  /* installable PWA: register the service worker last so a failed or slow
     registration never delays first render; silent failure is fine */
  if ('serviceWorker' in navigator && location.protocol !== 'file:') {
    navigator.serviceWorker.register('/sw.js').catch(() => {});
  }
}

boot();
