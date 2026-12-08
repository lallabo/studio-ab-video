// Avvio del motore su Kaggle con un tocco (API ufficiale "SaveKernel": salva e lancia il notebook).
import { Capacitor, CapacitorHttp } from "@capacitor/core";
import { getSettings } from "./store.js";

export const KERNEL_SLUG = "studio-ab-video-motore";

export function kernelUrl() {
  const s = getSettings();
  return s.kaggleUser ? `https://www.kaggle.com/code/${s.kaggleUser}/${KERNEL_SLUG}` : "https://www.kaggle.com/code";
}

async function notebookText() {
  const s = getSettings();
  const nb = await (await fetch("motore.ipynb")).json();
  const cfg = { HF_REPO: s.hfRepo, HF_TOKEN: s.hfToken, NTFY_TOPIC: s.ntfyTopic || "", IDLE_MIN: String(s.idleMin || 20), QUALITY: s.quality || "alta" };
  for (const c of nb.cells) {
    if (c.cell_type !== "code") continue;
    const src = Array.isArray(c.source) ? c.source.join("") : c.source;
    c.source = src.replace(/^CONFIG = .*# SABV_CONFIG$/m, `CONFIG = ${JSON.stringify(cfg)}  # SABV_CONFIG`);
    c.outputs = [];
  }
  return JSON.stringify(nb);
}

export async function startEngine() {
  const s = getSettings();
  if (!s.kaggleUser || !s.kaggleKey) throw new Error("Inserisci nome utente e chiave API di Kaggle nelle impostazioni.");
  const auth = s.kaggleKey.startsWith("KGAT_") ? `Bearer ${s.kaggleKey}` : `Basic ${btoa(`${s.kaggleUser}:${s.kaggleKey}`)}`;
  const body = {
    slug: `${s.kaggleUser}/${KERNEL_SLUG}`,
    newTitle: "Studio AB Video Motore",
    text: await notebookText(),
    language: "python",
    kernelType: "notebook",
    isPrivate: true,
    enableGpu: true,
    enableInternet: true,
    machineShape: "NvidiaTeslaT4",
  };
  const url = "https://api.kaggle.com/v1/kernels.KernelsApiService/SaveKernel";
  let status, data;
  if (Capacitor.isNativePlatform()) {
    const r = await CapacitorHttp.post({ url, headers: { Authorization: auth, "Content-Type": "application/json" }, data: body });
    status = r.status;
    data = r.data;
  } else {
    // dal browser del PC Kaggle può bloccare la richiesta (CORS): in quel caso si apre la pagina del notebook
    const r = await fetch(url, { method: "POST", headers: { Authorization: auth, "Content-Type": "application/json" }, body: JSON.stringify(body) });
    status = r.status;
    data = await r.json().catch(() => ({}));
  }
  if (typeof data === "string") {
    try { data = JSON.parse(data); } catch { /* testo semplice */ }
  }
  if (status >= 300 || data?.error) {
    const msg = data?.error?.message || (typeof data?.error === "string" ? data.error : "") || data?.message || `errore ${status}`;
    if (status === 401 || status === 403) throw new Error(`Kaggle rifiuta la chiave (${msg}). Controlla utente e chiave API.`);
    throw new Error(`Kaggle: ${msg}`);
  }
  return { url: data?.url ? `https://www.kaggle.com${data.url.startsWith("/") ? "" : "/"}${data.url}`.replace("https://www.kaggle.comhttps", "https") : kernelUrl(), version: data?.versionNumber };
}

export function openExternal(url) {
  window.open(url, "_blank");
}
