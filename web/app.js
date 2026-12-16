const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

const TOOLS = {
  nuclear: { t: "Nuclear search", s: "every module at once — identity, socials, infrastructure, leaks.", p: "handle, email, domain, ip, phone or image url" },
  agent: { t: "Shadow agent", s: "the agent plans the modules and pivots on its own.", p: "any lead" },
  username: { t: "Username", s: "130+ platforms, api-grade checks on the big ones.", p: "handle (no @)" },
  email: { t: "Email", s: "mx, deliverability, gravatar, breaches.", p: "name@domain.com" },
  phone: { t: "Phone number", s: "country, carrier, line type, leak lookup, pivots.", p: "+15551234567" },
  domain: { t: "Domain", s: "dns, rdap, certificate transparency, wayback.", p: "example.com" },
  ip: { t: "IP intel", s: "geo, asn, rdns, rdap, reputation.", p: "1.1.1.1" },
  image: { t: "Image / machine", s: "hashes, reverse pivots, ai vision.", p: "https://site.com/image.jpg" },
  darkweb: { t: "Dark web", s: "ahmia + duckduckgo onion + torch + intelx.", p: "keyword, email, handle or domain" },
  web: { t: "Web search", s: "runs the queries for real — search results, pdfs, github, pastes, socials.", p: "any string, handle, email, phone, domain" },
  discord: { t: "Discord", s: "user id → profile through your bot token, plus public lookups.", p: "user id" },
  whatsapp: { t: "WhatsApp", s: "number registration, chat link, third-party api if configured.", p: "+15551234567" },
  leaks: { t: "Leak databases", s: "leakcheck, dehashed, leakosint, breachdirectory, intelx + onion leak index.", p: "email, phone, handle or domain" },
  crypto: { t: "Crypto intel", s: "wallet balance, transactions, explorer pivots.", p: "btc or eth address" },
  social: { t: "Platform", s: "posts, reels, videos and comments.", p: "handle (no @)" },
};

let cur = { kind: "nuclear", plat: "", jid: null };
let timer = null, agentTimer = null, agentJid = null;
let isSetup = false, mode = "agent";
let SETDATA = null;
let map = null, marker = null;

async function api(path, opt = {}) {
  const r = await fetch(path, { cache: "no-store", headers: { "Content-Type": "application/json" }, credentials: "same-origin", ...opt });
  if (r.status === 401) { showGate(); throw new Error("locked"); }
  return r;
}

async function boot(attempt = 0) {
  try {
    const r = await fetch("/api/boot", { cache: "no-store", credentials: "same-origin" });
    if (!r.ok) throw new Error("boot " + r.status);
    const j = await r.json();
    isSetup = !j.has_op;
    if (j.ver) {
      const w = $("#wmver");
      if (w) w.textContent = "v" + j.ver + (j.build ? " · " + j.build : "");
    }
    const tf = $("#tfacode");
    if (tf) tf.classList.toggle("hide", !j.twofa);
    if (j.authed) enter(); else showGate();
  } catch (e) {
    if (attempt < 6) {
      setTimeout(() => boot(attempt + 1), 350);
      return;
    }
    isSetup = true;
    showGate();
    $("#gateErr").textContent = "can't reach the server — is it running?";
  }
}

function showGate() {
  const btn = $("#gateBtn");
  if (btn) btn.textContent = isSetup ? "enter" : "continue";
  $("#gate").classList.remove("hide");
  $("#app").classList.add("hide");
  $("#chatFab").classList.add("hide");
  $("#gateSub").textContent = isSetup ? "what should we call you?" : "welcome back — who are you?";
  $("#gateBtn").textContent = isSetup ? "enter" : "continue";
  $("#pw").placeholder = "your name";
  $("#gateErr").textContent = "";
  stopAll();
}

async function enter() {
  try {
    const j = await (await fetch("/api/boot", { cache: "no-store" })).json();
    if (j.name) {
      const el = document.querySelector(".uinfo b");
      if (el) el.textContent = j.name.toLowerCase();
      window.__op = j.name;
    }
  } catch (e) {}
  $("#gate").classList.add("hide");
  $("#app").classList.remove("hide");
  $("#chatFab").classList.remove("hide");
  loadStats(); loadRecent(); loadSettings();
}

$("#gateBtn").onclick = async () => {
  const name = $("#pw").value.trim();
  $("#gateErr").textContent = "";
  const code = ($("#tfacode")?.value || "").trim();
  const r = await fetch(isSetup ? "/api/setup" : "/api/login", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, code }),
  });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) { $("#gateErr").textContent = body.detail || "cannot connect"; return; }
  $("#pw").value = "";
  enter();
};
$("#pw").addEventListener("keydown", e => { if (e.key === "Enter") $("#gateBtn").click(); });
$("#logout").onclick = async () => { await fetch("/api/logout", { method: "POST" }); location.reload(); };

function go(view, navEl) {
  $$(".nav-item").forEach(x => x.classList.remove("on"));
  if (navEl) navEl.classList.add("on");
  $$(".view").forEach(v => v.classList.remove("on"));
  $("#view-" + view).classList.add("on");
  $("#crumb").textContent = navEl ? navEl.textContent.trim() : view;
}

$$(".nav-item").forEach(el => el.onclick = () => {
  const v = el.dataset.view;
  go(v, el);
  if (v === "tool") openTool(el.dataset.kind, el.dataset.plat || "");
  if (v === "history") loadHistory();
  if (v === "settings") loadSettings();
  if (v === "guide") renderGuide();
  if (v === "graph") loadGraph();
  if (v === "cases") loadCases();
  if (v === "watch") loadWatch();
  if (v === "plugins") loadPlugins();
  if (v === "home") { loadStats(); loadRecent(); }
  if (v === "geo") setTimeout(initMap, 120);
});

$$(".link").forEach(l => l.onclick = () => go("history", document.querySelector('.nav-item[data-view="history"]')));

function openTool(kind, plat) {
  const t = TOOLS[kind] || TOOLS.nuclear;
  cur = { kind, plat, jid: null };
  $("#toolTitle").textContent = plat ? t.t + " · " + plat : t.t;
  $("#toolSub").textContent = t.s;
  $("#toolInput").placeholder = t.p;
  $("#toolInput").value = "";
  $("#toolInput").focus();
  $("#imgDrop")?.classList.toggle("hide", kind !== "image");
  $("#progress").classList.add("hide");
  $("#results").innerHTML = `<div class="rcard"><div class="rcard-h"><span>ready</span><span class="note">${esc(kind)}</span></div><div class="empty">${esc(t.s)}</div></div>`;
  $("#crumb").textContent = plat ? t.t + " · " + plat : t.t;
}

/* home composer */
$$("#modeBtn, #modeBtn2").forEach(b => b.onclick = () => {
  mode = b.dataset.mode;
  $$("#modeBtn, #modeBtn2").forEach(x => x.classList.toggle("on", x === b));
});
$("#modeBtn").classList.add("on");

$("#leadRun").onclick = () => {
  const v = $("#leadBox").value.trim();
  if (!v) return;
  if (mode === "agent") {
    go("agent", document.querySelector('.nav-item[data-view="agent"]'));
    $("#leadBox").value = "";
    sendAgent(v);
  } else {
    $$(".nav-item").forEach(x => x.classList.remove("on"));
    const nav = document.querySelector('.nav-item[data-kind="nuclear"]');
    go("tool", nav); openTool("nuclear", "");
    $("#toolInput").value = v;
    run();
  }
};
$("#leadBox").addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("#leadRun").click(); } });

$("#agentSend").onclick = () => sendAgent($("#agentInput").value);
$("#agentInput").addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendAgent($("#agentInput").value); }
});
$("#chatReset").onclick = async () => {
  await api("/api/chat", { method: "POST", body: JSON.stringify({ reset: true }) });
  $("#agentThread").innerHTML = `<div class="bubble bot">fresh start. what are we looking for?</div>`;
};

$("#toolRun").onclick = run;
$("#toolInput").addEventListener("keydown", e => { if (e.key === "Enter") run(); });

async function startScan(kind, target) {
  const r = await api("/api/scan", { method: "POST", body: JSON.stringify({ kind, target }) });
  if (!r.ok) return null;
  return (await r.json()).id;
}

async function run() {
  const raw = $("#toolInput").value.trim();
  if (!raw) return;
  const target = cur.kind === "social" ? `${cur.plat}:${raw.replace(/^@/, "")}` : raw;
  stopAll();
  $("#results").innerHTML = "";
  $("#progress").classList.remove("hide");
  $("#pfill").style.width = "3%";
  $("#pct").textContent = "0%";
  $("#pnote").textContent = "starting";
  $("#plog").innerHTML = "";
  setLive("running");

  const jid = (crypto.randomUUID ? crypto.randomUUID().replace(/-/g, "") : String(Date.now()) + Math.random().toString(16).slice(2)).slice(0, 16);
  cur.jid = jid;

  let done = false;
  const paint = async () => {
    if (done) return;
    const r = await api("/api/scan/" + jid).catch(() => null);
    if (!r || !r.ok) return;
    const s = await r.json();
    $("#pfill").style.width = Math.max(3, s.pct || 0) + "%";
    $("#pct").textContent = (s.pct || 0) + "%";
    $("#pnote").textContent = s.note || "";
    const log = (s.log || []).slice(-6).map(l => `<div>${esc(l)}</div>`).join("");
    $("#plog").innerHTML = log;
    if (s.status !== "run") { done = true; stopAll(); await finishScan(s); }
  };
  timer = setInterval(paint, 700);

  try {
    const r = await api("/api/scan?wait=1", {
      method: "POST",
      body: JSON.stringify({ kind: cur.kind, target, fast: true, id: jid,
                             case_id: window.__case || null }),
    });
    const j = await r.json();
    if (!done) {
      const sr = await api("/api/scan/" + (j.id || jid));
      const s = await sr.json();
      done = true;
      stopAll();
      await finishScan(s);
    }
  } catch (e) {
    stopAll();
    $("#pnote").textContent = "request failed: " + e.message;
    setLive("failed");
  }
}

async function finishScan(s) {
  $("#pfill").style.width = "100%";
  $("#pct").textContent = "done";
  $("#pnote").textContent = s.status === "done" ? "complete" : (s.error || "failed");
  setLive(s.status === "done" ? "complete" : "failed");
  render(s, $("#results"));
  if (s.data && s.data.missing && s.data.missing.length) {
    toast("add keys for stronger results: <b>" + esc(s.data.missing[0]) + "</b>");
  }
  loadStats(); loadRecent();
}

function setLive(txt) {
  const el = $("#live");
  if (!el) return;
  el.classList.toggle("run", txt !== "idle");
  el.innerHTML = `<b></b> ${esc(txt)}`;
}

function stopAll() {
  if (timer) clearInterval(timer);
  timer = null;
  if (agentTimer) clearInterval(agentTimer);
  agentTimer = null;
}

function sendAgent(text) {
  text = (text || "").trim();
  if (!text) return;
  $("#agentInput").value = "";
  addBubble("me", text);
  const bubble = addBubble("bot", "");
  bubble.innerHTML = `<span class="typing"><i></i><i></i><i></i></span>`;
  const setStatus = (t) => { if (t) bubble.innerHTML = `<span class="status">${esc(t)}</span>`; };
  setLive("working");

  let since = 0;
  let reply = "";
  let streamed = "";
  let started = false;

  const finish = () => {
    bubble.classList.remove("streaming");
    bubble.innerHTML = "";
    bubble.textContent = reply || "(no answer)";
    setLive("idle");
    loadStats();
  };

  fetch("/api/chat/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    body: JSON.stringify({ message: text }),
  }).then(r => r.json()).then(j => {
    if (j.done) { reply = j.reply || ""; finish(); return; }
    const id = j.id;
    let fails = 0;
    const tick = async () => {
      try {
        const r = await fetch(`/api/chat/poll?id=${id}&since=${since}`, { cache: "no-store" });
        if (!r.ok) { reply = reply || "session lost — try again"; finish(); return; }
        fails = 0;
        const st = await r.json();
        since = st.next;
        for (const ev of st.events) {
          if (ev.t === "step") { if (!started) setStatus("› " + ev.v); }
          else if (ev.t === "pct") { if (!started) setStatus("› " + (ev.v >= 100 ? "finishing" : ev.v + "%")); }
          else if (ev.t === "tool") addBubble("trace", "→ " + ev.v, bubble);
          else if (ev.t === "token") {
            if (!started) { started = true; bubble.textContent = ""; bubble.classList.add("streaming"); }
            streamed += ev.v;
            bubble.textContent = streamed;
            const t = document.querySelector("#agentThread");
            if (t) t.scrollTop = t.scrollHeight;
          }
        }
        if (st.done) { reply = st.reply || ""; finish(); return; }
        setTimeout(tick, 600);
      } catch (e) {
        fails += 1;
        if (fails < 8) { setTimeout(tick, 1000); return; }
        reply = "connection lost — send it again";
        finish();
      }
    };
    setTimeout(tick, 400);
  }).catch(() => { reply = "cannot reach the server"; finish(); });
}

/* ---- wipe ---- */
$("#docBtn").onclick = async () => {
  const box = $("#docOut");
  box.innerHTML = `<div class="gi">testing dns · t.me · web search · tor · llm…</div>`;
  const r = await api("/api/doctor").catch(() => null);
  if (!r || !r.ok) { box.innerHTML = `<div class="gi">diagnostics failed</div>`; return; }
  const j = await r.json();
  box.innerHTML = j.checks.map(c =>
    `<div class="gi"><b style="color:${c.ok ? "#4ade80" : "#f87171"}">${c.ok ? "OK" : "FAIL"}</b> ${esc(c.name)} — ${esc(c.detail)}</div>`).join("");
};

$("#tfaBtn").onclick = async () => {
  const st = await (await api("/api/2fa/status").catch(() => new Response("{}"))).json().catch(() => ({}));
  const out = $("#tfaOut");
  if (st.enabled) {
    const code = prompt("enter current 6-digit code to disable 2fa");
    if (!code) return;
    const r = await api("/api/2fa/disable", { method: "POST", body: JSON.stringify({ code }) });
    out.innerHTML = r.ok ? "2fa disabled" : "wrong code";
    $("#tfaBtn").textContent = "enable 2fa";
    return;
  }
  const r = await api("/api/2fa/enable", { method: "POST", body: "{}" });
  if (!r.ok) { out.innerHTML = "failed"; return; }
  const j = await r.json();
  out.innerHTML = `secret: <b>${esc(j.secret)}</b><br>add it in your authenticator (google auth / aegis / 1password)` +
    `<br><span class="dim">or paste the otpauth link</span>`;
  $("#tfaBtn").textContent = "disable 2fa";
};

$("#seedBtn").onclick = async () => {
  const r = await api("/api/seed-defaults", { method: "POST", body: "{}" }).catch(() => null);
  if (!r || !r.ok) { toast("could not load defaults"); return; }
  const j = await r.json();
  toast("defaults loaded: <b>" + esc((j.set || []).join(", ") || "nothing missing") + "</b>");
  loadSettings();
};

$("#copyDiag").onclick = async () => {
  const parts = { ts: new Date().toISOString() };
  try { parts.build = await (await fetch("/api/build", { cache: "no-store" })).json(); } catch (e) {}
  try { parts.doctor = await (await fetch("/api/doctor", { cache: "no-store" })).json(); } catch (e) {}
  try { parts.logs = await (await fetch("/api/logs", { cache: "no-store" })).json(); } catch (e) {}
  parts.ua = navigator.userAgent;
  const txt = JSON.stringify(parts, null, 1);
  try { await navigator.clipboard.writeText(txt); toast("diagnostics copied — paste it to me"); }
  catch (e) {
    const w = window.open("", "_blank");
    if (w) { w.document.write("<pre>" + esc(txt) + "</pre>"); }
  }
};

$("#wipeBtn").onclick = async () => {
  const t = prompt("this deletes your name, every key and every scan.\ntype WIPE to confirm");
  if (t !== "WIPE") return;
  const r = await fetch("/api/wipe", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confirm: "WIPE" }),
  });
  if (r.ok) {
    toast("instance wiped — reloading");
    setTimeout(() => location.replace("/?fresh=" + Date.now()), 900);
  } else {
    toast("wipe refused: " + ((await r.json().catch(() => ({}))).detail || "denied"));
  }
};

/* ---- toasts ---- */
function toast(msg) {
  const box = $("#toasts");
  if (!box) return;
  const el = document.createElement("div");
  el.className = "toast";
  el.innerHTML = msg;
  box.appendChild(el);
  setTimeout(() => el.remove(), 8000);
}

/* ---- image drop in tool ---- */
const imgDrop = $("#imgDrop"), imgFile = $("#imgFile");
if (imgDrop) {
  imgDrop.onclick = () => imgFile.click();
  ["dragenter", "dragover"].forEach(e => imgDrop.addEventListener(e, ev => { ev.preventDefault(); imgDrop.classList.add("drag"); }));
  ["dragleave", "drop"].forEach(e => imgDrop.addEventListener(e, ev => { ev.preventDefault(); imgDrop.classList.remove("drag"); }));
  imgDrop.addEventListener("drop", ev => { if (ev.dataTransfer.files[0]) uploadImage(ev.dataTransfer.files[0]); });
  imgFile.onchange = () => { if (imgFile.files[0]) uploadImage(imgFile.files[0]); };
}
async function uploadImage(f) {
  const fd = new FormData();
  fd.append("file", f);
  toast("<b>" + f.name + "</b> uploaded — running image sweep");
  const r = await fetch("/api/upload", { method: "POST", body: fd, credentials: "same-origin" });
  if (!r.ok) { toast("upload failed"); return; }
  const j = await r.json();
  if (j.gps) toast("exif gps found: " + j.gps.lat + ", " + j.gps.lon);
  $("#toolInput").value = j.path;
  run();
}

/* ---- guide ---- */
async function renderGuide() {
  const r = await api("/api/settings").catch(() => null);
  const s = r && r.ok ? await r.json() : { schema: [], values: {} };
  const vals = s.values || {};
  let h = `<div class="guide-note"><b>how it works.</b> nothing here is simulated. every scan makes live requests. keys only unlock extra providers — missing ones are skipped, never faked.<br><br>
  count what you actually need: <b>AI key</b> for the agent · <b>Apify or YouTube</b> for social content · <b>one leak provider</b> for breach data · <b>SerpAPI</b> for image thumbnails. everything else is optional.</div>`;

  h += `<div class="guide-h">run order</div>`;
  [["1", "Home composer", "type a lead, pick Agent or Nuclear, hit ↑"],
   ["2", "Settings", "pick a preset, paste a key, save"],
   ["3", "Agent", "plans modules, runs them, then patterns + dossier"],
   ["4", "Export", "every sweep exports md or json"]].forEach(([n, a, b]) => {
    h += `<div class="guide-row"><b>${n}. ${esc(a)}</b><span>${esc(b)}</span></div>`;
  });

  h += `<div class="guide-h">tools</div>`;
  Object.values(TOOLS).forEach(t => {
    h += `<div class="guide-row"><b>${esc(t.t)}</b><span>${esc(t.s)}</span></div>`;
  });

  h += `<div class="guide-h">keys — what each one unlocks</div>`;
  (s.schema || []).forEach(g => {
    g.items.forEach(it => {
      const has = !!vals[it.k] && !String(vals[it.k]).startsWith("••");
      h += `<div class="guide-row"><b>${esc(it.l)} ${has ? "✓" : "·"}</b><span>${esc(it.h || "")}${it.u ? ` · <a href="${esc(it.u)}" target="_blank" rel="noopener" style="color:#c4b5fd">get it</a>` : ""}</span></div>`;
    });
  });

  h += `<div class="guide-h">opsec</div>`;
  [["tor", "start tor, set socks5h://127.0.0.1:9050, darkweb + onion leak index wake up"],
   ["passphrase", "scrypt hashed, one operator, session cookie 14 days"],
   ["login", "a name only. no password, no recovery code to lose."],
   ["data", "everything stays in shadow.db on this machine, nothing phones home"]].forEach(([a, b]) => {
    h += `<div class="guide-row"><b>${esc(a)}</b><span>${esc(b)}</span></div>`;
  });
  $("#guideBody").innerHTML = h;
}

window.__case = Number(localStorage.getItem("shadow_case") || 0) || null;
boot();
window.addEventListener("focus", () => {
  if (!$("#gate").classList.contains("hide")) window.__case = Number(localStorage.getItem("shadow_case") || 0) || null;
boot();
});
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && !$("#gate").classList.contains("hide")) window.__case = Number(localStorage.getItem("shadow_case") || 0) || null;
boot();
});

function cell(k, v) {
  const val = String(v ?? "");
  if (/^https?:\/\//.test(val)) return `<a href="${esc(val)}" target="_blank" rel="noopener">${esc(val)}</a>`;
  if (k === "dork") return `<a href="https://www.google.com/search?q=${encodeURIComponent(val)}" target="_blank" rel="noopener">${esc(val)}</a>`;
  return esc(val);
}

function primKey(rows) {
  for (const c of ["site", "source", "engine", "sub", "breach", "dork", "ptr", "title",
                   "content", "author", "name", "interest", "signal", "k"])
    if (rows[0][c] !== undefined) return c;
  return Object.keys(rows[0])[0];
}

function patternBlock(b) {
  return `<div class="rcard"><div class="rcard-h"><span>${esc(b.t)}</span><span class="note">${esc(b.note || "")}</span></div>` +
    (b.rows || []).map(r => `<div class="pat"><b>${esc(r.signal || "")}</b><span>${esc(r.detail || "")}</span><i class="${esc(r.confidence || "")}">${esc(r.confidence || "")}</i></div>`).join("") + `</div>`;
}

function imageBlock(b) {
  return `<div class="rcard"><div class="rcard-h"><span>${esc(b.t)}</span><span class="note">${esc(b.note || "")}</span></div><div class="imggrid">` +
    b.rows.map(r => `<a class="imgcell" href="${esc(r.link || r.thumb)}" target="_blank" rel="noopener"><img src="${esc(r.thumb)}" loading="lazy" onerror="this.style.display='none'"/><span>${esc(r.source || "")} ${esc(r.title || "")}</span></a>`).join("") +
    `</div></div>`;
}

function engineCard(b) {
  const btns = (b.rows || []).filter(r => r.engine && r.src);
  if (!btns.length) return card(b);
  return `<div class="rcard"><div class="rcard-h"><span>${esc(b.t)}</span><span class="note">${esc(b.note || "")}</span></div>
    <div class="engrow">` + btns.map(r =>
      `<button class="engbtn" data-engine="${esc(r.engine)}" data-src="${esc(r.src)}">${esc(r.engine)}</button>`).join("") +
    `</div><div id="engout"></div></div>`;
}

async function engineFetch(engine, src, box) {
  box.innerHTML = `<div class="gi">pulling from ${esc(engine)}…</div>`;
  const r = await api(`/api/image/engine?engine=${encodeURIComponent(engine)}&url=${encodeURIComponent(src)}`).catch(() => null);
  if (!r || !r.ok) { box.innerHTML = `<div class="gi">${esc(engine)} failed</div>`; return; }
  const j = await r.json();
  if (j.open) { window.open(j.open, "_blank"); box.innerHTML = `<div class="gi">${esc(engine)} opened in a new tab</div>`; return; }
  if (j.error && !(j.rows || []).length && !(j.images || []).length) {
    box.innerHTML = `<div class="gi">${esc(engine)}: ${esc(j.error)}</div>`;
    return;
  }
  let h = "";
  if (j.images && j.images.length) {
    h += `<div class="imggrid">` + j.images.map(x =>
      `<a class="imgcell" href="${esc(x.link || x.thumb)}" target="_blank" rel="noopener"><img src="${esc(x.thumb)}" loading="lazy" onerror="this.style.display='none'"/><span>${esc(x.source || "")} ${esc(x.title || "")}</span></a>`).join("") + `</div>`;
  }
  if (j.rows && j.rows.length) {
    h += `<table class="rtable">` + j.rows.slice(0, 20).map(x =>
      `<tr><td class="k">${esc(x.title || x.site || x.match || "")}</td><td class="v">${cell("url", x.url || x.onion || "")}</td></tr>`).join("") + `</table>`;
  }
  if (j.url) h += `<div class="actions"><a href="${esc(j.url)}" target="_blank" rel="noopener">open ${esc(engine)}</a></div>`;
  box.innerHTML = h || `<div class="gi">nothing from ${esc(engine)}</div>`;
}

function card(b) {
  const rows = (b.rows || []).filter(r => r && typeof r === "object" && Object.keys(r).length);
  if (/pattern/i.test(b.t)) return patternBlock(b);
  if (/^images?$/i.test((b.t || "").trim()) && rows.some(r => r.thumb)) return imageBlock(b);
  if (/engine buttons/i.test(b.t || "")) return engineCard(b);
  if (!rows.length) return `<div class="rcard"><div class="rcard-h"><span>${esc(b.t)}</span>${b.note ? `<span class="note">${esc(b.note)}</span>` : ""}</div><div class="empty">nothing found</div></div>`;
  const pk = primKey(rows);
  const body = `<table class="rtable">` + rows.map(r => {
    const left = r[pk] !== undefined ? r[pk] : "";
    const rest = Object.keys(r).filter(k => k !== pk && r[k] !== "" && r[k] !== null && r[k] !== undefined)
      .map(k => `<span class="dim">${esc(k)}</span> ${cell(k, r[k])}`).join("<br>");
    return `<tr><td class="k">${cell(pk, left)}</td><td class="v">${rest}</td></tr>`;
  }).join("") + `</table>`;
  return `<div class="rcard"><div class="rcard-h"><span>${esc(b.t)}</span>${b.note ? `<span class="note">${esc(b.note)}</span>` : ""}</div>${body}</div>`;
}

function render(s, target) {
  const d = s.data || {};
  const out = [];
  if (d.summary && d.summary.length) {
    out.push(`<div class="rcard"><div class="rcard-h"><span>key findings</span><span class="note">hits first</span></div>` +
      d.summary.map(x => `<div class="finding"><b>${esc(x.k)}</b><span>${esc(x.v)}</span></div>`).join("") + `</div>`);
  }
  if (d.llm && !String(d.llm).startsWith("skipped")) {
    out.push(`<div class="rcard"><div class="rcard-h"><span>analyst summary</span><span class="note">llm · ${esc(d.llm_model || "")}</span></div><div class="llm">${esc(d.llm)}</div></div>`);
  }
  if (d.pivots && d.pivots.length) {
    const rows = d.pivots.map(p => `<tr><td class="k">${esc(p.pivot)}</td><td class="v">${esc(p.why)}<br><span class="dim">${esc(p.how || "")} · conf ${esc(p.confidence)}</span></td></tr>`).join("");
    out.push(`<div class="rcard"><div class="rcard-h"><span>next pivots</span><span class="note">ranked</span></div><table class="rtable">${rows}</table></div>`);
  }
  (d.blocks || []).forEach(b => out.push(card(b)));
  if (s.error) out.push(`<div class="rcard"><div class="rcard-h"><span>error</span></div><div class="empty">${esc(s.error)}</div></div>`);
  const hasBlocked = (d.blocks || []).some(b => /blocked/i.test(b.t) && (b.rows || []).length);
  out.push(`<div class="actions">${hasBlocked ? `<button class="ghost" id="retryBlocked" data-id="${s.id}">retry blocked</button>` : ""}<a href="/api/scan/${s.id}/export?fmt=md">export md</a><a href="/api/scan/${s.id}/export?fmt=json">export json</a><a href="/api/report/pdf?scan=${s.id}">export pdf</a></div>`);
  target.innerHTML = out.join("");
  const rb = target.querySelector("#retryBlocked");
  if (rb) rb.onclick = async () => {
    rb.textContent = "retrying…";
    const r = await api(`/api/scan/${rb.dataset.id}/retry-blocked`, { method: "POST", body: "{}" }).catch(() => null);
    if (!r || !r.ok) { toast("retry failed"); rb.textContent = "retry blocked"; return; }
    const j = await r.json();
    toast(`retry: +${j.yes || 0} confirmed · +${j.maybe || 0} unverified · ${j.still || 0} still blocked`);
    const sr = await api("/api/scan/" + rb.dataset.id);
    render(await sr.json(), target);
  };
  target.querySelectorAll(".engbtn").forEach(btn => btn.onclick = () => {
    const box = document.getElementById("engout");
    if (box) engineFetch(btn.dataset.engine, btn.dataset.src, box);
  });
}

function stopAll() {
  if (timer) clearInterval(timer);
  timer = null;
  if (agentTimer) clearInterval(agentTimer);
  agentTimer = null;
}

/* ================= restored: bubbles, stats, history, geo, settings ================= */

function addBubble(kind, text, before) {
  const t = $("#agentThread");
  if (!t) return document.createElement("div");
  const el = document.createElement("div");
  el.className = "bubble " + kind;
  el.textContent = text;
  if (before && before.parentNode === t) t.insertBefore(el, before);
  else t.appendChild(el);
  t.scrollTop = 1e7;
  return el;
}

function addTrace(lines) {
  if (!lines || !lines.length) return;
  addBubble("trace", "→ " + lines.join("\n→ "));
}

async function loadStats() {
  const r = await api("/api/stats").catch(() => null);
  if (!r || !r.ok) return;
  const s = await r.json();
  const set = (id, v) => { const e = $(id); if (e) e.textContent = v; };
  set("#statTotal", s.total);
  set("#statSub", s.total ? `${s.today} today · ${s.week} this week` : "no searches yet");
  set("#statArch", s.archived);
  set("#statLive", `${s.live} live`);
  set("#statFind", s.findings ?? 0);
  set("#statToday", s.today);
  set("#statWeek", s.week);
  const bars = $("#bars");
  if (bars) {
    const last7 = (s.series30 || []).slice(-7);
    bars.innerHTML = last7.map(x => {
      const h = Math.max(4, Math.round(x.n / (s.peak || 1) * 100));
      const lab = ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"][(new Date(x.d + "T12:00:00")).getDay()];
      return `<div class="b ${x.n ? "has" : ""}"><i style="height:${h}%"></i><span>${lab}</span></div>`;
    }).join("");
  }
  const sp = $("#statProxy"); if (sp) sp.textContent = s.proxies ?? 0;
  const dots = $("#apiDots");
  if (dots && s.api_status) {
    const on = s.api_status.filter(x => x.ok).length;
    const sa = $("#statApi"); if (sa) sa.textContent = on + "/" + s.api_status.length;
    dots.innerHTML = s.api_status.map(x =>
      `<span class="apipill ${x.ok ? "ok" : "no"}"><i></i>${esc(x.name)}</span>`).join("");
  }
  const ks = $("#kindStats");
  if (ks) ks.innerHTML = Object.entries(s.by_kind || {}).sort((a,b)=>b[1]-a[1]).slice(0,8)
    .map(([k,v]) => `<span class="kchip">${esc(k)}<b>${v}</b></span>`).join("") || `<span class="kchip">no data</span>`;
}

async function loadRecent() {
  const r = await api("/api/scans").catch(() => null);
  if (!r || !r.ok) return;
  const list = (await r.json()).slice(0, 6);
  const el = $("#recent");
  if (!el) return;
  if (!list.length) { el.innerHTML = `<div class="empty">no sweeps yet — give me a lead</div>`; return; }
  el.innerHTML = list.map(x => `
    <div class="ritem" data-id="${x.id}">
      <span class="rkind">${esc(x.kind)}</span>
      <span class="rtgt">${esc(x.target)}</span>
      <span class="rst">${esc(x.status)}</span>
    </div>`).join("");
  $$(".ritem").forEach(n => n.onclick = () => openScan(n.dataset.id));
}

async function loadHistory() {
  const r = await api("/api/scans").catch(() => null);
  if (!r || !r.ok) return;
  const list = await r.json();
  const el = $("#hist");
  if (!el) return;
  if (!list.length) { el.innerHTML = `<div class="empty">no sweeps yet</div>`; return; }
  el.innerHTML = list.map(x => `
    <div class="hrow" data-id="${x.id}">
      <span class="rkind">${esc(x.kind)}</span>
      <span class="rtgt">${esc(x.target)}</span>
      <span class="st ${x.status}">${esc(x.status)}</span>
    </div>`).join("");
  $$(".hrow").forEach(n => n.onclick = () => openScan(n.dataset.id));
}

async function openScan(id) {
  const r = await api("/api/scan/" + id).catch(() => null);
  if (!r || !r.ok) return;
  const s = await r.json();
  if (s.kind === "agent") {
    go("agent", document.querySelector('.nav-item[data-view="agent"]'));
    sendAgent("summarise scan " + s.id);
    return;
  }
  const nav = document.querySelector(`.nav-item[data-kind="${s.kind}"]`) ||
              document.querySelector('.nav-item[data-kind="nuclear"]');
  go("tool", nav);
  openTool(s.kind, "");
  const ti = $("#toolInput"); if (ti) ti.value = s.target;
  cur.jid = s.id;
  $("#progress")?.classList.add("hide");
  const box = $("#results"); if (box) render(s, box);
}

/* geo */
let MAP = null, PIN = null;
function initMap() {
  if (MAP || typeof L === "undefined") return;
  const el = $("#map");
  if (!el) return;
  MAP = L.map("map", { zoomControl: true, worldCopyJump: true }).setView([20, 10], 2);
  L.tileLayer("https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
    attribution: "© Esri · OSM", maxZoom: 16,
  }).addTo(MAP);
  L.tileLayer("https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}", {
    maxZoom: 16, opacity: .9,
  }).addTo(MAP);
  setTimeout(() => MAP.invalidateSize(), 200);
}

function pin(lat, lon, label) {
  initMap();
  if (!MAP) return;
  MAP.setView([lat, lon], 11);
  if (PIN) MAP.removeLayer(PIN);
  PIN = L.circleMarker([lat, lon], { radius: 7, color: "#c4b5fd", weight: 2,
    fillColor: "#7c5cff", fillOpacity: .85 }).addTo(MAP);
  if (label) PIN.bindPopup(esc(label)).openPopup();
  reverse(lat, lon);
}

async function reverse(lat, lon) {
  const box = $("#geoInfo"); if (!box) return;
  box.innerHTML = `<div class="gi">resolving <b>${lat}, ${lon}</b> …</div>`;
  const r = await api(`/api/geo/reverse?lat=${lat}&lon=${lon}`).catch(() => null);
  let place = "unknown", addr = "";
  if (r && r.ok) { const j = await r.json(); place = j.place || "unknown"; addr = JSON.stringify(j.address || {}); }
  box.innerHTML = `<div class="gi"><b>${lat}, ${lon}</b></div><div class="gi">${esc(place)}</div>
    <div class="gi dim">${esc(addr).slice(0, 260)}</div>`;
}

const geoBtn = $("#geoGo");
if (geoBtn) geoBtn.onclick = async () => {
  const v = $("#geoCoord").value.trim();
  if (!v) return;
  const m = v.match(/^\s*(-?\d+\.?\d*)\s*[, ]\s*(-?\d+\.?\d*)\s*$/);
  if (m) { pin(parseFloat(m[1]), parseFloat(m[2])); return; }
  const r = await api("/api/geo/search?q=" + encodeURIComponent(v)).catch(() => null);
  if (!r || !r.ok) return;
  const j = await r.json();
  if (j.lat) pin(parseFloat(j.lat), parseFloat(j.lon), j.name);
};

const dropEl = $("#drop"), fileEl = $("#fileIn");
async function handleFile(f) {
  const fd = new FormData(); fd.append("file", f);
  const gi = $("#geoInfo"); if (gi) gi.innerHTML = `<div class="gi">reading exif…</div>`;
  const r = await fetch("/api/upload", { method: "POST", body: fd, credentials: "same-origin" });
  if (!r.ok) { if (gi) gi.innerHTML = `<div class="gi">upload failed</div>`; return; }
  const j = await r.json();
  if (j.gps) {
    pin(j.gps.lat, j.gps.lon, f.name);
    gi.insertAdjacentHTML("afterbegin", `<div class="gi">gps exif found · alt ${j.gps.alt ?? "?"}</div>`);
  } else if (gi) {
    initMap();
    gi.innerHTML = `<div class="gi"><b>${esc(f.name)}</b> · ${j.bytes} bytes</div>
      <div class="gi">no gps in exif — reading the picture itself…</div>`;
    try {
      const gr = await api("/api/geo/from_image", { method: "POST",
        body: JSON.stringify({ path: j.path }) }).catch(() => null);
      if (gr && gr.ok) {
        const g = await gr.json();
        if (g.lat && g.lon) {
          pin(parseFloat(g.lat), parseFloat(g.lon), g.place || "estimated");
          gi.insertAdjacentHTML("afterbegin",
            `<div class="gi">estimated (${esc(g.confidence)}): <b>${esc(g.place || "")}</b>` +
            (g.why ? ` — ${esc(g.why)}` : "") + `</div>`);
        } else if (g.error) {
          gi.insertAdjacentHTML("afterbegin", `<div class="gi">${esc(g.error)}</div>`);
        }
      }
      const r2 = await api("/api/scan?wait=1", { method: "POST",
        body: JSON.stringify({ kind: "image", target: j.path, fast: true }) });
      const jj = await r2.json();
      const sr = await api("/api/scan/" + jj.id);
      const sc = await sr.json();
      const blocks = (sc.data && sc.data.blocks) || [];
      const vision = blocks.find(b => /ai vision/i.test(b.t));
      const yan = blocks.find(b => /yandex matches/i.test(b.t));
      let h = `<div class="gi"><b>${esc(f.name)}</b> · no gps metadata</div>`;
      if (vision && vision.rows && vision.rows[0]) {
        h += `<div class="gi">ai read:<br>${esc(String(vision.rows[0].analysis || vision.rows[0].v || "")).slice(0, 600)}</div>`;
      }
      if (yan && yan.rows && yan.rows.length) {
        h += `<div class="gi">top matches (often contain the place):</div>` +
          yan.rows.slice(0, 6).map(x => `<div class="gi dim">${esc(x.title || x.site || "")}</div>`).join("");
      }
      h += `<div class="gi">found a city or landmark above? type "lat, lon" or the place name to pin it.</div>`;
      gi.innerHTML = h;
    } catch (e) {
      gi.innerHTML += `<div class="gi">image read failed</div>`;
    }
  }
}
if (dropEl) {
  dropEl.onclick = () => fileEl.click();
  ["dragenter","dragover"].forEach(e => dropEl.addEventListener(e, ev => { ev.preventDefault(); dropEl.classList.add("drag"); }));
  ["dragleave","drop"].forEach(e => dropEl.addEventListener(e, ev => { ev.preventDefault(); dropEl.classList.remove("drag"); }));
  dropEl.addEventListener("drop", ev => { if (ev.dataTransfer.files[0]) handleFile(ev.dataTransfer.files[0]); });
}
if (fileEl) fileEl.onchange = () => { if (fileEl.files[0]) handleFile(fileEl.files[0]); };

const imgDropEl = $("#imgDrop"), imgFileEl = $("#imgFile");
async function uploadImage(f) {
  const fd = new FormData(); fd.append("file", f);
  toast("<b>" + f.name + "</b> uploaded — running image sweep");
  const r = await fetch("/api/upload", { method: "POST", body: fd, credentials: "same-origin" });
  if (!r.ok) { toast("upload failed"); return; }
  const j = await r.json();
  if (j.gps) toast("exif gps: " + j.gps.lat + ", " + j.gps.lon);
  $("#toolInput").value = j.path;
  run();
}
if (imgDropEl) {
  imgDropEl.onclick = () => imgFileEl.click();
  ["dragenter","dragover"].forEach(e => imgDropEl.addEventListener(e, ev => { ev.preventDefault(); imgDropEl.classList.add("drag"); }));
  ["dragleave","drop"].forEach(e => imgDropEl.addEventListener(e, ev => { ev.preventDefault(); imgDropEl.classList.remove("drag"); }));
  imgDropEl.addEventListener("drop", ev => { if (ev.dataTransfer.files[0]) uploadImage(ev.dataTransfer.files[0]); });
}
if (imgFileEl) imgFileEl.onchange = () => { if (imgFileEl.files[0]) uploadImage(imgFileEl.files[0]); };

/* settings save */
const saveBtn = $("#saveSet");
if (saveBtn) saveBtn.onclick = async () => {
  const nm = ($("#opName")?.value || "").trim();
  if (nm) {
    await fetch("/api/login", { method: "POST", headers: { "Content-Type": "application/json" },
      credentials: "same-origin", body: JSON.stringify({ name: nm }) }).catch(() => {});
    const el = document.querySelector(".uinfo b"); if (el) el.textContent = nm.toLowerCase();
  }
  const body = {};
  $$("#setgroups input, #setgroups select").forEach(i => {
    const v = i.value.trim();
    if (v && !v.includes("••")) body[i.dataset.k] = v;
  });
  const r = await api("/api/settings", { method: "POST", body: JSON.stringify(body) });
  const msg = $("#saveMsg");
  if (msg) { msg.textContent = r.ok ? `saved ${Object.keys(body).length} fields` : "save failed"; setTimeout(() => msg.textContent = "", 3500); }
  loadSettings();
};

const chatFabEl = $("#chatFab"), chatCloseEl = $("#chatClose"), chatSendEl = $("#chatSend"), chatInputEl = $("#chatInput");
if (chatFabEl) chatFabEl.onclick = () => { go("agent", document.querySelector('.nav-item[data-view="agent"]')); setTimeout(() => $("#agentInput")?.focus(), 60); };
if (chatCloseEl) chatCloseEl.onclick = () => $("#chat")?.classList.add("hide");
if (chatSendEl) chatSendEl.onclick = () => { const v = $("#chatInput")?.value; if (v) { $("#chatInput").value = ""; sendAgent(v); } };
if (chatInputEl) chatInputEl.addEventListener("keydown", e => { if (e.key === "Enter") { const v = e.target.value; if (v) { e.target.value = ""; sendAgent(v); } } });

/* settings rendering */
async function loadSettings() {
  const r = await api("/api/settings").catch(() => null);
  if (!r || !r.ok) return;
  const data = await r.json();
  SETDATA = data;
  const vals = data.values || {};
  const out = [];
  (data.schema || []).forEach(g => {
    let presets = "";
    if (g.g === "ai") {
      presets = `<div class="presets">` + (data.presets || []).map(p =>
        `<button class="preset" data-base="${esc(p.base)}" data-model="${esc(p.model)}">${esc(p.label)}</button>`).join("") + `</div>`;
    }
    const items = g.items.map(it => {
      const val = vals[it.k] || "";
      const isSecret = it.s === 1 || it.k.includes("key") || it.k.includes("token");
      const control = it.opts
        ? `<select data-k="${it.k}">` + it.opts.map(o =>
            `<option value="${esc(o)}" ${String(val) === o ? "selected" : ""}>${esc(o)}</option>`).join("") + `</select>`
        : `<input data-k="${it.k}" placeholder="${esc(it.ph || "")}" value="${esc(val)}" ${isSecret ? 'type="password"' : ""}/>`;
      return `<div class="sitem">
        <label><span class="dotc ${val ? "on" : ""}"></span>${esc(it.l)}
          ${it.h ? `<span style="color:#4a4a54;font-weight:400;text-transform:none;letter-spacing:0">— ${esc(it.h)}</span>` : ""}
          ${it.u ? `<a href="${esc(it.u)}" target="_blank" rel="noopener">get key ↗</a>` : ""}
        </label>${control}</div>`;
    }).join("");
    out.push(`<div class="setgroup"><div class="setgroup-h"><b>${esc(g.title)}</b><span>${esc(g.desc)}</span></div>${presets}<div class="setgrid">${items}</div></div>`);
  });
  const box = $("#setgroups");
  if (box) box.innerHTML = out.join("");
  const nm = $("#opName");
  if (nm) {
    try {
      const b = await (await fetch("/api/boot", { cache: "no-store" })).json();
      if (b.name) nm.value = b.name;
    } catch (e) {}
  }
  $$(".preset").forEach(b => b.onclick = () => {
    $$(".preset").forEach(x => x.classList.remove("on"));
    b.classList.add("on");
    const base = document.querySelector('input[data-k="llm_base"]');
    const model = document.querySelector('input[data-k="llm_model"]');
    if (base) base.value = b.dataset.base;
    if (model) model.value = b.dataset.model;
    const msg = $("#saveMsg");
    if (msg) { msg.textContent = "preset selected — add your key then save"; setTimeout(() => msg.textContent = "", 4000); }
  });
}


/* ---------------- v2: graph, cases, watch, plugins ---------------- */

async function loadGraph() {
  const r = await api("/api/graph").catch(() => null);
  if (!r || !r.ok) return;
  const g = await r.json();
  const st = g.stats || {};
  const box = $("#gStats");
  if (box) box.innerHTML = `
    <div class="card"><div class="card-h"><span>Nodes</span></div><div class="big">${st.nodes ?? 0}</div></div>
    <div class="card"><div class="card-h"><span>Edges</span></div><div class="big">${st.edges ?? 0}</div></div>
    <div class="card"><div class="card-h"><span>Evidence</span></div><div class="big">${st.evidence ?? 0}</div></div>`;
  const list = $("#gNodes");
  if (list) list.innerHTML = (g.nodes || []).map(n =>
    `<div class="ritem" data-node="${n.id}"><span class="rkind">${esc(n.type)}</span>
      <span class="rtgt">${esc(n.value)}</span><span class="rst">${Number(n.confidence).toFixed(2)}</span></div>`).join("")
    || `<div class="empty">empty — run a scan first</div>`;
  $$("#gNodes .ritem").forEach(el => el.onclick = async () => {
    const rr = await api("/api/graph?node=" + el.dataset.node);
    const d = await rr.json();
    const n = d.node || {};
    const rows = (d.neighbors || []).map(x =>
      `<div class="pat"><b>${esc(x.rel)}</b><span>${esc(x.dir)} · ${esc(x.type)} ${esc(x.value)}</span><i>${Number(x.confidence).toFixed(2)}</i></div>`).join("");
    $("#gNodes").innerHTML = `<div class="rcard"><div class="rcard-h"><span>${esc(n.type)}: ${esc(n.value)}</span></div>${rows || '<div class="empty">no edges</div>'}</div>`;
  });
}

const gEx = $("#gExpand");
if (gEx) gEx.onclick = async () => {
  const seed = $("#gSeed").value.trim();
  if (!seed) return;
  toast("expanding graph from <b>" + esc(seed) + "</b>");
  await api("/api/graph/expand", { method: "POST", body: JSON.stringify({ seed, budget: 5 }) });
  setTimeout(loadGraph, 1500);
};
const gR = $("#gRefresh");
if (gR) gR.onclick = loadGraph;

async function loadCases() {
  const r = await api("/api/cases").catch(() => null);
  if (!r || !r.ok) return;
  const list = await r.json();
  $("#caseList").innerHTML = list.map(c =>
    `<div class="hrow" data-case="${c.id}"><span class="rkind">case</span><span class="rtgt">${esc(c.name)}</span>
      <span class="st">${c.n} nodes</span></div>`).join("") || `<div class="empty">no cases yet</div>`;
  $$("#caseList .hrow").forEach(el => el.onclick = () => {
    window.__case = Number(el.dataset.case);
    localStorage.setItem("shadow_case", String(window.__case));
    toast("active case set — new scans attach to it");
  });
}
const cAdd = $("#caseAdd");
if (cAdd) cAdd.onclick = async () => {
  const name = $("#caseName").value.trim();
  if (!name) return;
  await api("/api/cases", { method: "POST", body: JSON.stringify({ name }) });
  $("#caseName").value = "";
  loadCases();
};

async function loadWatch() {
  const r = await api("/api/watch").catch(() => null);
  if (!r || !r.ok) return;
  const list = await r.json();
  $("#watchList").innerHTML = list.map(w =>
    `<div class="hrow" data-id="${w.id}"><span class="rkind">${esc(w.kind)}</span>
      <span class="rtgt">${esc(w.target)}</span><span class="st">every ${w.every_hours}h</span></div>`).join("")
    || `<div class="empty">nothing watched</div>`;
  const n = await api("/api/notifications").catch(() => null);
  if (n && n.ok) {
    const ns = await n.json();
    $("#notifList").innerHTML = ns.map(x => `<div class="pat"><b>alert</b><span>${esc(x.text)}</span></div>`).join("")
      || `<div class="empty">no alerts</div>`;
  }
}
const wAdd = $("#watchAdd");
if (wAdd) wAdd.onclick = async () => {
  const target = $("#watchTarget").value.trim();
  if (!target) return;
  await api("/api/watch", { method: "POST", body: JSON.stringify({ target, kind: $("#watchKind").value }) });
  $("#watchTarget").value = "";
  loadWatch();
};

async function loadPlugins() {
  const r = await api("/api/plugins").catch(() => null);
  if (!r || !r.ok) return;
  const list = await r.json();
  $("#pluginList").innerHTML = list.map(p =>
    `<div class="hrow"><span class="rkind">plugin</span><span class="rtgt">${esc(p.name)} — ${esc(p.desc)}</span>
      <span class="st">${esc(p.target)}</span></div>`).join("") || `<div class="empty">no plugins</div>`;
}
