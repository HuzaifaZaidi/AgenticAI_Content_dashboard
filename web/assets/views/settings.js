import { api } from "../api.js";
import { state } from "../state.js";
import { byId, clear, h, message } from "../dom.js";

export function renderSettings() {
  const container = byId("settings");
  clear(container);

  const config = state.config;

  container.append(
    h(
      "div",
      { class: "summary-grid" },
      h(
        "div",
        { class: "lesson-card" },
        h("strong", {}, "DeepSeek API key"),
        h(
          "p",
          {},
          config.configured
            ? "Status: Configured for this session"
            : "Status: Not configured"
        ),
        config.configured
          ? null
          : message(
              "Set your DeepSeek API key below before generating.",
              "warning"
            )
      ),
      h(
        "div",
        { class: "lesson-card" },
        h("strong", {}, "DeepSeek model"),
        h("p", {}, `Current model: ${config.model}`),
        h("p", { class: "muted" }, `Base URL: ${config.baseUrl}`)
      )
    )
  );

  const saved = state.settingsSaved;
  state.settingsSaved = false;
  if (saved) {
    container.append(message("Settings saved for this session.", "success"));
  }
  const error = state.settingsError;
  state.settingsError = "";
  if (error) {
    container.append(message(error, "error"));
  }

  const model = h("input", {
    type: "text",
    id: "settings-model",
    value: config.model,
  });
  const key = h("input", {
    type: "password",
    id: "settings-key",
    value: "",
    placeholder: config.configured
      ? "Leave blank to keep the current session key"
      : "Enter your DeepSeek API key",
  });
  const clearKey = h("input", {
    type: "checkbox",
    id: "settings-clear",
  });
  const submit = h("button", { type: "submit" }, "Save settings");

  const form = h(
    "form",
    {},
    h(
      "div",
      { class: "form-row" },
      h("label", { for: "settings-model" }, "DeepSeek model"),
      model
    ),
    h(
      "div",
      { class: "form-row" },
      h("label", { for: "settings-key" }, "DeepSeek API key"),
      key
    ),
    h(
      "label",
      { class: "check" },
      clearKey,
      "Remove the key from this session"
    ),
    h("div", { class: "actions" }, submit)
  );

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    state.settingsSaved = false;
    state.settingsError = "";
    try {
      const saved = await api.saveConfig({
        model: model.value,
        api_key: key.value,
        clear_key: clearKey.checked,
      });
      state.config = {
        configured: saved.configured,
        model: saved.model,
        baseUrl: saved.base_url,
      };
      state.settingsSaved = true;
    } catch (error) {
      state.settingsError = error.message;
    }
    renderSettings();
  });

  container.append(form);
}
