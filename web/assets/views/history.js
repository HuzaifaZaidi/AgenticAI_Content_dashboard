import { api } from "../api.js";
import { byId, clear, h, message } from "../dom.js";

let renderVersion = 0;

export async function renderHistory() {
  const version = ++renderVersion;
  const container = byId("history-table");
  clear(container);
  container.append(message("Loading history...", "info"));

  try {
    const data = await api.history();
    if (version !== renderVersion) return;
    clear(container);

    if (!data.rows.length) {
      container.append(
        message(
          "No generations yet. Generate a lesson or quiz to start the history.",
          "info"
        )
      );
      return;
    }

    container.append(
      h(
        "table",
        { class: "data-table" },
        h(
          "thead",
          {},
          h(
            "tr",
            {},
            ...["Lesson", "Kind", "Prompt", "Model", "Tokens", "Created (UTC)"].map(
              (label) => h("th", {}, label)
            )
          )
        ),
        h(
          "tbody",
          {},
          data.rows.map((row) =>
            h(
              "tr",
              {},
              h("td", {}, row.lesson_name),
              h("td", {}, row.kind),
              h("td", {}, row.prompt_version),
              h("td", {}, row.model),
              h("td", {}, `${row.tokens_in || 0} / ${row.tokens_out || 0}`),
              h("td", {}, row.created_at)
            )
          )
        )
      )
    );
  } catch (error) {
    if (version !== renderVersion) return;
    clear(container);
    container.append(message(error.message, "error"));
  }
}
