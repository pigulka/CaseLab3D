/* CaseLab 3D online — warstwa zastępująca lokalny serwer CaseLab Web.
 * Ładowana przed app.js. Przechwytuje fetch('/api/...') i EventSource('/api/events'):
 *   - większość endpointów obsługuje prawdziwy kod serwera w Pyodide (engine-worker.js),
 *   - SCAD/STL: SCAD z silnika CaseLab, STL z OpenSCAD-WASM (openscad-worker.js),
 *   - funkcje wymagające komputera (wybór openscad.exe, paczki ZIP, PNG) zwracają komunikat.
 */
(() => {
  "use strict";
  const BASE = new URL("./", document.currentScript.src);
  const DOWNLOAD_URL = "https://github.com/pigulka/CaseLab3D";
  const OFFLINE_ONLY = "Ta funkcja działa w wersji na komputer (CaseLab 3D z GitHuba).";

  // ---------- nakładka ładowania ----------
  const overlay = document.createElement("div");
  overlay.id = "caselabOnlineOverlay";
  overlay.innerHTML =
    '<div class="clo-box"><div class="clo-spin"></div><b>CaseLab 3D online</b>' +
    '<span id="caselabOnlineStage">Przygotowanie…</span>' +
    '<small>Pierwsze uruchomienie pobiera ok. 25 MB (Python i OpenSCAD działają w Twojej przeglądarce, bez serwera).</small></div>';
  const style = document.createElement("style");
  style.textContent =
    "#caselabOnlineOverlay{position:fixed;inset:0;z-index:99999;display:flex;align-items:center;justify-content:center;background:rgba(15,23,42,.72);font:14px system-ui,sans-serif;color:#0f172a}" +
    "#caselabOnlineOverlay .clo-box{background:#fff;border-radius:14px;padding:26px 30px;max-width:420px;display:flex;flex-direction:column;gap:8px;align-items:center;text-align:center;box-shadow:0 20px 60px rgba(0,0,0,.35)}" +
    "#caselabOnlineOverlay small{color:#475569}" +
    "#caselabOnlineOverlay .clo-spin{width:34px;height:34px;border-radius:50%;border:4px solid #cbd5e1;border-top-color:#2563eb;animation:clo 0.9s linear infinite}" +
    "@keyframes clo{to{transform:rotate(360deg)}}" +
    "#caselabOnlineBar{position:fixed;right:190px;top:11px;z-index:9999;background:rgba(15,23,42,.55);color:#e2e8f0;font:12px system-ui,sans-serif;padding:6px 10px;border-radius:8px;border:1px solid rgba(148,163,184,.35)}" +
    "#caselabOnlineBar a{color:#93c5fd}" +
    "@media (max-width:1100px){#caselabOnlineBar{top:auto;bottom:34px;right:10px}}";
  document.head.appendChild(style);
  const showOverlay = () => { if (!overlay.isConnected) document.body.appendChild(overlay); };
  if (document.body) showOverlay(); else document.addEventListener("DOMContentLoaded", showOverlay);
  const stage = (text) => { const el = document.getElementById("caselabOnlineStage"); if (el) el.textContent = text; };

  // ---------- silnik Python ----------
  const engine = new Worker(new URL("engine-worker.js", BASE), { type: "module" });
  let seq = 0;
  const pending = new Map();
  engine.onmessage = (event) => {
    const msg = event.data;
    if (msg.progress) { stage(msg.progress); return; }
    const entry = pending.get(msg.id);
    if (!entry) return;
    pending.delete(msg.id);
    if (msg.ok) entry.resolve(msg.result); else entry.reject(new Error(msg.error));
  };
  const engineCall = (payload) => new Promise((resolve, reject) => {
    const id = ++seq;
    pending.set(id, { resolve, reject });
    engine.postMessage({ id, ...payload });
  });
  const ready = engineCall({ type: "init", zipUrl: new URL("caselab.zip", BASE).href }).then((info) => {
    overlay.remove();
    const bar = document.createElement("div");
    bar.id = "caselabOnlineBar";
    bar.innerHTML = 'CaseLab online · Python ' + info.python + ' w przeglądarce · <a href="' + DOWNLOAD_URL + '" target="_blank" rel="noopener">wersja na komputer</a>';
    document.body.appendChild(bar);
    return info;
  }).catch((err) => {
    stage("Nie udało się uruchomić silnika: " + err.message);
    throw err;
  });

  // ---------- OpenSCAD (WASM) ----------
  let scadWorker = null;
  let scadSeq = 0;
  const scadPending = new Map();
  function openscadWorker() {
    if (scadWorker) return scadWorker;
    scadWorker = new Worker(new URL("openscad-worker.js", BASE), { type: "module" });
    scadWorker.onmessage = (event) => {
      const msg = event.data;
      const entry = scadPending.get(msg.id);
      if (!entry) return;
      scadPending.delete(msg.id);
      if (msg.ok) entry.resolve(msg.stl); else entry.reject(new Error(msg.error));
    };
    return scadWorker;
  }
  const renderStl = (code) => new Promise((resolve, reject) => {
    const id = ++scadSeq;
    scadPending.set(id, { resolve, reject });
    openscadWorker().postMessage({ id, code });
  });
  function cancelOpenscad() {
    if (scadWorker) scadWorker.terminate();
    scadWorker = null;
    for (const entry of scadPending.values()) entry.reject(new Error("Anulowano"));
    scadPending.clear();
  }

  // ---------- pliki do pobrania ----------
  const blobUrls = new Map();
  function makeDownload(name, data, type) {
    const url = URL.createObjectURL(new Blob([data], { type }));
    blobUrls.set(url, name);
    return url;
  }
  window.caselabDownload = (url, filename) => {
    if (typeof url === "string" && url.startsWith("blob:")) {
      const a = document.createElement("a");
      a.href = url;
      a.download = filename || blobUrls.get(url) || "caselab";
      document.body.appendChild(a);
      a.click();
      a.remove();
      return;
    }
    location.href = url;
  };

  // ---------- zadania renderowania (jak RENDER_JOBS w serwerze) ----------
  const jobs = new Map();
  const publicJob = (job) => { const { promise, ...rest } = job; return { ...rest, elapsed: (Date.now() - job.created_ms) / 1000, server_time: Date.now() / 1000 }; };
  function startJob(body) {
    if ([...jobs.values()].some((j) => j.status === "queued" || j.status === "running")) {
      return { status: 409, data: { error: "Eksport już trwa. Zaczekaj na wynik albo anuluj bieżący eksport." } };
    }
    const part = String(body.part || "body");
    const job = { job_id: Math.random().toString(16).slice(2) + Date.now().toString(16), status: "running",
      stage: "Przygotowanie pełnej geometrii CaseLab", part, fast_preview: !!body.fast_preview, created_ms: Date.now() };
    jobs.set(job.job_id, job);
    job.promise = (async () => {
      try {
        const scad = await engineCall({ type: "scad", body });
        if (job.status === "cancelled") return;
        job.stage = "OpenSCAD (WebAssembly) liczy bryłę";
        const stl = await renderStl(scad.code);
        if (job.status === "cancelled") return;
        const filename = (scad.name || "projekt") + "_" + scad.part + ".stl";
        Object.assign(job, { status: "done", stage: "Gotowe", filename, url: makeDownload(filename, stl, "model/stl"),
          elapsed_total: (Date.now() - job.created_ms) / 1000 });
      } catch (err) {
        if (job.status !== "cancelled") Object.assign(job, { status: "error", stage: "Błąd", error: err.message });
      }
    })();
    return { status: 200, data: { ok: true, job_id: job.job_id, part } };
  }

  // ---------- routing /api ----------
  async function route(path, method, body) {
    await ready;
    if (path === "/api/status") {
      const info = await ready;
      return { status: 200, data: { ok: true, version: "online (" + info.version + ")", openscad: "OpenSCAD WebAssembly (w przeglądarce)",
        openscad_ok: true, openscad_version: "OpenSCAD WASM", engine_ok: true, engine_error: "" } };
    }
    if (path === "/api/render/start") return startJob(body || {});
    if (path.startsWith("/api/render/status/")) {
      const job = jobs.get(path.split("/").pop());
      return job ? { status: 200, data: publicJob(job) } : { status: 404, data: { error: "Nie znaleziono zadania renderowania" } };
    }
    if (path === "/api/render/cancel") {
      const job = jobs.get(String((body || {}).job_id || ""));
      if (!job) return { status: 404, data: { error: "Nie znaleziono zadania" } };
      job.status = "cancelled"; job.stage = "Anulowano"; cancelOpenscad();
      return { status: 200, data: { ok: true } };
    }
    if (path === "/api/stl") {
      const started = startJob(body || {});
      if (started.status !== 200) return started;
      const job = jobs.get(started.data.job_id);
      await job.promise;
      return { status: job.status === "done" ? 200 : 500, data: { ...publicJob(job), ok: job.status === "done" } };
    }
    if (path === "/api/scad") {
      const scad = await engineCall({ type: "scad", body: body || {} });
      const filename = (scad.name || "projekt") + ".scad";
      return { status: 200, data: { ok: true, filename, url: makeDownload(filename, scad.code, "text/plain") } };
    }
    if (path.startsWith("/api/export/") && method === "POST") return { status: 400, data: { ok: false, error: OFFLINE_ONLY } };
    if (path.startsWith("/api/openscad/")) return { status: 400, data: { ok: false, error: "W wersji online OpenSCAD działa w przeglądarce — nie trzeba go wskazywać." } };
    if (path === "/api/desktop/arrow") return { status: 400, data: { ok: false, error: OFFLINE_ONLY } };
    return engineCall({ type: "http", method, path, body });
  }

  const realFetch = window.fetch.bind(window);
  window.fetch = async (input, init = {}) => {
    const raw = typeof input === "string" ? input : input.url;
    const url = new URL(raw, location.href);
    if (url.origin !== location.origin || !url.pathname.startsWith("/api/")) return realFetch(input, init);
    const method = String(init.method || (typeof input !== "string" && input.method) || "GET").toUpperCase();
    let body = null;
    if (init.body) { try { body = JSON.parse(init.body); } catch (err) { body = null; } }
    try {
      const { status, data } = await route(url.pathname + url.search, method, body);
      return new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json; charset=utf-8" } });
    } catch (err) {
      return new Response(JSON.stringify({ error: err.message }), { status: 500, headers: { "Content-Type": "application/json" } });
    }
  };

  // Strumień zdarzeń serwera nie istnieje — wszystko dzieje się lokalnie.
  const RealEventSource = window.EventSource;
  window.EventSource = function (url, config) {
    if (String(url).includes("/api/events")) {
      const target = new EventTarget();
      target.readyState = 1;
      target.close = () => { target.readyState = 2; };
      target.onerror = null;
      return target;
    }
    return new RealEventSource(url, config);
  };
})();
