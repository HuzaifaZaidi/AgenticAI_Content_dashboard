import { api } from "./api.js";
import { state } from "./state.js";
import { byId } from "./dom.js";
import { renderCurriculum } from "./views/curriculum.js";
import { renderHistory } from "./views/history.js";
import { renderSettings } from "./views/settings.js";

const VIEWS = {
  curriculum: renderCurriculum,
  history: renderHistory,
  settings: renderSettings,
};

const NAV_IDS = {
  curriculum: "nav-curriculum",
  history: "nav-history",
  settings: "nav-settings",
};

function showBanner(text, kind = "warning") {
  const banner = byId("global-banner");
  banner.textContent = text;
  banner.className = `banner ${kind}`;
  banner.hidden = false;
}

function clearBanner() {
  const banner = byId("global-banner");
  banner.textContent = "";
  banner.hidden = true;
}

function renderChrome() {
  const catalog = state.catalog;
  if (!catalog) return;

  byId("data-source").textContent =
    catalog.source === "live"
      ? "Data: LIVE Metabase"
      : "Data: SAMPLE (synthetic)";

  const counts = catalog.counts;
  byId("counts").textContent =
    `Data source: ${catalog.data_source_label} · ` +
    `${counts.cohorts} cohorts · ${counts.courses} courses · ` +
    `${counts.tracks} tracks · ${counts.modules} modules · ` +
    `${counts.chapters} chapters · ${counts.lessons} lessons`;

  if (catalog.error) {
    showBanner(
      "Live Metabase is unavailable, so the app is showing synthetic " +
        `sample data. ${catalog.error}`,
      "warning"
    );
  } else {
    clearBanner();
  }
}

function route() {
  const requested = location.hash.replace(/^#\//, "") || "curriculum";
  const view = VIEWS[requested] ? requested : "curriculum";
  state.view = view;

  for (const name of Object.keys(VIEWS)) {
    byId(`view-${name}`).hidden = name !== view;
    byId(NAV_IDS[name]).classList.toggle("active", name === view);
  }
  VIEWS[view]();
}

function bindNavigation() {
  for (const [view, id] of Object.entries(NAV_IDS)) {
    byId(id).addEventListener("click", () => {
      location.hash = `#/${view}`;
      route();
    });
  }
  window.addEventListener("hashchange", route);
}

function normalizeConfig(config) {
  return {
    configured: config.configured,
    model: config.model,
    baseUrl: config.base_url,
  };
}

async function loadConfig() {
  try {
    state.config = normalizeConfig(await api.getConfig());
  } catch {
    state.config = { configured: false, model: "", baseUrl: "" };
  }
}

async function loadCatalog() {
  state.catalog = await api.catalog();
  renderChrome();
}

async function reload() {
  try {
    await api.reload();
    await loadCatalog();
    route();
  } catch (error) {
    showBanner(error.message, "error");
  }
}

async function boot() {
  bindNavigation();
  byId("reload-data").addEventListener("click", reload);

  window.addEventListener("session-reset", () => {
    state.config = { configured: false, model: "", baseUrl: "" };
    state.settingsSaved = false;
    if (state.view === "settings") renderSettings();
  });

  try {
    await api.createSession();
    await loadConfig();
    await loadCatalog();
    route();
  } catch (error) {
    showBanner(error.message, "error");
    route();
  }
}

boot();
