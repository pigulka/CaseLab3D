/* R9.0-015 — Mini3D Print Preview Guard
 *
 * Mini3D is a technical WebGL viewport embedded inside CaseLab. Browser-level
 * printing has no useful meaning here and, in a small embedded Chromium HWND,
 * Print Preview can become impossible to close. Therefore every normal entry
 * point into printing is blocked at the document boundary.
 */
(() => {
  "use strict";

  const params = new URLSearchParams(window.location.search || "");
  const embedId = String(params.get("embed_id") || "")
    .replace(/[^a-zA-Z0-9_-]/g, "")
    .slice(0, 32);

  function notifyBlocked(reason) {
    try {
      const info = document.getElementById("info");
      if (info) {
        info.textContent = "Drukowanie jest wyłączone w Mini3D (" + reason + ").";
      }
    } catch (_error) {}
  }

  function cancelEvent(event) {
    if (!event) return;
    try { event.preventDefault(); } catch (_error) {}
    try { event.stopImmediatePropagation(); } catch (_error) {}
    try { event.stopPropagation(); } catch (_error) {}
  }

  function blockPrintRequest(reason, event) {
    cancelEvent(event);
    notifyBlocked(reason || "zablokowano");
    return false;
  }

  // Browser shortcut. Capture phase is intentional: the guard runs before any
  // Mini3D interaction handler and before bubbling handlers in loaded modules.
  window.addEventListener("keydown", (event) => {
    const key = String(event && event.key || "").toLowerCase();
    if ((event.ctrlKey || event.metaKey) && key === "p") {
      blockPrintRequest("Ctrl+P", event);
    }
  }, true);

  // Chromium's page context menu contains "Print". Mini3D does not need a
  // browser context menu; right-button drag continues to work because it is
  // handled by mousedown/mousemove, not by the contextmenu event.
  document.addEventListener("contextmenu", (event) => {
    blockPrintRequest("menu przeglądarki", event);
  }, true);

  // Programmatic printing is disabled too. Keep this local to desktop_viewer;
  // documentation/report windows elsewhere in CaseLab may still print.
  const blockedPrint = () => blockPrintRequest("window.print()", null);
  try {
    Object.defineProperty(window, "print", {
      value: blockedPrint,
      writable: false,
      configurable: false,
    });
  } catch (_error) {
    try { window.print = blockedPrint; } catch (_ignored) {}
  }

  // Last-resort recovery path. Some Chromium accelerators may be handled at
  // browser level before page keydown. beforeprint is then our final signal.
  // Publish a marker in the native window title; EmbeddedWebViewer detects it
  // before its ordinary 5 s identity grace and restarts only Mini3D.
  window.addEventListener("beforeprint", (event) => {
    cancelEvent(event);
    notifyBlocked("Print Preview");
    try {
      document.title = "CaseLab3D Mini3D " + (embedId ? embedId + " " : "") + "print=blocked";
    } catch (_error) {}
  }, true);

  window.CaseLabMini3DPrintGuard = Object.freeze({
    blockPrintRequest,
  });
})();
