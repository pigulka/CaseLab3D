/* CaseLab 3D online — OpenSCAD (WebAssembly) w osobnym Web Workerze.
 * Każdy render dostaje świeżą instancję (callMain działa raz na instancję).
 * Czcionki Liberation (SIL OFL 1.1) są potrzebne do napisów text().
 */
import { createOpenSCAD } from "../vendor/openscad/openscad.js";

const FONT_FILES = ["LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf"];
let fontCache = null;

async function fonts() {
  if (fontCache) return fontCache;
  fontCache = await Promise.all(FONT_FILES.map(async (name) => {
    const res = await fetch(new URL("../vendor/fonts/" + name, import.meta.url));
    return [name, new Uint8Array(await res.arrayBuffer())];
  }));
  return fontCache;
}

self.onmessage = async (event) => {
  const { id, code } = event.data;
  const log = [];
  try {
    const openscad = await createOpenSCAD({ print: (t) => log.push(t), printErr: (t) => log.push(t) });
    const inst = openscad.getInstance();
    inst.FS.mkdirTree("/fonts");
    for (const [name, bytes] of await fonts()) inst.FS.writeFile("/fonts/" + name, bytes);
    inst.FS.writeFile("/fonts/fonts.conf",
      '<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><dir>/fonts</dir></fontconfig>');
    if (inst.ENV) inst.ENV.FONTCONFIG_FILE = "/fonts/fonts.conf";
    inst.FS.writeFile("/input.scad", code);
    let rc = 0;
    try {
      rc = inst.callMain(["/input.scad", "--enable=manifold", "-o", "/output.stl"]);
    } catch (err) {
      rc = (err && typeof err.status === "number") ? err.status : 1;
    }
    let stl = null;
    try { stl = inst.FS.readFile("/output.stl"); } catch (err) { stl = null; }
    if (!stl || !stl.length) {
      const tail = log.filter((l) => /ERROR|WARNING|error/i.test(l)).slice(-12).join("\n");
      throw new Error("OpenSCAD nie utworzył pliku STL (kod " + rc + ").\n" + tail);
    }
    postMessage({ id, ok: true, stl }, [stl.buffer]);
  } catch (err) {
    postMessage({ id, ok: false, error: String((err && err.message) || err), log: log.slice(-30) });
  }
};
