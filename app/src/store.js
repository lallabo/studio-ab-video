// Collegamento all'archivio Hugging Face (coda, file, stato del motore) e impostazioni locali.
import { uploadFiles, listFiles, createRepo, whoAmI, deleteFiles } from "@huggingface/hub";

const KEY = "sabv.settings.v1";
const DEFAULTS = {
  hfToken: "",
  hfRepo: "",
  kaggleUser: "",
  kaggleKey: "",
  ntfyTopic: "",
  idleMin: 20,
  quality: "alta",
  contacts: ["Studio AB di Antonella Bottelli", "info@studioabadvisory.it · www.studioabadvisory.it", "Tel. 351 398 5413"],
  outroTitle: "Contattaci",
  logoPos: "tr",
  hasLogo: false,
};

export function getSettings() {
  try {
    return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) || "{}") };
  } catch {
    return { ...DEFAULTS };
  }
}
export function saveSettings(patch) {
  const s = { ...getSettings(), ...patch };
  localStorage.setItem(KEY, JSON.stringify(s));
  return s;
}
export function isConfigured() {
  const s = getSettings();
  return !!(s.hfToken && s.hfRepo);
}

const repo = () => ({ type: "dataset", name: getSettings().hfRepo });
const cred = () => ({ accessToken: getSettings().hfToken });

// ---------------------------------------------------------------- configurazione iniziale
export async function connect(token) {
  const me = await whoAmI({ accessToken: token });
  const name = `${me.name}/studioab-video`;
  try {
    await createRepo({ repo: { type: "dataset", name }, accessToken: token, visibility: "private" });
  } catch (e) {
    if (!/already|exist|409|conflict/i.test(String(e?.message || e))) throw e;
  }
  if (!getSettings().ntfyTopic) saveSettings({ ntfyTopic: "studioab-" + randomId(14) });
  return saveSettings({ hfToken: token, hfRepo: name, hfUser: me.name });
}

export function randomId(n = 6) {
  const a = "abcdefghijkmnpqrstuvwxyz23456789";
  const b = crypto.getRandomValues(new Uint8Array(n));
  return [...b].map((x) => a[x % a.length]).join("");
}

export function newJobId() {
  const d = new Date();
  const p = (x) => String(x).padStart(2, "0");
  return `${d.getUTCFullYear()}${p(d.getUTCMonth() + 1)}${p(d.getUTCDate())}-${p(d.getUTCHours())}${p(d.getUTCMinutes())}${p(d.getUTCSeconds())}-${randomId(4)}`;
}

// ---------------------------------------------------------------- file
export async function put(files, title) {
  // files: [{path, content: Blob}]
  await uploadFiles({ repo: repo(), ...cred(), files, commitTitle: title || "app" });
}
export async function putJson(path, data, title) {
  await put([{ path, content: new Blob([JSON.stringify(data, null, 1)], { type: "application/json" }) }], title);
}
export async function getBlob(path) {
  const s = getSettings();
  const url = `https://huggingface.co/datasets/${s.hfRepo}/resolve/main/${path.split("/").map(encodeURIComponent).join("/")}`;
  const r = await fetch(url, { headers: { Authorization: `Bearer ${s.hfToken}` } });
  if (!r.ok) throw new Error(`File non disponibile (${r.status})`);
  return r.blob();
}
export async function getJson(path) {
  // evita la cache del browser per i file che cambiano (stato, battito)
  const s = getSettings();
  const url = `https://huggingface.co/datasets/${s.hfRepo}/resolve/main/${path}?t=${Date.now()}`;
  const r = await fetch(url, { headers: { Authorization: `Bearer ${s.hfToken}` }, cache: "no-store" });
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(`Archivio: errore ${r.status}`);
  return r.json();
}
export async function ls(path) {
  const out = [];
  try {
    for await (const f of listFiles({ repo: repo(), ...cred(), path, expand: false })) out.push(f);
  } catch (e) {
    if (/404|not found|does not exist/i.test(String(e?.message || e))) return []; // cartella ancora vuota
    throw e;
  }
  return out;
}
export async function remove(paths, title) {
  if (!paths.length) return;
  await deleteFiles({ repo: repo(), ...cred(), paths, commitTitle: title || "elimina" });
}

// ---------------------------------------------------------------- cache locale dei JSON immutabili
const jobCache = new Map(Object.entries(JSON.parse(localStorage.getItem("sabv.jobs") || "{}")));
function persistJobs() {
  localStorage.setItem("sabv.jobs", JSON.stringify(Object.fromEntries(jobCache)));
}
export function rememberJob(job) {
  jobCache.set(job.id, job);
  persistJobs();
}
export function forgetJob(id) {
  jobCache.delete(id);
  persistJobs();
}

const statusCache = new Map(); // id -> {oid, data}
export async function listJobs() {
  const [jobs, statuses] = await Promise.all([ls("jobs"), ls("status")]);
  const st = new Map(statuses.map((f) => [f.path.slice(7, -5), f]));
  const out = [];
  await Promise.all(
    jobs
      .filter((f) => f.path.endsWith(".json"))
      .map(async (f) => {
        const id = f.path.slice(5, -5);
        let job = jobCache.get(id);
        if (!job) {
          job = (await getJson(f.path)) || { id };
          jobCache.set(id, job);
        }
        let status = { state: "queued", stage: "In coda" };
        const sf = st.get(id);
        if (sf) {
          const c = statusCache.get(id);
          if (c && c.oid === sf.oid) status = c.data;
          else {
            status = (await getJson(sf.path)) || status;
            statusCache.set(id, { oid: sf.oid, data: status });
          }
        }
        out.push({ ...job, id, status });
      })
  );
  persistJobs();
  return out.sort((a, b) => (a.id < b.id ? 1 : -1));
}

export async function submitJob(job, inputs) {
  // inputs: [{key, name, blob}] -> caricati in inputs/<id>/
  const files = inputs.map((i) => ({ path: `inputs/${job.id}/${i.name}`, content: i.blob }));
  files.push({ path: `jobs/${job.id}.json`, content: new Blob([JSON.stringify(job, null, 1)], { type: "application/json" }) });
  await put(files, `nuovo video ${job.id}`);
  rememberJob(job);
}

export async function cancelJob(id) {
  await putJson(`cancel/${id}.json`, { ts: new Date().toISOString() }, `annulla ${id}`);
}

export async function deleteJob(job) {
  const id = job.id;
  const [jobs, st, cancel, inputs, outputs] = await Promise.all([
    ls("jobs"), ls("status"), ls("cancel"), ls(`inputs/${id}`), ls(`outputs/${id}`),
  ]);
  const exist = new Set([...jobs, ...st, ...cancel].map((f) => f.path));
  const all = [...inputs, ...outputs].filter((f) => f.type === "file").map((f) => f.path);
  for (const p of [`jobs/${id}.json`, `status/${id}.json`, `cancel/${id}.json`]) if (exist.has(p)) all.push(p);
  await remove(all, `elimina ${id}`);
  forgetJob(id);
}

// ---------------------------------------------------------------- avatar
export async function listAvatars() {
  const files = await ls("avatars");
  const dirs = files.filter((f) => f.type === "directory").map((f) => f.path);
  const metas = await Promise.all(dirs.map((d) => getJson(`${d}/meta.json`).catch(() => null)));
  return metas.filter(Boolean).sort((a, b) => (a.created < b.created ? 1 : -1));
}
export async function saveAvatar(meta, photos, voice) {
  const files = photos.map((p, i) => ({ path: `avatars/${meta.id}/foto${i + 1}.jpg`, content: p }));
  meta.photos = files.map((f) => f.path);
  if (voice) {
    const ext = voice.type.includes("mp4") || voice.type.includes("m4a") ? "m4a" : voice.type.includes("ogg") ? "ogg" : voice.type.includes("wav") ? "wav" : voice.type.includes("mpeg") ? "mp3" : "webm";
    meta.voice = `avatars/${meta.id}/voce.${ext}`;
    files.push({ path: meta.voice, content: voice });
  }
  files.push({ path: `avatars/${meta.id}/meta.json`, content: new Blob([JSON.stringify(meta, null, 1)], { type: "application/json" }) });
  await put(files, `avatar ${meta.name}`);
}
export async function deleteAvatar(id) {
  const fs = await ls(`avatars/${id}`);
  await remove(fs.map((f) => f.path), `elimina avatar ${id}`);
}

// ---------------------------------------------------------------- motore
export async function heartbeat() {
  return getJson("engine/heartbeat.json");
}
export async function stopEngine() {
  await putJson("engine/stop.json", { ts: new Date().toISOString() }, "spegni motore");
}

// ---------------------------------------------------------------- libreria musicale (brani creati con «Musica»)
export async function listMusic() {
  return (await ls("brand/musica")).filter((f) => f.type === "file" && /\.(mp3|wav|m4a)$/i.test(f.path));
}
