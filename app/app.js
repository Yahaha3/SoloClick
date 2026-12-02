/* ============================================================
   点了么 / PUNCH  —  界面层
   有 pywebview 时走 Python 内核；在浏览器里打开时走演示数据。
   ============================================================ */

window.__errs = [];
window.addEventListener('error', (e) => window.__errs.push('ERR ' + e.message));
window.addEventListener('unhandledrejection', (e) => window.__errs.push('REJ ' + e.reason));

const $ = (s) => document.querySelector(s);

/* ---------- 按键名称映射 ---------- */
const KEY_ALIAS = {
  ' ': 'space', 'Escape': 'esc', 'Enter': 'enter', 'Tab': 'tab', 'Backspace': 'backspace',
  'CapsLock': 'caps_lock', 'Shift': 'shift', 'Control': 'ctrl', 'Alt': 'alt',
  'ArrowLeft': 'arrow_left', 'ArrowUp': 'arrow_up', 'ArrowRight': 'arrow_right', 'ArrowDown': 'arrow_down',
  'PageUp': 'page_up', 'PageDown': 'page_down', 'Home': 'home', 'End': 'end',
  'Insert': 'insert', 'Delete': 'delete', 'ContextMenu': 'menu'
};
const LABEL = {
  space: 'SPACE', esc: 'ESC', enter: 'ENTER', tab: 'TAB', backspace: 'BKSP',
  caps_lock: 'CAPS', shift: 'SHIFT', ctrl: 'CTRL', alt: 'ALT',
  left: '←', up: '↑', right: '→', down: '↓',
  arrow_left: '←', arrow_up: '↑', arrow_right: '→', arrow_down: '↓',
  page_up: 'PGUP', page_down: 'PGDN', home: 'HOME', end: 'END',
  insert: 'INS', delete: 'DEL', menu: 'MENU',
  mouse_left: 'L-CLICK', mouse_right: 'R-CLICK', mouse_middle: 'M-CLICK'
};

function keyFromEvent(e) {
  if (/^F([1-9]|1[0-2])$/.test(e.key)) return e.key.toLowerCase();
  if (KEY_ALIAS[e.key]) return KEY_ALIAS[e.key];
  if (e.key && e.key.length === 1) return e.key.toLowerCase();
  return null;
}
function labelOf(key) {
  if (!key) return '未设置';
  if (LABEL[key]) return LABEL[key];
  if (key.length === 1) return key.toUpperCase();
  return key.toUpperCase().replace(/_/g, ' ');
}

/* ---------- 桥接层 ---------- */
const isDesktop = () => !!(window.pywebview && window.pywebview.api);

const demo = {
  tasks: [
    { id: 'demo-1', key: 'a', interval: 50, mode: 'toggle', enabled: true, running: true },
    { id: 'demo-2', key: 'mouse_left', interval: 120, mode: 'hold', enabled: true, running: false },
    { id: 'demo-3', key: 'space', interval: 15, mode: 'toggle', enabled: false, running: false }
  ],
  cfg: '演示模式',
  hook: true,
  mutex: false,
  injection: { mode: 'auto', state: '硬件驱动', hardware: 'ready', error: '' },
  seq: 4
};

const DemoApi = {
  async get_state() {
    const perf = { cpu: 0.4 + Math.random() * 0.6, mem: 34.2 };
    return { ok: true, tasks: demo.tasks, hook: demo.hook, mutex: demo.mutex, cfg: demo.cfg, perf, injection: demo.injection };
  },
  async add(key, interval, mode) {
    demo.tasks.push({ id: 'demo-' + demo.seq++, key, interval, mode, enabled: true, running: false });
    return { ok: true };
  },
  async update(id, key, interval, mode) {
    const t = demo.tasks.find((x) => x.id === id);
    if (t) { t.key = key; t.interval = interval; t.mode = mode; }
    return { ok: true };
  },
  async remove(id) { demo.tasks = demo.tasks.filter((x) => x.id !== id); return { ok: true }; },
  async set_enabled(id, v) {
    const t = demo.tasks.find((x) => x.id === id);
    if (t) { t.enabled = !!v; if (!v) t.running = false; }
    return { ok: true };
  },
  async set_all_enabled(v) {
    demo.tasks.forEach((t) => { t.enabled = !!v; if (!v) t.running = false; });
    return { ok: true };
  },
  async set_mutex(v) { demo.mutex = v; return { ok: true }; },
  async set_injection(m) {
    demo.injection = { ...demo.injection, mode: m, state: m === 'winapi' ? '系统模拟' : (m === 'hardware' ? '硬件驱动' : demo.injection.state) };
    return { ok: true, injection: demo.injection };
  },
  async set_hook(v) { demo.hook = v; if (!v) demo.tasks.forEach((t) => (t.running = false)); return { ok: true }; },
  async set_hotkey_enabled() { return { ok: true }; },
  async stop_all() { demo.tasks.forEach((t) => (t.running = false)); return { ok: true }; },
  async export_cfg() { return { ok: false, msg: '浏览器预览模式不支持导出' }; },
  async import_cfg() { return { ok: false, msg: '浏览器预览模式不支持导入' }; },
  async begin_resize() { return { ok: false }; },
  async win(action) { return { ok: false, max: false, msg: '浏览器预览模式' }; }
};

async function call(method, ...args) {
  const impl = isDesktop() ? window.pywebview.api : DemoApi;
  if (!impl[method]) throw new Error('缺少接口 ' + method);
  return impl[method](...args);
}

/* ---------- 状态 ---------- */
let state = {
  tasks: [], hook: true, mutex: false, cfg: 'untitled', perf: { cpu: null, mem: null },
  injection: { mode: 'auto', state: '—', hardware: 'pending', error: '' }
};
let selectedId = null;
let signature = null;
let dialog = null;         // { id | null, key, interval, mode }
let waitingKey = false;
let hookBeforeDialog = true;
let delArmed = 0;

/* ---------- 渲染 ---------- */
function buildRows() {
  const list = $('#list');
  list.innerHTML = '';
  if (!state.tasks.length) {
    const empty = document.createElement('div');
    empty.className = 'empty';
    empty.innerHTML = `
      <div>
        <h3>还没有任务</h3>
        <p>选好一个按键与间隔，按下该键就会开始连点<br>再按一次停止</p>
      </div>
      <button class="btn solid" id="emptyAdd">＋ 新建任务</button>`;
    list.appendChild(empty);
    const etail = document.createElement('div');
    etail.className = 'tail';
    list.appendChild(etail);
    return;
  }
  state.tasks.forEach((t, i) => {
    const row = document.createElement('div');
    const on = t.enabled !== false;
    row.className = 'row' + (on ? '' : ' off');
    row.dataset.id = t.id;
    row.style.animationDelay = Math.min(i * 45, 360) + 'ms';
    const wide = labelOf(t.key).length > 3;
    row.innerHTML = `
      <span class="hole"></span>
      <span class="rkey ${wide ? 'sm' : ''}">${escapeHtml(labelOf(t.key))}</span>
      <span class="rnum">${t.interval}<em>MS</em></span>
      <span class="rmode">${t.mode === 'toggle' ? '开关' : '按压'}<i>${t.mode === 'toggle' ? 'TOGGLE' : 'HOLD'}</i></span>
      <span class="rstate">空闲</span>
      <button class="rsw ${on ? 'on' : ''}" type="button" data-sw
              title="单独启停这一项" aria-pressed="${on}">
        <span class="rsw-knob"></span>
      </button>`;
    list.appendChild(row);
  });

  const add = document.createElement('button');
  add.className = 'row-add';
  add.dataset.act = 'add';
  add.innerHTML = `
    <span class="hole"></span>
    <span class="plus">+</span>
    <span class="add-txt">新建任务 / 设置按键与间隔</span>
    <span class="add-k">N</span>`;
  list.appendChild(add);

  const tail = document.createElement('div');
  tail.className = 'tail';
  list.appendChild(tail);
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function paintRows() {
  const rows = $('#list').querySelectorAll('.row');
  rows.forEach((row) => {
    const t = state.tasks.find((x) => x.id === row.dataset.id);
    if (!t) return;
    const on = t.enabled !== false;
    const live = !!t.running && on;
    row.classList.toggle('off', !on);
    row.classList.toggle('live', live);
    row.classList.toggle('sel', t.id === selectedId);
    const sw = row.querySelector('.rsw');
    if (sw) {
      sw.classList.toggle('on', on);
      sw.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    const st = row.querySelector('.rstate');
    st.textContent = on ? (live ? '运行' : '空闲') : '停用';
    st.classList.toggle('live', live);
    st.classList.toggle('off', !on);
  });
}

function paintChrome() {
  const enabled = state.tasks.filter((t) => t.enabled !== false);
  const running = enabled.filter((t) => t.running);
  $('#mTotal').textContent = state.tasks.length;
  $('#mEnabled').textContent = enabled.length;
  $('#mActive').textContent = running.length;

  // 监听：全局状态牌 + 整页连带反应
  const on = !!state.hook;
  $('#hookBtn').classList.toggle('off', !on);
  $('#hookTxt').textContent = on ? '监听中' : '已暂停';
  $('#hookSub').textContent = on ? '按键即可触发连点' : '按键不会触发 / F8 恢复';
  document.querySelector('.win').classList.toggle('paused', !on);

  $('#mutexBtn').classList.toggle('on', state.mutex);

  // 注入方式：三段切换 + 状态点（橙 = 真的走了硬件驱动）
  const inj = state.injection || { mode: 'auto', state: '—', hardware: 'pending', error: '' };
  document.querySelectorAll('.inj-seg').forEach((b) => {
    const m = b.dataset.inj;
    const on = m === inj.mode;
    b.classList.toggle('on', on);
    b.classList.toggle('unavailable', m === 'hardware' && inj.hardware !== 'ready');
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
  const dot = $('#injDot');
  const hwReady = inj.hardware === 'ready';
  // 橙点 = 硬件驱动真的可用；空心 = 没装驱动/包里没带库
  dot.classList.toggle('hw', hwReady);
  dot.classList.toggle('err', !hwReady);
  const hwText = { ready: '驱动就绪', error: '驱动未就绪', missing: '缺少 interception', pending: '检测中' }[inj.hardware] || '—';
  $('#injBox').title = `当前注入：${inj.state || '—'}｜硬件：${hwText}`
    + (inj.error ? `\n${inj.error}` : '');

  const p = state.perf || {};
  $('#perf').textContent = `CPU ${p.cpu == null ? '--' : p.cpu.toFixed(1) + '%'} / MEM ${p.mem == null ? '--' : p.mem.toFixed(1) + 'M'}`;
  $('#cfgName').textContent = state.cfg || 'untitled';

  const hasSel = !!selectedId;
  $('#cmdEdit').disabled = !hasSel;
  $('#cmdDel').disabled = !hasSel;
}

function render() {
  const sig = state.tasks.map((t) => `${t.id}:${t.key}:${t.interval}:${t.mode}`).join('|');
  if (sig !== signature) {
    signature = sig;
    buildRows();
  }
  paintRows();
  paintChrome();
}

/* ---------- 轮询 ---------- */
let polling = true;
async function tick() {
  if (polling) {
    try {
      const s = await call('get_state');
      if (s && s.ok) { state = s; render(); }
    } catch (e) { /* 忽略瞬时错误 */ }
  }
  setTimeout(tick, 220);
}

/* ---------- 选择 ---------- */
function select(id) {
  selectedId = id;
  delArmed = 0;
  paintRows();
  paintChrome();
}
$('#list').addEventListener('click', (e) => {
  if (e.target.closest('.row-add') || e.target.closest('#emptyAdd')) { openDialog(null); return; }
  const sw = e.target.closest('.rsw');
  if (sw) {
    const row = sw.closest('.row');
    if (row) toggleEnabled(row.dataset.id);
    return;
  }
  const row = e.target.closest('.row');
  if (row) select(row.dataset.id === selectedId ? null : row.dataset.id);
});
$('#list').addEventListener('dblclick', (e) => {
  if (e.target.closest('.rsw')) return;
  const row = e.target.closest('.row');
  if (row) { select(row.dataset.id); openDialog(state.tasks.find((t) => t.id === row.dataset.id)); }
});

/* 单项启停：全局监听保持，只掐这一条 */
async function toggleEnabled(id, next) {
  const t = state.tasks.find((x) => x.id === id);
  if (!t) return;
  const target = typeof next === 'boolean' ? next : t.enabled === false;
  t.enabled = target;
  if (!target) t.running = false;
  paintRows();
  paintChrome();
  try {
    const r = await call('set_enabled', id, target);
    if (r && r.ok === false) { t.enabled = !target; paintRows(); paintChrome(); return; }
  } catch (err) { /* 以轮询状态为准 */ }
  toast((target ? '已启用 ' : '已停用 ') + labelOf(t.key), !target);
  refresh();
}

/* ---------- 弹层 ---------- */
function openDialog(task) {
  dialog = task
    ? { id: task.id, key: task.key, interval: task.interval, mode: task.mode }
    : { id: null, key: 'a', interval: 50, mode: 'toggle' };
  hookBeforeDialog = state.hook;
  call('set_hotkey_enabled', false).catch(() => {});
  if (state.hook) { call('set_hook', false).catch(() => {}); state.hook = false; paintChrome(); }

  $('#sheetTitle').textContent = task ? '编辑任务' : '新建任务';
  clearErr();
  syncDialog();
  $('#scrim').hidden = false;
  document.body.classList.add('modal');
  document.querySelectorAll('#quick button').forEach((b) => b.classList.remove('act'));
}

function syncDialog() {
  $('#keyTxt').textContent = labelOf(dialog.key);
  $('#keyBox').classList.remove('wait');
  $('#keyHint').textContent = waitingKey ? '按下任意键…' : '点击后按下任意键';
  $('#msInput').value = dialog.interval;
  document.querySelectorAll('#modes .mode').forEach((b) => b.classList.toggle('act', b.dataset.m === dialog.mode));
  document.querySelectorAll('#quick button').forEach((b) => b.classList.toggle('act', b.dataset.k === dialog.key));
}

function closeDialog(restoreHook = true) {
  $('#scrim').hidden = true;
  document.body.classList.remove('modal');
  waitingKey = false;
  dialog = null;
  call('set_hotkey_enabled', true).catch(() => {});
  if (restoreHook && hookBeforeDialog && !state.hook) {
    call('set_hook', true).then(() => { state.hook = true; paintChrome(); }).catch(() => {});
  }
}

$('#keyBox').addEventListener('click', () => {
  waitingKey = true;
  $('#keyBox').classList.add('wait');
  $('#keyTxt').textContent = '…';
  $('#keyHint').textContent = '按下任意键';
});
$('#keyBox').addEventListener('mousedown', (e) => {
  if (!waitingKey || e.button === 0 && !e.detail) return;
  if (!waitingKey) return;
  e.preventDefault();
  const map = { 0: 'mouse_left', 1: 'mouse_middle', 2: 'mouse_right' };
  if (map[e.button]) setKey(map[e.button]);
});
function showErr(msg) {
  const el = $('#sheetErr');
  el.textContent = msg;
  el.hidden = false;
}
function clearErr() { $('#sheetErr').hidden = true; }

function setKey(k) {
  if (k === 'f8') return showErr('F8 已用作监听快捷键');
  dialog.key = k;
  waitingKey = false;
  syncDialog();
}
$('#quick').addEventListener('click', (e) => {
  const b = e.target.closest('button');
  if (b) setKey(b.dataset.k);
});
$('#modes').addEventListener('click', (e) => {
  const b = e.target.closest('.mode');
  if (b) { dialog.mode = b.dataset.m; clearErr(); syncDialog(); }
});
$('#msInput').addEventListener('input', (e) => {
  clearErr();
  const v = parseInt(e.target.value || '0', 10);
  if (v > 0) dialog.interval = v;
});
$('#sheetClose').addEventListener('click', () => closeDialog());
$('#sheetCancel').addEventListener('click', () => closeDialog());
$('#scrim').addEventListener('mousedown', (e) => { if (e.target.id === 'scrim') closeDialog(); });

$('#sheetSave').addEventListener('click', async () => {
  const ms = parseInt($('#msInput').value || '0', 10);
  if (!dialog.key) return showErr('先选一个目标按键');
  if (!(ms >= 1 && ms <= 60000)) return showErr('间隔需要在 1 / 60000 毫秒之间');
  const wasEdit = !!dialog.id;
  const payload = { key: dialog.key, interval: ms, mode: dialog.mode };
  try {
    if (wasEdit) await call('update', dialog.id, payload.key, payload.interval, payload.mode);
    else {
      const r = await call('add', payload.key, payload.interval, payload.mode);
      if (r && r.ok === false) return toast(r.msg || '保存失败', true);
    }
    closeDialog();
    await refresh();
    toast(wasEdit ? '已更新 ' + labelOf(payload.key) : '已添加 ' + labelOf(payload.key));
    if (!wasEdit) select(state.tasks[state.tasks.length - 1].id);
  } catch (e) {
    toast(String(e.message || e), true);
  }
});

/* ---------- 工具条 ---------- */
document.querySelector('.bar-l').addEventListener('click', async (e) => {
  const b = e.target.closest('.cmd');
  if (!b) return;
  const act = b.dataset.act;
  if (act === 'add') return openDialog(null);
  if (act === 'edit') { const t = currentTask(); if (t) openDialog(t); return; }
  if (act === 'del') return tryDelete();
  if (act === 'export') {
    try {
      const r = await call('export_cfg');
      if (r.ok) { if (r.cfg) state.cfg = r.cfg; paintChrome(); toast('配置已保存'); }
      else if (r.msg) toast(r.msg, true);
    } catch (err) { toast(String(err.message || err), true); }
    return;
  }
  if (act === 'import') {
    try {
      const r = await call('import_cfg');
      if (r.ok) { await refresh(); toast('配置已载入'); }
      else if (r.msg) toast(r.msg, true);
    } catch (err) { toast(String(err.message || err), true); }
  }
});

$('#mutexBtn').addEventListener('click', async () => {
  state.mutex = !state.mutex;
  paintChrome();
  await call('set_mutex', state.mutex).catch(() => {});
});

/* ---------- 注入方式 ---------- */
document.querySelectorAll('.inj-seg').forEach((btn) => {
  btn.addEventListener('click', async () => {
    const mode = btn.dataset.inj;
    if (mode === (state.injection || {}).mode) return;
    state.injection = { ...(state.injection || {}), mode };
    paintChrome();
    const r = await call('set_injection', mode).catch(() => null);
    if (r && r.ok) {
      if (r.injection) state.injection = r.injection;
      paintChrome();
      if (mode === 'hardware' && r.injection && r.injection.hardware !== 'ready') {
        toast(r.injection.error || '未检测到 Interception 驱动');
      } else if (mode === 'winapi') {
        toast('强制系统模拟');
      } else if (mode === 'hardware') {
        toast('强制硬件驱动注入');
      }
    } else {
      toast((r && r.msg) || '切换失败');
      refresh();
    }
  });
});

/* ---------- 监听开关（顶部状态牌 / F8） ---------- */
let hookBusy = false;

async function toggleHook(next) {
  const target = typeof next === 'boolean' ? next : !state.hook;
  if (target === state.hook || hookBusy) return;
  hookBusy = true;
  state.hook = target;
  paintChrome();
  try {
    await call('set_hook', target);
  } catch (e) { /* 状态以轮询为准 */ }
  hookBusy = false;
  toast(target ? '监听已开启 / 按键即可触发' : '监听已暂停 / 按 F8 恢复', !target);
}

$('#hookBtn').addEventListener('click', () => toggleHook());

/* 全局 F8 由 Python 侧触发，这里只负责把界面拉回真实状态 */
window.__onHook = async (active) => {
  if (typeof active === 'boolean') {
    state.hook = active;
    if (!active) state.tasks.forEach((t) => (t.running = false));
    paintChrome();
    paintRows();
  }
  await refresh();
  toast(state.hook ? '监听已开启' : '监听已暂停', !state.hook);
};

function currentTask() { return state.tasks.find((t) => t.id === selectedId) || null; }

async function tryDelete() {
  const t = currentTask();
  if (!t) return;
  if (delArmed !== t.id) {
    delArmed = t.id;
    toast('再按一次 DEL 删除 ' + labelOf(t.key));
    return;
  }
  delArmed = 0;
  await call('remove', t.id);
  selectedId = null;
  await refresh();
  toast('已删除 ' + labelOf(t.key));
}

/* ---------- 窗口按钮 / 缩放 ---------- */
function setMaxGlyph(max) { $('#btnMax').classList.toggle('is-max', !!max); }

async function winAction(action) {
  try {
    const r = await call('win', action);
    if (r && r.ok === false) { toast('浏览器预览模式', true); return; }
    if (r && typeof r.max === 'boolean') setMaxGlyph(r.max);
  } catch (e) {
    toast('浏览器预览模式', true);
  }
}

$('#btnMin').addEventListener('click', () => winAction('min'));
$('#btnMax').addEventListener('click', () => winAction('max'));
$('#btnClose').addEventListener('click', () => winAction('close'));
$('.titlebar').addEventListener('dblclick', (e) => {
  if (e.target.closest('.wbtn')) return;
  winAction('max');
});

/* 无边框窗口没有系统边框：八向手柄把拖动交给 Python 原生缩放 */
document.querySelectorAll('.rz').forEach((el) => {
  el.addEventListener('mousedown', (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.stopPropagation();
    call('begin_resize', el.dataset.edge).catch(() => {});
  });
});

/* ---------- 键盘 ---------- */
window.addEventListener('keydown', (e) => {
  if (!$('#scrim').hidden) {
    if (waitingKey) {
      e.preventDefault();
      if (e.key === 'Escape') { waitingKey = false; syncDialog(); return; }
      const k = keyFromEvent(e);
      if (k) setKey(k);
      return;
    }
    if (e.key === 'Escape') { e.preventDefault(); closeDialog(); return; }
    if (e.key === 'Enter') { e.preventDefault(); $('#sheetSave').click(); return; }
    return;
  }
  if (e.key === 'F8') { e.preventDefault(); toggleHook(); return; }
  if (e.key === 'Escape') { e.preventDefault(); call('stop_all').then(refresh); toast('已停止全部任务'); return; }
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault();
    if (!state.tasks.length) return;
    const i = state.tasks.findIndex((t) => t.id === selectedId);
    const next = e.key === 'ArrowDown'
      ? Math.min(state.tasks.length - 1, i + 1)
      : Math.max(0, i <= 0 ? 0 : i - 1);
    select(state.tasks[next].id);
    return;
  }
  if (e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); tryDelete(); return; }
  if (e.key === 'n' || e.key === 'N') { e.preventDefault(); openDialog(null); return; }
  if (e.key === 'e' || e.key === 'E') { e.preventDefault(); const t = currentTask(); if (t) openDialog(t); return; }
  if (e.key === 'Enter') { const t = currentTask(); if (t) openDialog(t); }
});

document.addEventListener('contextmenu', (e) => e.preventDefault());

/* ---------- 提示 ---------- */
let toastTimer = 0;
function toast(msg, bad) {
  const el = $('#toast');
  el.textContent = msg;
  el.classList.toggle('bad', !!bad);
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 2200);
}

/* ---------- 启动 ---------- */
async function refresh() {
  const s = await call('get_state').catch(() => null);
  if (s && s.ok) { state = s; render(); }
}

let booted = false;
function boot() {
  if (booted) return;
  booted = true;
  render();
  tick();
  setTimeout(() => { if (!isDesktop()) toast('浏览器预览模式 / 演示数据'); }, 1200);
}

/* 调试句柄：不参与界面，只供自动化截图/排查使用 */
window.__punch = { openDialog, select, toggleEnabled, get state() { return state; }, refresh };

if (window.pywebview) boot();
else {
  window.addEventListener('pywebviewready', boot);
  boot();
}
