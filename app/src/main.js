import "./style.css";
import { Capacitor } from "@capacitor/core";
import * as S from "./store.js";
import { startEngine, kernelUrl, openExternal } from "./kaggle.js";
import { PROMPT_LIBRARY } from "./prompts.js";

// ============================================================ modelli di prompt (classificati come su Shorty)
function promptPicker(onUse) {
  const cats = PROMPT_LIBRARY;
  const catSel = h("select", {}, cats.map((c, i) => h("option", { value: i }, `${c.nome} (${c.brief.length})`)));
  const subSel = h("select");
  const briefSel = h("select");
  const preview = h("p", { class: "hint" });
  const paintBrief = () => {
    const c = cats[catSel.value];
    const b = c.brief[briefSel.value] || c.brief[0];
    preview.textContent = b ? `${b.durata} s · ${b.formato} — ${b.prompt}` : "";
  };
  const paintCat = () => {
    const c = cats[catSel.value];
    subSel.replaceChildren(...c.sottocategorie.map((t) => h("option", { value: t }, t)));
    briefSel.replaceChildren(...c.brief.map((b, i) => h("option", { value: i }, `${b.titolo} · ${b.durata} s`)));
    paintBrief();
  };
  catSel.onchange = paintCat;
  briefSel.onchange = paintBrief;
  paintCat();
  const use = h("button", { class: "btn ghost small", type: "button", onclick: () => {
    const c = cats[catSel.value];
    const b = c.brief[briefSel.value];
    const tipo = c.sottocategorie.length > 1 || c.sottocategorie[0] !== "Generale" ? `Tipo: ${subSel.value}. ` : "";
    onUse({ ...b, testo: `${tipo}${b.prompt} Durata circa ${b.durata} secondi, formato ${b.formato}.` });
    toast("Modello inserito: puoi modificarlo ✓");
  } }, "Usa questo modello");
  return h("details", { class: "card" }, h("summary", {}, h("b", {}, "Modelli di prompt"), h("span", { class: "hint" }, " — 270 esempi pronti, divisi per esigenza")),
    field("Categoria", catSel), field("Tipo", subSel), field("Video", briefSel), preview, use);
}

// ============================================================ utilità DOM
// replaceChildren che ignora null/false (permette figli condizionali)
const _rc = Element.prototype.replaceChildren;
Element.prototype.replaceChildren = function (...k) { return _rc.apply(this, k.flat(Infinity).filter((x) => x != null && x !== false)); };
function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2).toLowerCase(), v);
    else if (k === "html") el.innerHTML = v;
    else if (k in el && typeof v !== "string") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat(Infinity)) if (c != null && c !== false) el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return el;
}
const $ = (sel, root = document) => root.querySelector(sel);

function toast(msg, kind = "") {
  const t = h("div", { class: `toast ${kind}` }, msg);
  document.body.append(t);
  requestAnimationFrame(() => t.classList.add("in"));
  setTimeout(() => { t.classList.remove("in"); setTimeout(() => t.remove(), 300); }, kind === "err" ? 5200 : 2600);
}

function sheet(title, body, { onClose } = {}) {
  const close = () => { wrap.classList.remove("in"); setTimeout(() => wrap.remove(), 250); onClose?.(); };
  const wrap = h("div", { class: "sheet" },
    h("div", { class: "sheet-bar" }, h("button", { class: "icon-btn", onclick: close, "aria-label": "Indietro" }, "‹"), h("h2", {}, title)),
    h("div", { class: "sheet-body" }, body));
  document.body.append(wrap);
  requestAnimationFrame(() => wrap.classList.add("in"));
  return { close, el: wrap };
}

async function busy(btn, label, fn) {
  const old = btn.textContent;
  btn.disabled = true;
  btn.textContent = label;
  try { return await fn(); } finally { btn.disabled = false; btn.textContent = old; }
}

function ago(iso) {
  if (!iso) return "";
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return "adesso";
  if (s < 3600) return `${Math.round(s / 60)} min fa`;
  if (s < 86400) return `${Math.round(s / 3600)} h fa`;
  return new Date(iso).toLocaleDateString("it-IT", { day: "numeric", month: "short" });
}

// ============================================================ immagini e audio
async function compressImage(file, max = 2560, quality = 0.92) {
  const bmp = await createImageBitmap(file, { imageOrientation: "from-image" }).catch(() => null);
  if (!bmp) return file;
  const s = Math.min(1, max / Math.max(bmp.width, bmp.height));
  const c = document.createElement("canvas");
  c.width = Math.round(bmp.width * s);
  c.height = Math.round(bmp.height * s);
  c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
  return new Promise((r) => c.toBlob((b) => r(b || file), "image/jpeg", quality));
}

async function thumbDataUrl(blob, size = 160) {
  const bmp = await createImageBitmap(blob);
  const s = size / Math.min(bmp.width, bmp.height);
  const c = document.createElement("canvas");
  c.width = c.height = size;
  const w = bmp.width * s, hh = bmp.height * s;
  c.getContext("2d").drawImage(bmp, (size - w) / 2, (size - hh) / 3, w, hh);
  return c.toDataURL("image/jpeg", 0.8);
}

/** Campo per scegliere immagini con anteprima. */
function imagePicker({ multiple = false, max = 8, label = "Scegli immagine", hint = "", withMeta } = {}) {
  const items = []; // {blob, url, meta}
  const grid = h("div", { class: "pick-grid" });
  const input = h("input", { type: "file", accept: "image/*", multiple, hidden: true });
  const add = h("button", { class: "pick-add", type: "button", onclick: () => input.click() }, h("span", { class: "plus" }, "+"), h("span", {}, label));
  input.addEventListener("change", async () => {
    for (const f of [...input.files].slice(0, max - items.length)) {
      const blob = await compressImage(f);
      items.push({ blob, url: URL.createObjectURL(blob), meta: withMeta ? withMeta.defaults() : null });
    }
    input.value = "";
    render();
  });
  function render() {
    grid.replaceChildren(
      ...items.map((it, i) => h("div", { class: "pick-item" },
        h("img", { src: it.url }),
        multiple && items.length > 1 ? h("span", { class: "pick-num" }, i + 1) : null,
        h("button", { class: "pick-del", type: "button", onclick: () => { items.splice(i, 1); render(); } }, "×"),
        withMeta ? withMeta.render(it.meta) : null)),
      items.length < (multiple ? max : 1) ? add : null);
  }
  render();
  return { el: h("div", {}, grid, input, hint ? h("p", { class: "hint" }, hint) : null), items };
}

/** Registratore vocale (o caricamento di un file audio). */
function audioRecorder({ prompt = "" } = {}) {
  let blob = null, rec = null, chunks = [], timer = null, t0 = 0;
  const time = h("span", { class: "rec-time" }, "0:00");
  const player = h("audio", { controls: true, hidden: true });
  const btn = h("button", { class: "btn rec", type: "button" }, "● Registra");
  const file = h("input", { type: "file", accept: "audio/*", hidden: true });
  const up = h("button", { class: "btn ghost", type: "button", onclick: () => file.click() }, "Carica un file audio");
  const set = (b) => { blob = b; player.src = URL.createObjectURL(b); player.hidden = false; };
  file.addEventListener("change", () => file.files[0] && set(file.files[0]));
  btn.addEventListener("click", async () => {
    if (rec) { rec.stop(); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      const type = ["audio/webm;codecs=opus", "audio/mp4", "audio/webm"].find((t) => MediaRecorder.isTypeSupported?.(t)) || "";
      rec = new MediaRecorder(stream, type ? { mimeType: type } : {});
      chunks = [];
      rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
      rec.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        clearInterval(timer);
        set(new Blob(chunks, { type: rec.mimeType || "audio/webm" }));
        rec = null;
        btn.textContent = "● Registra di nuovo";
        btn.classList.remove("on");
      };
      rec.start(500);
      t0 = Date.now();
      timer = setInterval(() => { const s = Math.round((Date.now() - t0) / 1000); time.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; }, 500);
      btn.textContent = "■ Ferma";
      btn.classList.add("on");
    } catch (e) {
      toast("Microfono non disponibile: consenti l'accesso al microfono o carica un file.", "err");
    }
  });
  return {
    el: h("div", { class: "recorder" }, prompt ? h("blockquote", { class: "read-me" }, prompt) : null,
      h("div", { class: "row" }, btn, time, up), player, file),
    get blob() { return blob; },
  };
}

// ============================================================ campi di modulo
const field = (label, input, hint) => h("label", { class: "field" }, h("span", { class: "lbl" }, label), input, hint ? h("span", { class: "hint" }, hint) : null);

function segmented(options, value, onChange) {
  let cur = value;
  const el = h("div", { class: "seg" });
  const render = () => el.replaceChildren(...options.map(([v, l]) => h("button", { type: "button", class: v === cur ? "on" : "", onclick: () => { cur = v; render(); onChange?.(v); } }, l)));
  render();
  return { el, get value() { return cur; }, set(v) { cur = v; render(); } };
}

function select(options, value) {
  const el = h("select", {}, options.map(([v, l]) => h("option", { value: v, selected: v === value }, l)));
  return el;
}

function toggle(label, on = false, onChange) {
  const inp = h("input", { type: "checkbox", checked: on, onchange: () => onChange?.(inp.checked) });
  return { el: h("label", { class: "toggle" }, inp, h("span", { class: "track" }), h("span", {}, label)), get value() { return inp.checked; }, set(v) { inp.checked = !!v; } };
}

// Formati in alta definizione (1080 righe): orizzontale, verticale, 4:3, quadrato
const FORMATS = [["16:9", "1920×1080 orizzontale"], ["9:16", "1080×1920 verticale"], ["4:3", "1440×1080 (4:3)"], ["1:1", "1080×1080 quadrato"]];
const FORMAT_MAP = { "21:9": "16:9", "4:5": "1:1", "3:4": "4:3" };
const DURATIONS = [["5", "5 s"], ["10", "10 s"], ["15", "15 s"], ["20", "20 s"], ["25", "25 s"], ["30", "30 s"]];

function chips(options, selected = []) {
  const cur = new Set(selected);
  const el = h("div", { class: "seg" });
  const paint = () => el.replaceChildren(...options.map(([v, l]) => h("button", { type: "button", class: cur.has(v) ? "on" : "", onclick: () => { cur.has(v) ? cur.delete(v) : cur.add(v); paint(); } }, l)));
  paint();
  return { el, get value() { return [...cur]; } };
}
const MOVES = [
  ["drone_avanti", "Drone in avanti"], ["drone_orbita", "Drone in orbita"], ["dolly_in", "Avvicinamento lento"],
  ["dolly_out", "Allontanamento (rivela)"], ["panoramica", "Panoramica sx → dx"], ["gru", "Gru che sale"],
  ["interno", "Camminata negli interni"], ["giorno_notte", "Dal giorno alla sera"], ["vita", "Scena viva (vento, nuvole)"],
];
const ACTIONS = [["indica", "Indica l'edificio"], ["cammina", "Cammina verso la camera"], ["panorama", "Ammira lo spazio"], ["benvenuto", "Gesto di benvenuto"], ["parla", "Parla in camera"]];

// ============================================================ stato globale
const state = { tab: "crea", avatars: null, jobs: [], hb: null, timer: null };

async function loadAvatars(force = false) {
  if (!S.isConfigured()) return [];
  if (!state.avatars || force) state.avatars = await S.listAvatars();
  return state.avatars;
}

// ============================================================ sezioni comuni dei moduli
function voiceSection({ required = false, avatarId = null, defaultMode = "none" } = {}) {
  const body = h("div");
  let mode = required && defaultMode === "none" ? "tts" : defaultMode;
  const text = h("textarea", { rows: 5, placeholder: "Scrivi il testo che l'avatar leggerà con la tua voce…" });
  const lang = segmented([["it", "Italiano"], ["en", "English"]], "it");
  const avatarSel = h("select");
  const rec = audioRecorder();
  const counter = h("span", { class: "hint" });
  text.addEventListener("input", () => {
    const w = text.value.trim().split(/\s+/).filter(Boolean).length;
    const sec = Math.max(1, Math.round(w / 2.4));
    counter.textContent = w ? `${w} parole · circa ${sec} secondi${sec > 30 ? " (per 30 secondi bastano circa 70 parole)" : ""}` : "";
  });
  loadAvatars().then((list) => {
    avatarSel.replaceChildren(...list.filter((a) => a.voice).map((a) => h("option", { value: a.id, selected: a.id === avatarId }, a.name)));
    if (!avatarSel.options.length) avatarSel.append(h("option", { value: "" }, "Nessun avatar con voce registrata"));
  });
  const opts = required ? [["tts", "Testo con la mia voce"], ["audio", "Registro io l'audio"]] : [["none", "Nessuna"], ["tts", "Testo con la mia voce"], ["audio", "Registro io l'audio"]];
  const seg = segmented(opts, mode, (v) => { mode = v; render(); });
  function render() {
    body.replaceChildren(
      mode === "tts" ? h("div", {}, field("Testo", text), counter, avatarId ? null : field("Voce di", avatarSel), field("Lingua", lang.el)) : null,
      mode === "audio" ? h("div", {}, rec.el, h("p", { class: "hint" }, "Parla vicino al telefono, in un ambiente silenzioso.")) : null,
    );
  }
  render();
  return {
    el: h("section", { class: "card" }, h("h3", {}, required ? "Cosa dice" : "Voce fuori campo"), seg.el, body),
    collect(inputs, overrideAvatar) {
      if (mode === "tts") {
        if (!text.value.trim()) throw new Error("Scrivi il testo da leggere.");
        const av = overrideAvatar || avatarSel.value;
        if (!av) throw new Error("Serve un avatar con la voce registrata (scheda Avatar).");
        return { voice: { mode: "tts", text: text.value.trim(), lang: lang.value }, avatar: av };
      }
      if (mode === "audio") {
        if (!rec.blob) throw new Error("Registra o carica l'audio.");
        const ext = rec.blob.type.includes("mp4") ? "m4a" : rec.blob.type.includes("mpeg") ? "mp3" : rec.blob.type.includes("wav") ? "wav" : "webm";
        inputs.push({ name: `voce.${ext}`, blob: rec.blob });
        return { voice: { mode: "audio", audio: `@voce.${ext}`, lang: lang.value } };
      }
      return { voice: { mode: "none" } };
    },
  };
}

function montageSection({ format = "16:9", duration = null, durationHint = "", subtitles = false, outro = true, intro = false, hideSubs = false, hideFit = false, allowAuto = false, allowRef = false } = {}) {
  const s = S.getSettings();
  const fmt = segmented(FORMATS, format);
  const dur = duration ? segmented(DURATIONS, String(duration)) : null;
  const fit = segmented([["crop", "Riempi (ritaglia)"], ["fit", "Immagine intera"]], "crop");
  const subs = toggle("Sottotitoli automatici", subtitles);
  const logo = toggle(s.hasLogo ? "Logo in sovrimpressione" : "Logo (caricalo in Motore → Marchio)", s.hasLogo);
  const out = toggle("Cartello finale con i contatti", outro);
  const it = h("input", { placeholder: "Titolo iniziale (facoltativo), es. Residenze a Corte" });
  const st = h("input", { placeholder: "Sottotitolo, es. Milano · Porta Romana" });
  const music = h("input", { type: "file", accept: "audio/*", hidden: true });
  const lib = h("select", {}, h("option", { value: "" }, "Carico la libreria…"));
  let mode = allowAuto ? "auto" : "none";
  const opts = [["none", "Nessuna"], ["lib", "Dalla libreria"], ["file", "Carica file"]];
  if (allowAuto) opts.push(["auto", "Componi con l'AI"]);
  if (allowRef) opts.push(["riferimento", "Dal video di riferimento"]);
  const musicBox = h("div");
  const seg = segmented(opts, mode, (v) => { mode = v; paint(); });
  const paint = () => musicBox.replaceChildren(
    mode === "lib" ? lib : null,
    mode === "file" ? h("div", {}, h("button", { class: "btn ghost small", type: "button", onclick: () => music.click() }, music.files[0] ? `✓ ${music.files[0].name}` : "Scegli il brano"), h("p", { class: "hint" }, "Usa solo brani di cui hai i diritti.")) : null,
    mode === "auto" ? h("p", { class: "hint" }, "Una musica originale, adatta al video, composta dal motore (ACE-Step).") : null,
    mode === "riferimento" ? h("p", { class: "hint warn" }, "Prende la musica del video di riferimento togliendo le voci. Usala solo se hai i diritti su quel brano.") : null);
  music.addEventListener("change", paint);
  S.listMusic().then((list) => lib.replaceChildren(...(list.length ? list.map((f) => h("option", { value: f.path }, f.path.split("/").pop().replace(/\.mp3$/, ""))) : [h("option", { value: "" }, "Libreria vuota: crea un brano con «Musica»")]))).catch(() => {});
  paint();
  const vol = h("input", { type: "range", min: 5, max: 40, value: 18 });
  return {
    el: h("section", { class: "card" }, h("h3", {}, "Montaggio"),
      field("Formato", fmt.el, "Tutti in alta definizione."),
      dur ? field("Durata del video", dur.el, durationHint || "Durata totale, cartelli iniziale e finale compresi. Ogni 5 secondi di video AI richiedono circa 3–5 minuti di motore.") : null,
      hideFit ? null : field("Adattamento immagini", fit.el),
      field("Cartello iniziale", h("div", { class: "stack" }, it, st)),
      hideSubs ? null : subs.el, logo.el, out.el,
      field("Musica", h("div", { class: "stack" }, seg.el, musicBox, music)),
      field("Volume musica", vol)),
    setFormat(v) { fmt.set(FORMAT_MAP[v] || v); },
    collect(inputs) {
      const set = S.getSettings();
      const job = {
        format: fmt.value, fit: fit.value, subtitles: subs.value, ...(dur ? { duration: Number(dur.value) } : {}),
        brand: { logo: logo.value && set.hasLogo ? "brand/logo.png" : null, logo_pos: set.logoPos || "tr", outro: out.value, outro_title: set.outroTitle, contacts: set.contacts },
        intro: it.value.trim() ? { title: it.value.trim(), subtitle: st.value.trim() } : null,
        music_volume: Number(vol.value) / 100,
      };
      if (intro && !job.intro) throw new Error("Scrivi il titolo iniziale del tour.");
      if (mode === "file") {
        const f = music.files[0];
        if (!f) throw new Error("Scegli il file della musica.");
        const ext = (f.name.split(".").pop() || "mp3").toLowerCase();
        inputs.push({ name: `musica.${ext}`, blob: f });
        job.music = `@musica.${ext}`;
      } else if (mode === "lib") {
        if (!lib.value) throw new Error("La libreria musicale è vuota.");
        job.music = lib.value;
      } else if (mode === "auto") job.music = "auto";
      else if (mode === "riferimento") job.music = "riferimento";
      return job;
    },
  };
}

/** File video o audio (senza compressione), con nome e peso. */
function mediaPicker({ accept = "video/*,audio/*", multiple = false, max = 10, label = "Scegli il file", hint = "" } = {}) {
  const files = [];
  const list = h("div", { class: "media-list" });
  const input = h("input", { type: "file", accept, multiple, hidden: true });
  const add = h("button", { class: "pick-add wide", type: "button", onclick: () => input.click() }, h("span", { class: "plus" }, "+"), h("span", {}, label));
  input.addEventListener("change", () => { for (const f of [...input.files].slice(0, max - files.length)) files.push(f); input.value = ""; paint(); });
  const mb = (n) => `${(n / 1048576).toFixed(n > 1048576 * 10 ? 0 : 1)} MB`;
  function paint() {
    list.replaceChildren(...files.map((f, i) => h("div", { class: "media-item" },
      h("span", { class: "media-ic" }, f.type.startsWith("audio") ? "♪" : "▶"),
      h("span", { class: "media-name" }, f.name), h("span", { class: "muted" }, mb(f.size)),
      h("button", { class: "pick-del", type: "button", onclick: () => { files.splice(i, 1); paint(); } }, "×"))),
    files.length < (multiple ? max : 1) ? add : null,
    files.reduce((a, f) => a + f.size, 0) > 400 * 1048576 ? h("p", { class: "hint warn" }, "File pesanti: il caricamento può richiedere diversi minuti.") : null);
  }
  paint();
  return { el: h("div", {}, list, input, hint ? h("p", { class: "hint" }, hint) : null), files };
}

const LANGS = [["it", "Italiano"], ["en", "Inglese"], ["fr", "Francese"], ["de", "Tedesco"], ["es", "Spagnolo"], ["pt", "Portoghese"], ["nl", "Olandese"], ["ru", "Russo"], ["zh", "Cinese"], ["ar", "Arabo"], ["ja", "Giapponese"], ["ko", "Coreano"], ["pl", "Polacco"], ["sv", "Svedese"], ["da", "Danese"], ["no", "Norvegese"], ["fi", "Finlandese"], ["el", "Greco"], ["he", "Ebraico"], ["hi", "Hindi"], ["ms", "Malese"], ["sw", "Swahili"], ["tr", "Turco"]];

async function voiceSelect({ allowStandard = true, allowOriginal = false } = {}) {
  const sel = h("select");
  const list = await loadAvatars();
  const opts = [];
  if (allowOriginal) opts.push(h("option", { value: "" }, "La voce originale del video (clonata)"));
  for (const a of list.filter((a) => a.voice)) opts.push(h("option", { value: a.id }, `Voce di ${a.name}`));
  if (allowStandard) opts.push(h("option", { value: "" }, "Voce standard"));
  if (!opts.length) opts.push(h("option", { value: "" }, "Nessuna voce registrata: aggiungila nella scheda Avatar"));
  sel.replaceChildren(...opts);
  return sel;
}

const ext = (f) => (f.name.split(".").pop() || "bin").toLowerCase().replace(/[^a-z0-9]/g, "");

async function avatarChooser() {
  const list = await loadAvatars();
  let cur = list[0]?.id || null;
  const el = h("div", { class: "avatar-row" });
  const render = () => el.replaceChildren(
    ...list.map((a) => h("button", { type: "button", class: `avatar-chip ${a.id === cur ? "on" : ""}`, onclick: () => { cur = a.id; render(); } },
      h("img", { src: a.thumb || "" }), h("span", {}, a.name))),
    list.length ? null : h("p", { class: "hint" }, "Non hai ancora avatar: creane uno nella scheda Avatar."));
  render();
  return { el, get value() { return cur; }, get avatar() { return list.find((a) => a.id === cur); } };
}

// ============================================================ definizione dei 6 tipi di video
const TYPES = [
  { id: "avatar_parla", g: "video", icon: "◉", title: "Avatar che parla", sub: "Presenta un progetto con il tuo volto e la tua voce", est: "25–50 min" },
  { id: "avatar_scena", g: "video", icon: "◈", title: "Avatar nella scena", sub: "Tu dentro il render: cammini, indichi, accogli", est: "15–30 min" },
  { id: "render_video", g: "video", icon: "▣", title: "Render → video", sub: "Movimenti di camera da render o foto", est: "10–20 min a scena" },
  { id: "tour", g: "video", icon: "❖", title: "Tour di progetto", sub: "Più scene, titoli, voce, musica e contatti", est: "10–20 min a scena" },
  { id: "prima_dopo", g: "video", icon: "◐", title: "Prima / dopo", sub: "Dal cantiere al progetto finito", est: "2 min (tendina) · 20 min (AI)" },
  { id: "timelapse", g: "video", icon: "◷", title: "Timelapse cantiere", sub: "Le foto dell'avanzamento in sequenza", est: "2 min (classico) · 15 min a passaggio (AI)" },
  { id: "montaggio_ai", g: "edit", icon: "✂", title: "Montaggio AI", sub: "Carichi le tue clip e descrivi il video: l'AI lo monta", est: "10–25 min" },
  { id: "annuncio", g: "edit", icon: "⌂", title: "Annuncio immobiliare", sub: "Reel dell'immobile con dati, prezzo e contatti", est: "10–25 min" },
  { id: "taglia_pause", g: "edit", icon: "⌁", title: "Togli pause", sub: "Silenzi ed «ehm» via, sottotitoli in automatico", est: "3–8 min" },
  { id: "shorts", g: "edit", icon: "⧉", title: "Shorts da video lungo", sub: "I momenti migliori, in verticale, con sottotitoli", est: "10–20 min" },
  { id: "voce_testo", g: "voce", icon: "❝", title: "Testo → voce", sub: "La tua voce clonata in 23 lingue", est: "2–5 min" },
  { id: "doppiaggio", g: "voce", icon: "⇄", title: "Doppiaggio", sub: "Traduci un video con la stessa voce", est: "10–25 min" },
  { id: "cambia_voce", g: "voce", icon: "↻", title: "Cambia voce", sub: "Un audio o un video con un'altra voce", est: "3–8 min" },
  { id: "pulisci_audio", g: "voce", icon: "◌", title: "Pulisci audio", sub: "Isola la voce da vento, traffico, cantiere", est: "2–5 min" },
  { id: "trascrizione", g: "voce", icon: "≡", title: "Trascrizione", sub: "Testo, sottotitoli SRT e riassunto", est: "2–6 min" },
  { id: "effetti_sonori", g: "voce", icon: "∿", title: "Effetti sonori", sub: "Suoni e ambienti da una descrizione", est: "3–6 min" },
  { id: "musica", g: "voce", icon: "♫", title: "Musica", sub: "Brani originali per i tuoi video", est: "3–8 min" },
];
const GROUPS = [["video", "Video AI"], ["edit", "Montaggio AI"], ["voce", "Voce e audio"]];

async function openForm(type) {
  if (!S.isConfigured()) { toast("Prima collega l'archivio nella scheda Motore.", "err"); state.tab = "motore"; render(); return; }
  const t = TYPES.find((x) => x.id === type);
  const inputs = [];
  const body = h("div", { class: "form" });
  const titleIn = h("input", { placeholder: t.g === "voce" ? "Nome (es. Annuncio Le Falde)" : "Nome (es. Le Falde – reel facciata)" });
  body.append(h("section", { class: "card" }, field("Nome", titleIn), h("p", { class: "hint" }, `Tempo stimato sul motore gratuito: ${t.est}. È una stima: la affiniamo dopo i primi video.`)));

  let build; // funzione che completa il job
  if (type === "avatar_parla") {
    const av = await avatarChooser();
    const bg = segmented([["foto", "Sfondo della foto"], ["render", "Dentro un render"]], "foto", (v) => { renderPick.hidden = v !== "render"; });
    const render = imagePicker({ label: "Scegli il render" });
    const pos = segmented([["left", "Sinistra"], ["center", "Centro"], ["right", "Destra"]], "right");
    const renderPick = h("div", { hidden: true }, render.el, field("Posizione", pos.el));
    const voice = voiceSection({ required: true, avatarId: "__self" });
    const mont = montageSection({ subtitles: true });
    body.append(h("section", { class: "card" }, h("h3", {}, "Avatar"), av.el, field("Sfondo", bg.el), renderPick), voice.el, mont.el);
    build = () => {
      if (!av.value) throw new Error("Scegli un avatar.");
      const a = av.avatar;
      const v = voice.collect(inputs, av.value);
      if (v.voice.mode === "tts" && !a.voice) throw new Error("Questo avatar non ha la voce registrata: aggiungila nella scheda Avatar oppure registra l'audio.");
      const job = { avatar: av.value, background: bg.value, position: pos.value, ...v, avatar_id: av.value, ...mont.collect(inputs) };
      job.avatar = av.value;
      if (bg.value === "render") {
        if (!render.items[0]) throw new Error("Scegli il render.");
        inputs.push({ name: "render.jpg", blob: render.items[0].blob });
        job.render = "@render.jpg";
      }
      return job;
    };
  } else if (type === "avatar_scena") {
    const av = await avatarChooser();
    const scene = imagePicker({ label: "Render o foto della scena", hint: "Meglio se c'è spazio libero dove inserire la persona." });
    const act = select(ACTIONS, "indica");
    const pos = segmented([["left", "Sinistra"], ["center", "Centro"], ["right", "Destra"]], "right");
    const size = h("input", { type: "range", min: 35, max: 90, value: 62 });
    const extra = h("input", { placeholder: "Dettagli facoltativi, meglio in inglese (es. sunset light)" });
    const voice = voiceSection({});
    const mont = montageSection({ duration: 10 });
    body.append(h("section", { class: "card" }, h("h3", {}, "Avatar e scena"), av.el, scene.el, field("Cosa fa", act), field("Posizione", pos.el), field("Grandezza della persona", size), field("Descrizione extra", extra)), voice.el, mont.el);
    build = () => {
      if (!av.value) throw new Error("Scegli un avatar.");
      if (!scene.items[0]) throw new Error("Scegli la scena.");
      inputs.push({ name: "scena.jpg", blob: scene.items[0].blob });
      const v = voice.collect(inputs);
      return { ...v, avatar: av.value, scene: "@scena.jpg", action: act.value, position: pos.value, height: Number(size.value) / 100, prompt: extra.value.trim(), ...mont.collect(inputs) };
    };
  } else if (type === "render_video" || type === "tour") {
    const meta = {
      defaults: () => ({ move: "dolly_in", caption: "" }),
      render: (m) => h("div", { class: "pick-meta" },
        (() => { const s = select(MOVES, m.move); s.onchange = () => (m.move = s.value); return s; })(),
        (() => { const i = h("input", { placeholder: "Didascalia (facoltativa)", value: m.caption }); i.oninput = () => (m.caption = i.value); return i; })()),
    };
    const imgs = imagePicker({ multiple: true, max: type === "tour" ? 10 : 6, label: "Aggiungi render o foto", withMeta: meta, hint: "Per ogni immagine scegli il movimento di camera. L'ordine è quello di caricamento." });
    const voice = voiceSection({});
    const mont = montageSection({ intro: type === "tour", outro: true, duration: type === "tour" ? 30 : 15,
      durationHint: "Durata totale, cartelli compresi: il tempo viene diviso tra le immagini. Ogni 5 secondi di video AI richiedono circa 3–5 minuti di motore." });
    body.append(h("section", { class: "card" }, h("h3", {}, type === "tour" ? "Scene del tour" : "Immagini"), imgs.el), voice.el, mont.el);
    build = () => {
      if (!imgs.items.length) throw new Error("Aggiungi almeno un'immagine.");
      const scenes = imgs.items.map((it, i) => { inputs.push({ name: `scena${i + 1}.jpg`, blob: it.blob }); return { image: `@scena${i + 1}.jpg`, move: it.meta.move, caption: it.meta.caption }; });
      const v = voice.collect(inputs);
      return { ...v, scenes, ...mont.collect(inputs) };
    };
  } else if (type === "prima_dopo") {
    const before = imagePicker({ label: "PRIMA: foto di oggi" });
    const after = imagePicker({ label: "DOPO: render del progetto" });
    const mode = segmented([["tendina", "Tendina"], ["ai", "Trasformazione AI"], ["entrambi", "Entrambi"]], "entrambi");
    const l1 = h("input", { value: "OGGI" }), l2 = h("input", { value: "PROGETTO" });
    const voice = voiceSection({});
    const mont = montageSection({ duration: 15 });
    body.append(h("section", { class: "card" }, h("h3", {}, "Prima e dopo"), h("div", { class: "two" }, before.el, after.el), field("Effetto", mode.el, "Usa foto e render scattati dallo stesso punto di vista."), h("div", { class: "two" }, field("Etichetta prima", l1), field("Etichetta dopo", l2))), voice.el, mont.el);
    build = () => {
      if (!before.items[0] || !after.items[0]) throw new Error("Servono la foto di oggi e il render.");
      inputs.push({ name: "prima.jpg", blob: before.items[0].blob }, { name: "dopo.jpg", blob: after.items[0].blob });
      const v = voice.collect(inputs);
      return { ...v, before: "@prima.jpg", after: "@dopo.jpg", mode: mode.value, labels: [l1.value || "OGGI", l2.value || "PROGETTO"], ...mont.collect(inputs) };
    };
  } else if (type === "timelapse") {
    const meta = {
      defaults: () => ({ label: "" }),
      render: (m) => h("div", { class: "pick-meta" }, (() => { const i = h("input", { placeholder: "Etichetta (es. Marzo)", value: m.label }); i.oninput = () => (m.label = i.value); return i; })()),
    };
    const imgs = imagePicker({ multiple: true, max: 12, label: "Aggiungi foto in ordine di data", withMeta: meta, hint: "Stessa inquadratura in tutte le foto: il risultato è molto più bello." });
    const mode = segmented([["classico", "Classico (dissolvenze)"], ["ai", "AI (trasformazione)"]], "classico");
    const voice = voiceSection({});
    const mont = montageSection({ format: "16:9", duration: 15 });
    body.append(h("section", { class: "card" }, h("h3", {}, "Foto del cantiere"), imgs.el, field("Stile", mode.el)), voice.el, mont.el);
    build = () => {
      if (imgs.items.length < 2) throw new Error("Servono almeno 2 foto.");
      const images = imgs.items.map((it, i) => { inputs.push({ name: `foto${i + 1}.jpg`, blob: it.blob }); return `@foto${i + 1}.jpg`; });
      const v = voice.collect(inputs);
      return { ...v, images, labels: imgs.items.map((it) => it.meta.label), mode: mode.value, ...mont.collect(inputs) };
    };
  } else if (type === "montaggio_ai" || type === "annuncio") {
    const isListing = type === "annuncio";
    const clips = mediaPicker({ accept: "video/*", multiple: true, max: 50, label: "Aggiungi clip video", hint: isListing ? "Le riprese dell'immobile: esterni, ingresso, ambienti, vista." : "Le riprese che hai fatto: cantiere, interni, tu che parli… Puoi sceglierle anche da Google Drive." });
    const photos = imagePicker({ multiple: true, max: 30, label: isListing ? "Foto dell'immobile" : "Foto o render (facoltativi)" });
    const brief = h("textarea", { rows: 4, placeholder: isListing ? "Indicazioni facoltative: es. metti in risalto la terrazza" : "Descrivi il video: es. reel elegante per Le Falde, apri con la facciata, poi gli interni, chiudi con me che invito alla visita." });
    const ref = mediaPicker({ accept: "video/*", label: "Video di riferimento (facoltativo)", hint: "Un video di cui ti piacciono ritmo e stile: l'AI ne imita inquadrature, tagli, sottotitoli e colori." });
    const style = segmented([["", "Libero"], ["dinamico", "Dinamico"], ["lusso", "Lusso"], ["cinematico", "Cinematico"], ["naturale", "Naturale"]], isListing ? "lusso" : "");
    const secs = segmented([["10", "10 s"], ["15", "15 s"], ["20", "20 s"], ["25", "25 s"], ["30", "30 s"], ["45", "45 s"], ["60", "60 s"], ["90", "90 s"]], "30");
    const look = select([["", "Dallo stile / scelto dall'AI"], ["naturale", "Naturale"], ["lusso", "Lusso"], ["caldo", "Caldo"], ["freddo", "Freddo"], ["cinematico", "Cinematico"], ["luminoso", "Luminoso"], ["bianco_nero", "Bianco e nero"]], "");
    const caps = segmented([["dinamici", "Dinamici"], ["classici", "Classici"], ["nessuno", "Nessuno"]], "dinamici");
    const trans = segmented([["auto", "Dallo stile / AI"], ["netti", "Tagli netti"], ["dissolvenze", "Dissolvenze"]], "auto");
    const sil = toggle("Togli pause ed esitazioni (ehm, uhm…)", true);
    const hook = toggle("Titolo di aggancio nei primi secondi", true);
    const hookTxt = h("input", { placeholder: "Testo del titolo (vuoto = lo scrive l'AI)" });
    const variants = segmented([["1", "1 versione"], ["2", "2 versioni"], ["3", "3 versioni"]], "1");
    const extra = chips(FORMATS);
    const L = {};
    const listingCard = isListing ? h("section", { class: "card" }, h("h3", {}, "Dati dell'annuncio"),
      field("Titolo", (L.titolo = h("input", { placeholder: "Es. Attico con terrazza panoramica" }))),
      field("Zona", (L.zona = h("input", { placeholder: "Es. Milano · Porta Romana" }))),
      h("div", { class: "two" }, field("Superficie (m²)", (L.mq = h("input", { type: "number", min: 0 }))), field("Locali", (L.locali = h("input", { type: "number", min: 0 })))),
      h("div", { class: "two" }, field("Bagni", (L.bagni = h("input", { type: "number", min: 0 }))), field("Classe energetica", (L.classe = h("input", { placeholder: "A, B, …" })))),
      field("Prezzo", (L.prezzo = h("input", { placeholder: "Es. € 1.250.000 · oppure Trattativa riservata" }))),
      field("Altri punti di forza (uno per riga)", (L.extra = h("textarea", { rows: 3, placeholder: "Terrazza di 60 m²\nBox doppio\nDomotica" })))) : null;
    const mont = montageSection({ hideSubs: true, hideFit: true, allowAuto: true, allowRef: true, outro: true });
    const SECS = [10, 15, 20, 25, 30, 45, 60, 90];
    const picker = isListing ? null : promptPicker((b) => {
      brief.value = b.testo;
      secs.set(String(SECS.reduce((a, x) => (Math.abs(x - b.durata) < Math.abs(a - b.durata) ? x : a), 30)));
      mont.setFormat(b.formato);
      const noText = /senza (testo|didascalie|sottotitoli|grafiche|marchio)/i.test(`${b.titolo} ${b.prompt}`);
      if (noText) { caps.set("nessuno"); hook.set(false); }
    });
    body.append(listingCard, picker, h("section", { class: "card" }, h("h3", {}, "Materiale"), clips.el, photos.el),
      h("section", { class: "card" }, h("h3", {}, "Come lo vuoi"), field("Descrizione", brief), ref.el, field("Stile", style.el), field("Durata", secs.el), field("Look colore", look), field("Sottotitoli", caps.el), field("Transizioni", trans.el), sil.el, hook.el, hookTxt),
      h("section", { class: "card" }, h("h3", {}, "Versioni"), field("Varianti di aggancio", variants.el, "Più versioni con titoli e aperture diverse, per i test A/B delle inserzioni."), field("Esporta anche in", extra.el, "Lo stesso montaggio in altri formati (es. 16:9 per YouTube, 1:1 per il feed).")),
      mont.el);
    build = () => {
      if (!clips.files.length && !photos.items.length) throw new Error("Carica almeno una clip o una foto.");
      const c = clips.files.map((f, i) => { const n = `clip${i + 1}.${ext(f)}`; inputs.push({ name: n, blob: f }); return `@${n}`; });
      const p = photos.items.map((it, i) => { inputs.push({ name: `foto${i + 1}.jpg`, blob: it.blob }); return `@foto${i + 1}.jpg`; });
      let reference = null;
      if (ref.files[0]) { const n = `riferimento.${ext(ref.files[0])}`; inputs.push({ name: n, blob: ref.files[0] }); reference = `@${n}`; }
      const listing = isListing ? Object.fromEntries(Object.entries(L).map(([k, el]) => [k, el.value.trim()]).filter(([, v]) => v)) : null;
      if (isListing && !listing.titolo) throw new Error("Scrivi il titolo dell'annuncio.");
      const m = mont.collect(inputs);
      if (m.music === "riferimento" && !reference) throw new Error("Per usare la musica del riferimento carica il video di riferimento.");
      return { _type: "montaggio_ai", clips: c, photos: p, reference, brief: brief.value.trim(), style: style.value, seconds: Number(secs.value), look: look.value, captions: caps.value, transitions: trans.value, remove_silences: sil.value, hook_title: hook.value, hook: hookTxt.value.trim(), variants: Number(variants.value), extra_formats: extra.value, listing, ...m };
    };
  } else if (type === "taglia_pause") {
    const vid = mediaPicker({ accept: "video/*", label: "Video parlato (tu in camera, intervista, podcast…)" });
    const fmt = segmented([["orig", "Originale"], ...FORMATS], "orig");
    const caps = segmented([["dinamici", "Dinamici"], ["classici", "Classici"], ["nessuno", "Nessuno"]], "dinamici");
    const fill = toggle("Togli anche le esitazioni (ehm, uhm…)", true);
    const pause = h("input", { type: "range", min: 30, max: 150, value: 50 });
    const pl = h("span", { class: "hint" }, "Taglia le pause oltre 0,5 s");
    pause.oninput = () => (pl.textContent = `Taglia le pause oltre ${(pause.value / 100).toFixed(1).replace(".", ",")} s`);
    const s = S.getSettings();
    const logo = toggle("Logo", s.hasLogo);
    body.append(h("section", { class: "card" }, vid.el, field("Formato", fmt.el, "Con un formato diverso dall'originale l'inquadratura segue il volto."), field("Sottotitoli", caps.el), fill.el, field("Pause", h("div", {}, pause, pl)), logo.el));
    build = () => {
      if (!vid.files[0]) throw new Error("Carica il video.");
      const nm = `video.${ext(vid.files[0])}`;
      inputs.push({ name: nm, blob: vid.files[0] });
      return { video: `@${nm}`, format: fmt.value, captions: caps.value, fillers: fill.value, min_pause: Number(pause.value) / 100, brand: { logo: logo.value && s.hasLogo ? "brand/logo.png" : null, logo_pos: s.logoPos || "tr" } };
    };
  } else if (type === "shorts") {
    const vid = mediaPicker({ accept: "video/*", label: "Video lungo (presentazione, intervista, diretta…)" });
    const n = segmented([["1", "1"], ["2", "2"], ["3", "3"], ["4", "4"], ["5", "5"]], "3");
    const secs = segmented([["30", "30 s"], ["45", "45 s"], ["60", "60 s"]], "45");
    const brief = h("input", { placeholder: "Cosa privilegiare (facoltativo), es. i passaggi sui prezzi" });
    const caps = segmented([["dinamici", "Dinamici"], ["classici", "Classici"]], "dinamici");
    const sil = toggle("Togli pause ed esitazioni", true);
    const hook = toggle("Titolo di aggancio", true);
    const look = select([["", "Naturale"], ["lusso", "Lusso"], ["caldo", "Caldo"], ["luminoso", "Luminoso"], ["cinematico", "Cinematico"]], "");
    const mont = montageSection({ hideSubs: true, hideFit: true, outro: false });
    body.append(h("section", { class: "card" }, h("h3", {}, "Video"), vid.el, field("Quanti shorts", n.el), field("Durata di ciascuno", secs.el), field("Indicazioni", brief), field("Sottotitoli", caps.el), field("Look colore", look), sil.el, hook.el), mont.el);
    build = () => {
      if (!vid.files[0]) throw new Error("Carica il video.");
      const nm = `video.${ext(vid.files[0])}`;
      inputs.push({ name: nm, blob: vid.files[0] });
      return { video: `@${nm}`, count: Number(n.value), seconds: Number(secs.value), brief: brief.value.trim(), captions: caps.value, remove_silences: sil.value, hook_title: hook.value, look: look.value, ...mont.collect(inputs) };
    };
  } else if (type === "voce_testo") {
    const text = h("textarea", { rows: 8, placeholder: "Incolla o scrivi il testo da leggere: annuncio, presentazione, messaggio vocale…" });
    const lang = select(LANGS, "it");
    const voice = await voiceSelect({ allowStandard: true });
    const expr = h("input", { type: "range", min: 25, max: 100, value: 45 });
    const pace = h("input", { type: "range", min: 30, max: 70, value: 50 });
    body.append(h("section", { class: "card" }, field("Testo", text), field("Lingua", lang), field("Voce", voice), field("Espressività", expr, "Più a destra = più enfasi."), field("Ritmo", pace, "Più a sinistra = più lento e scandito.")));
    build = () => {
      if (!text.value.trim()) throw new Error("Scrivi il testo.");
      return { text: text.value.trim(), lang: lang.value, avatar: voice.value || null, expressivity: Number(expr.value) / 100, pace: 1 - Number(pace.value) / 100 };
    };
  } else if (type === "doppiaggio") {
    const media = mediaPicker({ label: "Video o audio da tradurre" });
    const lang = select(LANGS.filter(([c]) => c !== "it"), "en");
    const voice = await voiceSelect({ allowStandard: false, allowOriginal: true });
    const subs = toggle("Sottotitoli nella nuova lingua", false);
    const lips = toggle("Sincronizza le labbra (solo se il volto è sempre visibile)", false);
    const bg = h("input", { type: "range", min: 0, max: 100, value: 90 });
    body.append(h("section", { class: "card" }, media.el, field("Traduci in", lang), field("Voce", voice), subs.el, lips.el, field("Volume dei suoni di sottofondo", bg)));
    build = () => {
      if (!media.files[0]) throw new Error("Carica il file.");
      const nm = `originale.${ext(media.files[0])}`;
      inputs.push({ name: nm, blob: media.files[0] });
      return { media: `@${nm}`, target_lang: lang.value, avatar: voice.value || null, subtitles: subs.value, lipsync: lips.value, bg_volume: Number(bg.value) / 100 };
    };
  } else if (type === "cambia_voce") {
    const media = mediaPicker({ label: "Audio o video" });
    const voice = await voiceSelect({ allowStandard: false });
    const keep = toggle("Mantieni i suoni di sottofondo", true);
    body.append(h("section", { class: "card" }, media.el, field("Nuova voce", voice), keep.el, h("p", { class: "hint" }, "Usa solo voci di persone che ti hanno dato il consenso.")));
    build = () => {
      if (!media.files[0]) throw new Error("Carica il file.");
      if (!voice.value) throw new Error("Scegli una voce registrata (scheda Avatar).");
      const nm = `originale.${ext(media.files[0])}`;
      inputs.push({ name: nm, blob: media.files[0] });
      return { media: `@${nm}`, avatar: voice.value, keep_background: keep.value };
    };
  } else if (type === "pulisci_audio") {
    const media = mediaPicker({ label: "Audio o video da pulire" });
    body.append(h("section", { class: "card" }, media.el, h("p", { class: "hint" }, "Ricevi la voce pulita e, a parte, i soli rumori di fondo. Se carichi un video, ricevi anche il video con l'audio pulito.")));
    build = () => {
      if (!media.files[0]) throw new Error("Carica il file.");
      const nm = `originale.${ext(media.files[0])}`;
      inputs.push({ name: nm, blob: media.files[0] });
      return { media: `@${nm}` };
    };
  } else if (type === "trascrizione") {
    const media = mediaPicker({ label: "Audio o video da trascrivere" });
    const lang = select([["auto", "Riconosci da sola"], ...LANGS], "auto");
    const sum = toggle("Aggiungi un riassunto con i punti chiave", true);
    body.append(h("section", { class: "card" }, media.el, field("Lingua", lang), sum.el));
    build = () => {
      if (!media.files[0]) throw new Error("Carica il file.");
      const nm = `originale.${ext(media.files[0])}`;
      inputs.push({ name: nm, blob: media.files[0] });
      return { media: `@${nm}`, lang: lang.value, summary: sum.value };
    };
  } else if (type === "effetti_sonori") {
    const prompt = h("textarea", { rows: 3, placeholder: "Es. passi su pavimento in legno, porta che si apre, cinguettio in giardino, cantiere con martelli in lontananza" });
    const secs = h("input", { type: "range", min: 2, max: 47, value: 10 });
    const lab = h("span", { class: "hint" }, "10 secondi");
    secs.oninput = () => (lab.textContent = `${secs.value} secondi`);
    const n = segmented([["1", "1"], ["2", "2"], ["3", "3"]], "2");
    const vid = mediaPicker({ accept: "video/*", label: "Applica a un video (facoltativo)" });
    body.append(h("section", { class: "card" }, field("Descrizione del suono", prompt), field("Durata", h("div", {}, secs, lab)), field("Varianti", n.el), vid.el,
      h("p", { class: "hint" }, "Modello Stable Audio Open: uso commerciale gratuito sotto 1 milione di USD di fatturato annuo.")));
    build = () => {
      if (!prompt.value.trim()) throw new Error("Descrivi il suono.");
      let video = null;
      if (vid.files[0]) { const nm = `video.${ext(vid.files[0])}`; inputs.push({ name: nm, blob: vid.files[0] }); video = `@${nm}`; }
      return { prompt: prompt.value.trim(), seconds: Number(secs.value), variants: Number(n.value), video };
    };
  } else if (type === "musica") {
    const desc = h("textarea", { rows: 3, placeholder: "Es. pianoforte e archi, elegante e luminoso, per un tour di un attico di lusso" });
    const lyrics = h("textarea", { rows: 4, placeholder: "Testo cantato (facoltativo). Vuoto = brano strumentale." });
    const lang = select(LANGS, "it");
    const secs = segmented([["30", "30 s"], ["60", "1 min"], ["120", "2 min"], ["180", "3 min"]], "60");
    const n = segmented([["1", "1"], ["2", "2"], ["3", "3"]], "2");
    const name = h("input", { placeholder: "Nome del brano (facoltativo)" });
    const lib = toggle("Salva nella libreria musicale dei video", true);
    body.append(h("section", { class: "card" }, field("Che musica vuoi", desc), field("Durata", secs.el), field("Varianti", n.el), field("Testo cantato", lyrics), field("Lingua del testo", lang), field("Nome", name), lib.el,
      h("p", { class: "hint" }, "Modello ACE-Step 1.5, licenza MIT: i brani sono tuoi anche per uso commerciale.")));
    build = () => {
      if (!desc.value.trim()) throw new Error("Descrivi la musica.");
      return { description: desc.value.trim(), lyrics: lyrics.value.trim(), lang: lang.value, seconds: Number(secs.value), variants: Number(n.value), name: name.value.trim(), library: lib.value };
    };
  }

  const send = h("button", { class: "btn primary big", type: "button" }, "Metti in coda");
  body.append(send);
  const sh = sheet(t.title, body);
  send.addEventListener("click", () => busy(send, "Carico i file…", async () => {
    try {
      inputs.length = 0;
      const id = S.newJobId();
      const { _type, ...rest } = build();
      const job = { id, type: _type || type, title: titleIn.value.trim() || `${t.title} · ${new Date().toLocaleString("it-IT", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}`, created: new Date().toISOString(), ...rest };
      // i riferimenti "@nome" puntano ai file caricati per questo lavoro
      const fix = (v) => (typeof v === "string" && v.startsWith("@") ? `inputs/${id}/${v.slice(1)}` : Array.isArray(v) ? v.map(fix) : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, fix(x)])) : v);
      const final = fix(job);
      await S.submitJob(final, inputs);
      sh.close();
      toast("In coda ✓");
      state.tab = "video";
      render();
      maybeSuggestStart();
    } catch (e) {
      toast(e.message || String(e), "err");
    }
  }));
}

async function maybeSuggestStart() {
  const hb = await S.heartbeat().catch(() => null);
  state.hb = hb;
  if (!engineOn(hb)) {
    const s = S.getSettings();
    if (s.kaggleUser && s.kaggleKey) {
      try { await startEngine(); toast("Motore in avvio su Kaggle: ci vogliono alcuni minuti."); } catch (e) { toast(`Avvia il motore dalla scheda Motore (${e.message})`, "err"); }
    } else toast("Ricorda di avviare il motore (scheda Motore).");
  }
}

function engineOn(hb) {
  return hb && hb.state === "acceso" && Date.now() - new Date(hb.ts).getTime() < 7 * 60 * 1000;
}

// ============================================================ schermate
function viewCrea() {
  return h("div", { class: "view" },
    h("div", { class: "hero" }, h("p", { class: "eyebrow" }, "Studio AB · Video"), h("h1", {}, "Cosa creiamo oggi?"),
      h("p", { class: "muted" }, "Video, montaggi e voce per cantieri, progetti e presentazioni. Tutto gratuito.")),
    GROUPS.map(([g, label]) => [h("h2", { class: "group-title" }, label),
      h("div", { class: "type-grid" }, TYPES.filter((t) => t.g === g).map((t) => h("button", { class: "type-card", onclick: () => openForm(t.id) },
        h("span", { class: "type-icon" }, t.icon), h("span", { class: "type-title" }, t.title), h("span", { class: "type-sub" }, t.sub))))]));
}

const STATE_LABEL = { queued: "In coda", running: "In lavorazione", done: "Pronto", error: "Errore", cancelled: "Annullato" };

function viewVideo() {
  const list = h("div", { class: "job-list" });
  const refresh = async (btn) => {
    try {
      state.jobs = await S.listJobs();
      paint();
    } catch (e) { toast(e.message, "err"); }
  };
  function paint() {
    if (!state.jobs.length) { list.replaceChildren(h("div", { class: "empty" }, h("p", {}, "Nessun video ancora."), h("button", { class: "btn", onclick: () => { state.tab = "crea"; render(); } }, "Crea il primo"))); return; }
    list.replaceChildren(...state.jobs.map((j) => {
      const st = j.status || {};
      const thumb = h("div", { class: "job-thumb" }, h("span", {}, TYPES.find((t) => t.id === j.type)?.icon || "▣"));
      if (st.state === "done" && st.outputs?.thumb) S.getBlob(st.outputs.thumb).then((b) => b && thumb.replaceChildren(h("img", { src: URL.createObjectURL(b) }))).catch(() => {});
      return h("button", { class: `job ${st.state || "queued"}`, onclick: () => openJob(j) }, thumb,
        h("div", { class: "job-info" },
          h("div", { class: "job-title" }, j.title || j.type),
          h("div", { class: "job-meta" }, h("span", { class: `chip ${st.state || "queued"}` }, STATE_LABEL[st.state || "queued"]), " ", j.format ? `${j.format} · ` : "", ago(j.created)),
          st.state === "running" ? h("div", { class: "bar" }, h("i", { style: `width:${Math.round((st.progress || 0) * 100)}%` })) : null,
          st.state === "running" ? h("div", { class: "job-stage" }, `${st.stage || ""} · ${Math.round((st.progress || 0) * 100)}%`) : null,
          st.state === "error" ? h("div", { class: "job-stage err" }, st.error || "") : null));
    }));
  }
  if (state.jobs.length) paint(); else list.append(h("p", { class: "muted center" }, "Carico…"));
  refresh();
  clearInterval(state.timer);
  state.timer = setInterval(() => state.tab === "video" && !document.hidden && refresh(), 30000);
  return h("div", { class: "view" }, h("div", { class: "head-row" }, h("h1", {}, "I miei lavori"), h("button", { class: "icon-btn", onclick: () => refresh() }, "↻")), list);
}

async function openJob(j) {
  const st = j.status || {};
  const body = h("div", { class: "form" });
  const sh = sheet(j.title || "Risultato", body);
  if (st.state === "done") {
    const out = st.outputs || {};
    const kind = out.kind || "video";
    const files = out.files || [{ name: "video.mp4", path: out.video }];
    const main = out.main || out.video;
    const blobs = {};
    const get = async (f) => (blobs[f.path] ||= await S.getBlob(f.path));
    const mediaEl = async (f) => {
      const isV = f.name.endsWith(".mp4");
      const el = h(isV ? "video" : "audio", { controls: true, playsinline: true, class: isV ? "player" : "audio-player" });
      const wrap = h("div", { class: isV ? "player-wrap" : "audio-wrap" }, el);
      get(f).then((b) => { el.src = URL.createObjectURL(b); }).catch((e) => toast(e.message, "err"));
      return wrap;
    };
    if (kind === "testo") {
      const pre = h("div", { class: "text-out" }, "Carico il testo…");
      body.append(pre);
      get(files.find((f) => f.path === main) || files[0]).then(async (b) => { pre.textContent = await b.text(); }).catch(() => {});
      const sum = files.find((f) => f.name === "riassunto.txt");
      if (sum) { const sp = h("div", { class: "text-out summary" }); body.append(h("h3", {}, "Riassunto"), sp); get(sum).then(async (b) => (sp.textContent = await b.text())); }
    } else if (kind === "multi") {
      for (const f of files.filter((f) => f.name.endsWith(".mp4"))) body.append(h("h3", {}, f.name.replace(".mp4", "").replace("_", " ")), await mediaEl(f));
    } else {
      const m = files.find((f) => f.path === main) || files[0];
      body.append(await mediaEl(m));
      if (kind === "audio") for (const f of files.filter((f) => f !== m && /\.(mp3|wav)$/.test(f.name))) body.append(h("p", { class: "hint" }, f.name), await mediaEl(f));
    }
    if (st.prompt) body.append(h("p", { class: "hint" }, `Descrizione usata dal modello: ${st.prompt}`));
    body.append(h("section", { class: "card" }, h("h3", {}, "File"),
      files.filter((f) => !f.name.endsWith(".json")).map((f) => h("div", { class: "file-row" }, h("span", {}, f.name),
        h("button", { class: "btn small", onclick: (e) => busy(e.target, "…", async () => shareFile(await get(f), f.name, j)) }, Capacitor.isNativePlatform() ? "Condividi / Salva" : "Scarica")))));
    if (j.type === "montaggio_ai") {
      const txt = h("textarea", { rows: 3, placeholder: "Es. più veloce, apri con la terrazza, togli la scena del corridoio, titolo più corto" });
      body.append(h("section", { class: "card" }, h("h3", {}, "Modifica con istruzioni"), txt,
        h("p", { class: "hint" }, "Rifà il montaggio partendo da questo, senza ricaricare né rianalizzare le clip."),
        h("button", { class: "btn primary", onclick: (e) => busy(e.target, "Invio…", async () => {
          if (!txt.value.trim()) return toast("Scrivi cosa cambiare.", "err");
          const { id: _i, title: _t, created: _c, status: _s, revision: _r, revise_of: _ro, ...base } = j;
          const nid = S.newJobId();
          const job = { ...base, id: nid, type: "montaggio_ai", title: `${j.title} · modifica`, created: new Date().toISOString(), revise_of: j.id, revision: txt.value.trim() };
          await S.submitJob(job, []);
          sh.close(); toast("Modifica in coda ✓"); state.tab = "video"; render(); maybeSuggestStart();
        }) }, "Applica le modifiche")));
    }
    body.append(h("p", { class: "hint" }, `${st.seconds ? `Durata ${st.seconds} s · ` : ""}pronto in ${st.minutes || "?"} min`),
      h("button", { class: "btn ghost", onclick: () => duplicate(j) }, "Rifai con altre impostazioni"));
  } else {
    body.append(h("section", { class: "card" },
      h("h3", {}, STATE_LABEL[st.state || "queued"]),
      h("p", {}, st.stage || "In attesa del motore"),
      st.state === "running" ? h("div", { class: "bar" }, h("i", { style: `width:${Math.round((st.progress || 0) * 100)}%` })) : null,
      st.state === "error" ? h("pre", { class: "err-box" }, st.error || "", st.detail ? "\n\n" + st.detail.split("\n").slice(-8).join("\n") : "") : null,
      (st.state === "queued" || st.state === "running" || !st.state) ? h("button", { class: "btn ghost", onclick: async (e) => busy(e.target, "…", async () => { await S.cancelJob(j.id); toast("Annullamento richiesto"); sh.close(); }) }, "Annulla") : null));
  }
  body.append(h("button", { class: "btn danger", onclick: (e) => { if (confirm("Eliminare definitivamente questo lavoro e i suoi file dall'archivio?")) busy(e.target, "Elimino…", async () => { await S.deleteJob(j); state.jobs = state.jobs.filter((x) => x.id !== j.id); sh.close(); render(); toast("Eliminato"); }); } }, "Elimina"));
}

function duplicate(j) {
  toast("Riapro il modulo: ricarica le immagini e cambia le impostazioni.");
  openForm(j.type);
}

async function shareFile(blob, fname, j) {
  const base = (j.title || "studio-ab").replace(/[^\p{L}\p{N} _-]+/gu, "").trim().replace(/\s+/g, "-").slice(0, 40) || "studio-ab";
  const name = `${base}-${fname}`;
  if (!Capacitor.isNativePlatform()) {
    h("a", { href: URL.createObjectURL(blob), download: name }).click();
    return;
  }
  const { Filesystem, Directory } = await import("@capacitor/filesystem");
  const { Share } = await import("@capacitor/share");
  const b64 = await new Promise((r) => { const fr = new FileReader(); fr.onload = () => r(String(fr.result).split(",")[1]); fr.readAsDataURL(blob); });
  const res = await Filesystem.writeFile({ path: name, data: b64, directory: Directory.Cache });
  await Share.share({ title: j.title, files: [res.uri], dialogTitle: "Condividi o salva" });
}

// ---------------------------------------------------------------- avatar
function viewAvatar() {
  const list = h("div", { class: "avatar-list" }, h("p", { class: "muted center" }, "Carico…"));
  const paint = (avs) => list.replaceChildren(
    ...avs.map((a) => h("div", { class: "avatar-card" }, h("img", { src: a.thumb || "" }),
      h("div", {}, h("div", { class: "job-title" }, a.name), h("div", { class: "job-meta" }, `${a.photos?.length || 0} foto · ${a.voice ? "voce registrata" : "senza voce"}`)),
      h("button", { class: "icon-btn", onclick: (e) => { if (confirm(`Eliminare l'avatar ${a.name}?`)) busy(e.target, "…", async () => { await S.deleteAvatar(a.id); paint(await loadAvatars(true)); }); } }, "🗑"))),
    avs.length ? null : h("div", { class: "empty" }, h("p", {}, "Crea il tuo avatar: bastano 1–3 foto e un minuto di voce. Puoi anche salvare solo una voce.")));
  if (S.isConfigured()) loadAvatars(true).then(paint).catch((e) => toast(e.message, "err"));
  else list.replaceChildren(h("p", { class: "muted center" }, "Collega prima l'archivio nella scheda Motore."));
  return h("div", { class: "view" }, h("div", { class: "head-row" }, h("h1", {}, "Avatar"), h("button", { class: "btn small", onclick: newAvatar }, "+ Nuovo")), list);
}

function initialsThumb(name) {
  const c = document.createElement("canvas");
  c.width = c.height = 160;
  const x = c.getContext("2d");
  x.fillStyle = "#152033"; x.fillRect(0, 0, 160, 160);
  x.fillStyle = "#c9a96e"; x.font = "600 64px Cormorant, Georgia, serif"; x.textAlign = "center"; x.textBaseline = "middle";
  x.fillText(name.split(/\s+/).map((w) => w[0]).join("").slice(0, 2).toUpperCase(), 80, 86);
  return c.toDataURL("image/jpeg", 0.85);
}

const READ_TEXT = "Buongiorno, sono qui per presentarvi un nuovo progetto residenziale. Ogni dettaglio è stato pensato per offrire comfort, luce e qualità. Le finiture sono di pregio, gli spazi sono ampi e luminosi, e la posizione è comoda per raggiungere il centro e i servizi. Vi aspetto per una visita: sarà un piacere accompagnarvi.";

function newAvatar() {
  if (!S.isConfigured()) return toast("Collega prima l'archivio nella scheda Motore.", "err");
  const name = h("input", { placeholder: "Nome (es. Antonella)" });
  const gender = segmented([["donna", "Donna"], ["uomo", "Uomo"]], "donna");
  const photos = imagePicker({ multiple: true, max: 3, label: "Aggiungi foto", hint: "Foto nitide, viso frontale ben illuminato, mezzo busto, sfondo semplice. La prima è quella principale. Per una sola voce (senza video) puoi non mettere foto." });
  const rec = audioRecorder({ prompt: READ_TEXT });
  const consent = toggle("Sono la persona ritratta, oppure ho il suo consenso scritto a creare e usare questo avatar.", false);
  const save = h("button", { class: "btn primary big" }, "Salva avatar");
  const body = h("div", { class: "form" },
    h("section", { class: "card" }, field("Nome", name), field("Genere (serve al modello video)", gender.el)),
    h("section", { class: "card" }, h("h3", {}, "Foto"), photos.el),
    h("section", { class: "card" }, h("h3", {}, "Voce (per la voce clonata)"), h("p", { class: "hint" }, "Leggi questo testo con calma, 30–60 secondi, in una stanza silenziosa."), rec.el),
    h("section", { class: "card" }, consent.el), save);
  const sh = sheet("Nuovo avatar", body);
  save.addEventListener("click", () => busy(save, "Carico…", async () => {
    try {
      if (!name.value.trim()) throw new Error("Scrivi il nome.");
      if (!photos.items.length && !rec.blob) throw new Error("Aggiungi almeno una foto oppure registra la voce.");
      if (!consent.value) throw new Error("Serve il consenso della persona ritratta.");
      const id = `${name.value.trim().toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 20)}-${S.randomId(4)}`;
      const meta = { id, name: name.value.trim(), genere: gender.value, consent: true, consent_ts: new Date().toISOString(), created: new Date().toISOString(), thumb: photos.items[0] ? await thumbDataUrl(photos.items[0].blob) : initialsThumb(name.value.trim()) };
      await S.saveAvatar(meta, photos.items.map((p) => p.blob), rec.blob);
      sh.close();
      toast("Avatar salvato ✓");
      state.avatars = null;
      render();
    } catch (e) { toast(e.message, "err"); }
  }));
}

// ---------------------------------------------------------------- motore e impostazioni
function viewMotore() {
  const s = S.getSettings();
  const v = h("div", { class: "view" }, h("h1", {}, "Motore"));
  if (!S.isConfigured()) {
    const tok = h("input", { placeholder: "hf_…", autocomplete: "off" });
    const go = h("button", { class: "btn primary" }, "Collega");
    go.onclick = () => busy(go, "Collego…", async () => {
      try { await S.connect(tok.value.trim()); toast("Archivio collegato ✓"); render(); } catch (e) { toast(`Token non valido o senza permessi di scrittura (${e.message})`, "err"); }
    });
    v.append(h("section", { class: "card" }, h("h3", {}, "1 · Collega l'archivio gratuito"),
      h("p", {}, "Incolla il token di Hugging Face (permesso di scrittura). L'app crea da sola l'archivio privato «studioab-video»."),
      field("Token Hugging Face", tok), go,
      h("p", { class: "hint" }, "Dove trovarlo: huggingface.co → Settings → Access Tokens → Create new token → tipo «Write». Istruzioni complete nella guida.")));
    return v;
  }

  const card = h("section", { class: "card engine" }, h("p", { class: "muted" }, "Controllo il motore…"));
  const paintHb = (hb) => {
    const on = engineOn(hb);
    const starting = !on && state.startedAt && Date.now() - state.startedAt < 20 * 60 * 1000;
    card.replaceChildren(
      h("div", { class: "engine-head" }, h("span", { class: `dot ${on ? "on" : starting ? "wait" : ""}` }),
        h("h3", {}, on ? (hb.job ? "Al lavoro" : "Acceso, in attesa") : starting ? "In accensione su Kaggle…" : "Spento")),
      starting ? h("p", {}, `Richiesta inviata alle ${new Date(state.startedAt).toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit" })}. Kaggle impiega 3–10 minuti (la prima volta anche di più): il pallino diventa verde da solo. Per vedere cosa sta facendo tocca «Apri su Kaggle».`) : null,
      on && hb.job ? h("p", {}, `${hb.job_title || hb.job}: ${hb.stage || ""} (${Math.round((hb.progress || 0) * 100)}%)`) : null,
      hb ? h("p", { class: "hint" }, `Ultimo segnale ${ago(hb.ts)}${hb.version ? ` · versione ${hb.version}` : ""}${hb.gpu ? ` · ${hb.gpu}` : ""}${hb.avg_job_min ? ` · media ${hb.avg_job_min} min a video` : ""}`) : h("p", { class: "hint" }, "Il motore non è mai stato avviato."),
      h("div", { class: "row wrap" },
        h("button", { class: "btn primary", onclick: (e) => busy(e.target, "Avvio…", async () => {
          try {
            // «Riavvia»: prima spegne il motore acceso, così non resta in giro una versione vecchia
            if (on) await S.stopEngine();
            const r = await startEngine();
            state.startedAt = Date.now();
            paintHb(state.hb);
            toast(`Motore in avvio (versione ${r.version ?? "nuova"}): pronto tra 3–10 minuti.`);
          } catch (err) {
            alert(`Il motore non è partito.\n\n${err.message}\n\nFai uno screenshot di questo messaggio e mandalo a chi ti assiste.`);
            if (confirm("Vuoi aprire il notebook su Kaggle e avviarlo a mano (Save Version → Save & Run All)?")) openExternal(kernelUrl());
          }
        }) }, on ? "Riavvia" : "Avvia motore"),
        h("button", { class: "btn ghost", onclick: () => openExternal(kernelUrl()) }, "Apri su Kaggle"),
        on ? h("button", { class: "btn ghost", onclick: (e) => busy(e.target, "…", async () => { await S.stopEngine(); toast("Spegnimento richiesto: finisce il video in corso."); }) }, "Spegni") : null));
  };
  S.heartbeat().then((hb) => { state.hb = hb; paintHb(hb); }).catch(() => paintHb(null));
  // controlla da solo ogni 30 secondi mentre la scheda Motore è aperta
  clearInterval(state.hbTimer);
  state.hbTimer = setInterval(() => {
    if (state.tab !== "motore" || document.hidden || !card.isConnected) return;
    S.heartbeat().then((hb) => { state.hb = hb; paintHb(hb); }).catch(() => {});
  }, 30000);
  v.append(card);

  // Kaggle
  const ku = h("input", { value: s.kaggleUser, placeholder: "nome utente Kaggle", autocomplete: "off" });
  const kk = h("input", { value: s.kaggleKey, placeholder: "chiave API", type: "password", autocomplete: "off" });
  const idle = h("input", { type: "number", min: 5, max: 120, value: s.idleMin });
  const qual = segmented([["veloce", "Veloce"], ["alta", "Alta"], ["massima", "Massima"]], s.quality || "alta");
  v.append(h("section", { class: "card" }, h("h3", {}, "Kaggle (GPU gratuita)"), field("Utente", ku), field("Chiave API", kk, "kaggle.com → Settings → API → Create New Token."),
    field("Spegni dopo minuti senza lavori", idle),
    field("Qualità dei video AI", qual.el, "Alta è la scelta consigliata. Massima: più dettagli ma più lenta. Vale dalla prossima accensione del motore."),
    h("button", { class: "btn", onclick: () => { S.saveSettings({ kaggleUser: ku.value.trim(), kaggleKey: kk.value.trim(), idleMin: Number(idle.value) || 20, quality: qual.value }); toast("Salvato ✓"); } }, "Salva")));

  // Notifiche
  v.append(h("section", { class: "card" }, h("h3", {}, "Notifiche sul telefono"),
    h("p", {}, "Installa l'app gratuita ntfy, tocca + e iscriviti a questo argomento:"),
    h("div", { class: "code-row" }, h("code", {}, s.ntfyTopic), h("button", { class: "btn small", onclick: () => navigator.clipboard?.writeText(s.ntfyTopic).then(() => toast("Copiato")) }, "Copia")),
    h("p", { class: "hint" }, "Il nome è casuale e segreto: chi non lo conosce non vede le tue notifiche.")));

  // Marchio
  const logoIn = h("input", { type: "file", accept: "image/png,image/*" });
  const contacts = h("textarea", { rows: 3 }, (s.contacts || []).join("\n"));
  const outroT = h("input", { value: s.outroTitle || "Contattaci" });
  const lpos = select([["tr", "In alto a destra"], ["tl", "In alto a sinistra"], ["tc", "In alto al centro"], ["br", "In basso a destra"], ["bl", "In basso a sinistra"]], s.logoPos || "tr");
  v.append(h("section", { class: "card" }, h("h3", {}, "Marchio"),
    field(s.hasLogo ? "Logo (caricato ✓ – scegli per sostituirlo)" : "Logo (PNG con sfondo trasparente)", logoIn),
    field("Posizione del logo", lpos), field("Titolo del cartello finale", outroT), field("Contatti nel cartello finale (una riga ciascuno)", contacts),
    h("button", { class: "btn", onclick: (e) => busy(e.target, "Salvo…", async () => {
      try {
        if (logoIn.files[0]) { await S.put([{ path: "brand/logo.png", content: logoIn.files[0] }], "logo"); S.saveSettings({ hasLogo: true }); }
        S.saveSettings({ contacts: contacts.value.split("\n").map((x) => x.trim()).filter(Boolean), outroTitle: outroT.value.trim() || "Contattaci", logoPos: lpos.value });
        toast("Marchio salvato ✓");
        render();
      } catch (err) { toast(err.message, "err"); }
    }) }, "Salva marchio")));

  v.append(h("section", { class: "card" }, h("h3", {}, "Archivio"), h("p", {}, `huggingface.co/datasets/${s.hfRepo} (privato)`),
    h("button", { class: "btn ghost", onclick: () => { if (confirm("Scollegare l'archivio da questo telefono? I file restano su Hugging Face.")) { S.saveSettings({ hfToken: "", hfRepo: "" }); render(); } } }, "Scollega")));
  return v;
}

// ============================================================ struttura
const TABS = [["crea", "Crea", "✦"], ["video", "Lavori", "▶"], ["avatar", "Avatar", "◉"], ["motore", "Motore", "⚙"]];

function render() {
  clearInterval(state.timer);
  const views = { crea: viewCrea, video: viewVideo, avatar: viewAvatar, motore: viewMotore };
  const pill = h("button", { class: "status-pill", onclick: () => { state.tab = "motore"; render(); } }, h("span", { class: `dot ${engineOn(state.hb) ? "on" : ""}` }), engineOn(state.hb) ? "Motore acceso" : "Motore spento");
  document.body.querySelector("#app").replaceChildren(
    h("header", { class: "top" }, h("div", { class: "brand" }, h("span", { class: "mark" }, "AB"), h("span", {}, "Studio AB ", h("em", {}, "Video"))), S.isConfigured() ? pill : null),
    h("main", {}, views[state.tab]()),
    h("nav", { class: "tabs" }, TABS.map(([id, label, ic]) => h("button", { class: state.tab === id ? "on" : "", onclick: () => { state.tab = id; render(); } }, h("span", { class: "ic" }, ic), h("span", {}, label)))));
}

render();
if (S.isConfigured()) S.heartbeat().then((hb) => { state.hb = hb; if (state.tab !== "motore") render(); }).catch(() => {});
if (!S.isConfigured()) { state.tab = "motore"; render(); }
