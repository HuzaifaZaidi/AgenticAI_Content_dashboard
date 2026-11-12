import { api } from "../api.js";
import { state } from "../state.js";
import { h, message } from "../dom.js";
import { renderQuiz } from "../quiz.js";

let activeTab = "html";

export function setActiveTab(kind) {
  activeTab = kind;
}

export function renderOutput(panel, rerender) {
  const tabs = h(
    "div",
    { class: "tabs", id: "output-tabs" },
    tabButton("html", "Generated HTML", rerender),
    tabButton("quiz", "Generated Quiz", rerender)
  );
  panel.append(tabs);

  const body = h("div", { id: `output-${activeTab}` });
  panel.append(body);

  const job =
    state.job &&
    state.selected &&
    state.job.lesson_id === state.selected.lesson.id
      ? state.job
      : null;

  if (activeTab === "html") renderHtml(body, job, rerender);
  else renderQuizTab(body, job, rerender);
}

function tabButton(kind, label, rerender) {
  return h(
    "button",
    {
      type: "button",
      class: `tab${activeTab === kind ? " active" : ""}`,
      onclick: () => {
        activeTab = kind;
        rerender();
      },
    },
    label
  );
}

function pendingText(job, kind) {
  const fallback =
    kind === "html"
      ? "Select Generate Content to create the lesson material."
      : "Select Generate Content to create the MCQ quiz.";
  if (!job) return fallback;
  if (job.stage === "loading_source") return "Loading source...";
  if (job.stage === "generating_lesson" && kind === "html") {
    return "Generating lesson...";
  }
  if (job.stage === "generating_quiz" && kind === "quiz") {
    return "Generating quiz...";
  }
  return fallback;
}

function metadata(state) {
  return (
    `${state.model} · ${state.prompt_version} · ` +
    `${state.tokens_in || 0} in / ${state.tokens_out || 0} out tokens`
  );
}

function renderHtml(body, job, rerender) {
  const result = job?.lesson;

  if (result?.status === "failed") {
    body.append(message(result.error || "Lesson generation failed.", "error"));
  } else if (result?.status === "succeeded") {
    body.append(h("p", { class: "tree-caption" }, metadata(result)));
    body.append(
      h("iframe", {
        class: "preview-frame",
        sandbox: "",
        srcdoc: result.full_html,
        title: "Generated lesson preview",
      })
    );
  } else {
    body.append(message(pendingText(job, "html"), "info"));
  }

  if (result?.history_warning) {
    body.append(message(result.history_warning, "warning"));
  }

  const edit = h(
    "button",
    { type: "button", class: "secondary", disabled: true },
    "Edit"
  );
  const download = h(
    "button",
    {
      type: "button",
      id: "download-html",
      disabled: result?.status !== "succeeded",
    },
    "Download HTML"
  );
  download.addEventListener("click", () => downloadJob("html", rerender));

  body.append(h("div", { class: "actions" }, edit, download));
}

function renderQuizTab(body, job, rerender) {
  const result = job?.quiz;

  if (result?.status === "failed") {
    body.append(message(result.error || "Quiz generation failed.", "error"));
  } else if (result?.status === "succeeded" && result.quiz_doc) {
    body.append(h("p", { class: "tree-caption" }, metadata(result)));
    renderQuiz(body, result.quiz_doc);
  } else {
    body.append(message(pendingText(job, "quiz"), "info"));
  }

  if (result?.history_warning) {
    body.append(message(result.history_warning, "warning"));
  }

  const edit = h(
    "button",
    { type: "button", class: "secondary", disabled: true },
    "Edit"
  );
  const download = h(
    "button",
    {
      type: "button",
      id: "download-quiz",
      disabled: result?.status !== "succeeded",
    },
    "Download Excel"
  );
  download.addEventListener("click", () => downloadJob("quiz", rerender));

  body.append(h("div", { class: "actions" }, edit, download));
}

async function downloadJob(kind, rerender) {
  if (!state.job?.id) return;
  try {
    const response = await api.download(
      `/api/jobs/${state.job.id}/download/${kind}`
    );
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    const disposition = response.headers.get("content-disposition") || "";
    const match = disposition.match(/filename="([^"]+)"/);
    anchor.href = url;
    anchor.download =
      match?.[1] || (kind === "html" ? "lesson.html" : "lesson.xlsx");
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  } catch (error) {
    state.generationNotice = error.message;
    if (state.view === "curriculum") rerender();
  }
}
