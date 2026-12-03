// Page de la série sur Disney+, utilisée quand on n'a pas le lien direct de l'épisode.
const DISNEY_SERIES = "https://www.disneyplus.com/fr-fr/browse/entity-cac75c8f-a9e2-4d95-ac73-1cf1cc7b9568";
const HISTORY_SIZE = 4;

// Préréglages de saisons : [première, dernière]. null = dernière saison disponible.
const SEASON_PRESETS = {
  all: [1, null],
  gold: [3, 17],
  mid: [18, 25],
  late: [26, null],
};

const $ = (id) => document.getElementById(id);
const el = {
  still: $("still"),
  title: $("title"),
  meta: $("meta"),
  synopsis: $("synopsis"),
  seasons: $("seasons"),
  seasonMin: $("season-min"),
  seasonMax: $("season-max"),
  rangeLabel: $("range-label"),
  rangeFill: $("range-fill"),
  rating: $("rating"),
  watch: $("watch"),
  roll: $("roll"),
  history: $("history"),
  theme: $("theme"),
};

const store = {
  get(key, fallback) {
    try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
  },
  set(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* navigation privée */ }
  },
};

const fmtRating = (r) => r.toFixed(1).replace(".", ",");

let episodes = [];
let byId = new Map();
let recent = store.get("history", []);
let lastSeason = 1;

function seasonRange() {
  return [parseInt(el.seasonMin.value, 10), parseInt(el.seasonMax.value, 10)];
}

function presetRange(name) {
  const p = SEASON_PRESETS[name];
  return p ? [p[0], Math.min(p[1] ?? lastSeason, lastSeason)] : null;
}

// Met à jour les curseurs, le libellé et la barre entre les deux poignées.
function setRange(lo, hi) {
  el.seasonMin.value = lo;
  el.seasonMax.value = hi;
  el.rangeLabel.textContent = lo === hi ? `${lo}` : `${lo} – ${hi}`;
  const pct = (v) => ((v - 1) / Math.max(1, lastSeason - 1)) * 100;
  const pos = (v) => `calc(${pct(v)}% + ${7 - pct(v) * 0.14}px)`;
  el.rangeFill.style.left = pos(lo);
  el.rangeFill.style.width = `calc(${pos(hi)} - ${pos(lo)})`;
  // Si les poignées se chevauchent à droite, celle de gauche doit rester attrapable.
  el.seasonMin.style.zIndex = lo > lastSeason / 2 ? 2 : 1;
}

// Sélectionne le préréglage qui correspond à la fourchette, sinon « Fourchette ».
function syncPreset() {
  const [lo, hi] = seasonRange();
  const match = Object.keys(SEASON_PRESETS).find((name) => {
    const r = presetRange(name);
    return r[0] === lo && r[1] === hi;
  });
  el.seasons.value = match ?? "custom";
}

function pool() {
  const [lo, hi] = seasonRange();
  const min = parseFloat(el.rating.value) || 0;
  return episodes.filter((ep) => ep.s >= lo && ep.s <= hi && (min === 0 || (ep.r ?? 0) >= min));
}

function pick() {
  const candidates = pool();
  if (!candidates.length) return null;
  // Évite de retomber sur un épisode récent si on a le choix.
  const fresh = candidates.filter((ep) => !recent.includes(ep.id));
  const list = fresh.length ? fresh : candidates;
  return list[Math.floor(Math.random() * list.length)];
}

function setImage(url) {
  if (!url) {
    el.still.style.backgroundImage = "none";
    return;
  }
  el.still.classList.add("loading");
  const img = new Image();
  img.onload = img.onerror = () => {
    el.still.style.backgroundImage = `url("${url}")`;
    el.still.classList.remove("loading");
  };
  img.src = url;
}

function show(ep, { remember = true } = {}) {
  el.title.textContent = ep.t;
  const parts = [`Saison ${ep.s}`, `Épisode ${ep.e}`];
  if (ep.r) parts.push(`IMDb ${fmtRating(ep.r)}`);
  parts.push(ep.y);
  el.meta.textContent = parts.join(" · ");
  el.synopsis.textContent = ep.syn ?? "";
  el.watch.href = ep.d ?? DISNEY_SERIES;
  el.watch.title = ep.d ? "Ouvrir l’épisode sur Disney+" : "Ouvrir la série sur Disney+";
  setImage(ep.img);
  document.title = `${ep.t} — Simpsons au hasard`;
  try { window.history.replaceState(null, "", `#${ep.id}`); } catch { /* file:// selon le navigateur */ }

  if (remember) {
    recent = [ep.id, ...recent.filter((id) => id !== ep.id)].slice(0, HISTORY_SIZE + 1);
    store.set("history", recent);
  }
  renderHistory(ep.id);
}

function renderHistory(currentId) {
  el.history.replaceChildren(
    ...recent
      .filter((id) => id !== currentId && byId.has(id))
      .slice(0, HISTORY_SIZE)
      .map((id) => {
        const ep = byId.get(id);
        const li = document.createElement("li");
        const btn = document.createElement("button");
        btn.type = "button";
        btn.textContent = `${ep.id} ${ep.t}`;
        btn.addEventListener("click", () => show(ep));
        const note = document.createElement("span");
        note.textContent = ep.r ? fmtRating(ep.r) : "";
        li.append(btn, note);
        return li;
      })
  );
}

function roll() {
  const ep = pick();
  if (ep) {
    show(ep);
  } else {
    el.title.textContent = "Aucun épisode";
    el.meta.textContent = "Élargis les saisons ou baisse la note minimum.";
    el.synopsis.textContent = "";
  }
}

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  localStorage.setItem("theme", theme);
  document.querySelector('meta[name="theme-color"]').content = theme === "dark" ? "#201c18" : "#f8da62";
}

// Bouton « Installer l'appli » : utilise l'invite native du navigateur quand
// elle existe, sinon explique la manip selon le téléphone.
function setupInstall() {
  const box = $("install");
  const btn = $("install-btn");
  const help = $("install-help");
  const standalone = matchMedia("(display-mode: standalone)").matches || navigator.standalone;
  const mobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
  if (standalone) return;

  let deferred = null;
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferred = e;
    box.hidden = false;
  });
  window.addEventListener("appinstalled", () => { box.hidden = true; });

  if (mobile) box.hidden = false;

  btn.addEventListener("click", async () => {
    if (deferred) {
      deferred.prompt();
      await deferred.userChoice.catch(() => {});
      deferred = null;
      return;
    }
    const ios = /iPhone|iPad|iPod/i.test(navigator.userAgent);
    help.innerHTML = ios
      ? "Touche <b>Partager</b> (carré avec une flèche), puis <b>Sur l’écran d’accueil</b>."
      : "Ouvre le menu <b>⋮</b> ou <b>⋯</b> du navigateur, puis <b>Ajouter à l’écran d’accueil</b> " +
        "ou <b>Installer l’application</b>. Si l’option n’existe pas dans Brave, ouvre ce site " +
        "dans <b>Chrome</b> : l’installation y est toujours proposée.";
    help.hidden = !help.hidden;
  });
}

function init() {
  setupInstall();
  // Les données sont chargées par data/episodes.js (balise <script>), ce qui
  // fonctionne aussi quand on ouvre index.html directement depuis le disque.
  episodes = window.EPISODES ?? [];
  if (!episodes.length) {
    el.title.textContent = "Oups";
    el.meta.textContent = "Impossible de charger la liste des épisodes.";
    return;
  }
  byId = new Map(episodes.map((ep) => [ep.id, ep]));
  lastSeason = Math.max(...episodes.map((ep) => ep.s));
  for (const input of [el.seasonMin, el.seasonMax]) input.max = lastSeason;
  el.seasons.querySelector('[value="late"]').textContent = `Saisons 26–${lastSeason}`;

  // Filtres mémorisés
  const saved = store.get("filters", {});
  const clamp = (v, d) => Math.min(Math.max(parseInt(v, 10) || d, 1), lastSeason);
  const savedRange = presetRange(saved.seasons) ?? [clamp(saved.lo, 1), clamp(saved.hi, lastSeason)];
  setRange(Math.min(...savedRange), Math.max(...savedRange));
  syncPreset();
  if (saved.rating) el.rating.value = saved.rating;

  const saveFilters = () => {
    const [lo, hi] = seasonRange();
    store.set("filters", { seasons: el.seasons.value, lo, hi, rating: el.rating.value });
  };

  el.seasons.addEventListener("change", () => {
    const r = presetRange(el.seasons.value);
    if (r) setRange(...r);
    saveFilters();
    roll();
  });

  // Curseurs : les poignées ne peuvent pas se croiser.
  el.seasonMin.addEventListener("input", () => {
    const [lo, hi] = seasonRange();
    setRange(Math.min(lo, hi), hi);
    syncPreset();
  });
  el.seasonMax.addEventListener("input", () => {
    const [lo, hi] = seasonRange();
    setRange(lo, Math.max(lo, hi));
    syncPreset();
  });
  for (const input of [el.seasonMin, el.seasonMax]) {
    input.addEventListener("change", () => { saveFilters(); roll(); });
  }

  el.rating.addEventListener("change", () => { saveFilters(); roll(); });

  el.roll.addEventListener("click", roll);
  el.theme.addEventListener("click", () =>
    setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
  setTheme(document.documentElement.dataset.theme);

  // Espace ou R pour retirer au sort
  document.addEventListener("keydown", (e) => {
    if (e.target.closest("select, input, textarea") || e.metaKey || e.ctrlKey) return;
    if (e.key === " " || e.key.toLowerCase() === "r") { e.preventDefault(); roll(); }
  });

  // Lien partagé (#S04E12) : on affiche cet épisode, sinon on tire au sort.
  const shared = byId.get(location.hash.slice(1).toUpperCase());
  if (shared) show(shared, { remember: false });
  else roll();

  window.addEventListener("hashchange", () => {
    const ep = byId.get(location.hash.slice(1).toUpperCase());
    if (ep) show(ep);
  });
}

init();
