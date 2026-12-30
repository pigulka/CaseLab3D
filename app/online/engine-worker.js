/* CaseLab 3D online — silnik Python (Pyodide) w Web Workerze.
 * Uruchamia ten sam kod co lokalny serwer CaseLab Web (caselab_web_server.py),
 * ale bez sieci: żądania /api/... trafiają bezpośrednio do klasy Handler.
 * SCAD generuje caselab_core.headless_scad_engine (bajt w bajt jak desktop).
 */
import { loadPyodide } from "../vendor/pyodide/pyodide.mjs";

let py = null;
let projectsDir = "/caselab/web_projects";

const BOOT = `
import json, os, sys, zipfile
zipfile.ZipFile('/tmp/caselab.zip').extractall('/caselab')
sys.path.insert(0, '/caselab')
os.chdir('/caselab')
import caselab_web_server as S
from caselab_core import headless_scad_engine
S._ENGINE = headless_scad_engine

class _Online(S.Handler):
    def __init__(self, method, path, body):
        self.path = path
        self.command = method
        self._body = body
        self.out = None
        self.code = None
    def _request_allowed(self, *, mutating):
        return True
    def read_body_json(self):
        return self._body if self._body is not None else {}
    def send_json(self, payload, status=200):
        self.out = payload
        self.code = status
    def send_error(self, code, message=None, explain=None):
        self.out = {"error": message or "Błąd %s" % code}
        self.code = code

def online_http(method, path, body_json):
    body = json.loads(body_json) if body_json else None
    handler = _Online(method, path, body)
    if method == "GET" and not path.startswith("/api/"):
        return json.dumps({"status": 404, "data": {"error": "Nie znaleziono"}})
    getattr(handler, "do_" + method)()
    data = handler.out if handler.out is not None else {"error": "Nieznany endpoint"}
    return json.dumps({"status": handler.code or 404, "data": data}, ensure_ascii=False)

def online_scad(body_json):
    body = json.loads(body_json)
    project = body.get("project", body)
    part = str(body.get("part", "assembly"))
    fast = bool(body.get("fast_preview", False))
    code = S.generate_scad_via_core(project, part, fast)
    name = S.safe_name(str(project.get("name", "projekt")), "")
    return json.dumps({"code": code, "name": name, "part": part, "version": S.APP_VERSION}, ensure_ascii=False)
`;

// R9.14: wyjątek Pythona (np. ValueError z walidacji parametrów) pokazujemy
// jako jedno zdanie; pełny traceback zostaje w konsoli przeglądarki.
function errorText(err) {
  const msg = String((err && err.message) || err);
  if (!err || !err.type) return msg;
  console.error(msg);
  const lines = msg.trim().split("\n");
  return lines[lines.length - 1].replace(/^[A-Za-z_.]*(?:Error|Exception): /, "");
}

function syncfs(populate) {
  return new Promise((resolve) => py.FS.syncfs(populate, () => resolve()));
}

async function init(zipUrl) {
  postMessage({ progress: "Uruchamianie Pythona w przeglądarce…" });
  py = await loadPyodide({ indexURL: new URL("../vendor/pyodide/", import.meta.url).href });
  postMessage({ progress: "Pobieranie silnika CaseLab…" });
  const res = await fetch(zipUrl);
  if (!res.ok) throw new Error("Nie udało się pobrać caselab.zip (HTTP " + res.status + ")");
  py.FS.writeFile("/tmp/caselab.zip", new Uint8Array(await res.arrayBuffer()));
  // Projekty zapisane w wersji online trzymamy w IndexedDB przeglądarki.
  py.FS.mkdirTree(projectsDir);
  try {
    py.FS.mount(py.FS.filesystems.IDBFS, {}, projectsDir);
    await syncfs(true);
  } catch (err) {
    postMessage({ progress: "Zapis projektów tylko do końca sesji (brak IndexedDB)." });
  }
  postMessage({ progress: "Wczytywanie modułów CaseLab…" });
  await py.runPythonAsync(BOOT);
  return { version: py.runPython("S.APP_VERSION"), python: py.runPython("sys.version.split()[0]") };
}

self.onmessage = async (event) => {
  const { id, type } = event.data;
  try {
    let result;
    if (type === "init") {
      result = await init(event.data.zipUrl);
    } else if (type === "http") {
      const fn = py.globals.get("online_http");
      result = JSON.parse(fn(event.data.method, event.data.path, event.data.body ? JSON.stringify(event.data.body) : ""));
      fn.destroy();
      if (event.data.method === "POST" && event.data.path === "/api/save") await syncfs(false);
    } else if (type === "scad") {
      const fn = py.globals.get("online_scad");
      result = JSON.parse(fn(JSON.stringify(event.data.body || {})));
      fn.destroy();
    } else {
      throw new Error("Nieznane polecenie silnika: " + type);
    }
    postMessage({ id, ok: true, result });
  } catch (err) {
    postMessage({ id, ok: false, error: errorText(err) });
  }
};
