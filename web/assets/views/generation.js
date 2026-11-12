import { api } from "../api.js";
import { state } from "../state.js";
import { byId, clear, h, message } from "../dom.js";
import { renderOutput, setActiveTab } from "./output.js";

let pollTimer = null;
let shownLessonId = null;

export function renderGeneration() {
  const panel = byId("generation-panel");
  clear(panel);
  panel.append(h("h3", {}, "Generate Content for Lesson"));

  if (!state.config.configured) {
    panel.append(
      message(
        "Set your DeepSeek API key in Settings before generating. " +
          "Your key is used only for your session.",
        "warning"
      )
    );
  }

  const path = state.selected;
  if (!path) {
    panel.append(message("Select a lesson from the tree.", "info"));
    return;
  }

  panel.append(lessonCard(path));
  panel.append(activitiesBlock());
  panel.append(optionsBlock());

  if (state.generationNotice) {
    panel.append(message(state.generationNotice, "info"));
  }
  if (state.job?.error && state.job.lesson_id === path.lesson.id) {
    panel.append(message(state.job.error, "error"));
  }

  if (path.lesson.id !== shownLessonId) {
    setActiveTab("html");
    shownLessonId = path.lesson.id;
  }
  renderOutput(panel, renderGeneration);

  if (state.job && state.job.stage !== "done") {
    ensurePolling();
  }
}

function breadcrumb(path) {
  return [
    path.cohort?.name,
    path.course?.name,
    path.track?.name,
    path.module?.name,
    path.chapter?.name,
  ]
    .filter(Boolean)
    .join(" / ");
}

function lessonCard(path) {
  return h(
    "div",
    { class: "lesson-card" },
    h("strong", {}, path.lesson.name),
    h("p", { class: "muted" }, breadcrumb(path)),
    h("p", { class: "muted" }, `Strapi lesson ID: ${path.lesson.id}`)
  );
}

function activitiesBlock() {
  const box = h(
    "div",
    { class: "activities" },
    h("p", {}, h("strong", {}, "Activities"))
  );

  if (state.activityError) {
    box.append(message(state.activityError, "warning"));
  }
  if (!state.activities.length) {
    box.append(
      h("p", { class: "tree-caption" }, "No activities linked to this lesson.")
    );
    return box;
  }

  const rows = state.activities.map((activity) =>
    h(
      "tr",
      {},
      h("td", {}, activity.title),
      h(
        "td",
        {},
        activity.url
          ? h(
              "a",
              {
                href: activity.url,
                target: "_blank",
                rel: "noopener noreferrer",
              },
              "Open"
            )
          : ""
      )
    )
  );
  box.append(
    h(
      "table",
      {},
      h(
        "thead",
        {},
        h("tr", {}, h("th", {}, "Activity"), h("th", {}, "Link"))
      ),
      h("tbody", {}, rows)
    )
  );
  return box;
}

function runningJob() {
  if (
    !state.job ||
    state.job.stage === "done" ||
    !state.selected ||
    state.job.lesson_id !== state.selected.lesson.id
  ) {
    return null;
  }
  return state.job;
}

function stageLabel(job) {
  if (job.stage === "loading_source") return "Loading source...";
  if (job.stage === "generating_lesson") return "Generating lesson...";
  if (job.stage === "generating_quiz") return "Generating quiz...";
  return "Generating...";
}

function optionsBlock() {
  const options = state.options;
  const running = runningJob();

  const html = h("input", {
    type: "checkbox",
    id: "generate-html",
    checked: options.html,
  });
  html.addEventListener("change", () => {
    options.html = html.checked;
  });

  const quiz = h("input", {
    type: "checkbox",
    id: "generate-quiz",
    checked: options.quiz,
  });
  quiz.addEventListener("change", () => {
    options.quiz = quiz.checked;
  });

  const questionMode = h(
    "select",
    { id: "question-mode" },
    ...[5, 8, 10].map((value) =>
      h("option", { value: String(value) }, String(value))
    ),
    h("option", { value: "Custom" }, "Custom")
  );
  questionMode.value = options.questionMode;

  const custom = h("input", {
    type: "number",
    id: "question-custom",
    min: "1",
    max: "20",
    value: String(options.custom),
  });
  const customRow = h(
    "div",
    { class: "form-row" },
    h("label", { for: "question-custom" }, "Custom number of questions"),
    custom
  );
  customRow.hidden = questionMode.value !== "Custom";
  questionMode.addEventListener("change", () => {
    options.questionMode = questionMode.value;
    customRow.hidden = questionMode.value !== "Custom";
  });
  custom.addEventListener("change", () => {
    options.custom = Number(custom.value);
  });

  const difficulty = h(
    "select",
    { id: "difficulty" },
    ...["Beginner", "Intermediate", "Advanced", "Mixed"].map((value) =>
      h("option", { value }, value)
    )
  );
  difficulty.value = options.difficulty;
  difficulty.addEventListener("change", () => {
    options.difficulty = difficulty.value;
  });

  const generate = h(
    "button",
    {
      type: "button",
      id: "generate-button",
      disabled: !state.config.configured || Boolean(running),
    },
    running ? "Generating..." : "Generate Content"
  );
  generate.addEventListener("click", startGeneration);

  if (running) {
    html.disabled = true;
    quiz.disabled = true;
    questionMode.disabled = true;
    custom.disabled = true;
    difficulty.disabled = true;
  }

  const status = running
    ? h(
        "p",
        {
          class: "generation-status",
          role: "status",
          "aria-live": "polite",
        },
        h("span", { class: "spinner", "aria-hidden": "true" }),
        stageLabel(running)
      )
    : null;

  return h(
    "div",
    {},
    h("p", {}, h("strong", {}, "What do you want to generate?")),
    h(
      "div",
      { class: "grid-2" },
      h(
        "label",
        { class: "check" },
        html,
        "HTML Lesson (Learning Material)"
      ),
      h("label", { class: "check" }, quiz, "MCQ Quiz")
    ),
    h(
      "div",
      { class: "options-row" },
      h(
        "div",
        {},
        h("label", { for: "question-mode" }, "Number of Questions"),
        questionMode
      ),
      h(
        "div",
        {},
        h("label", { for: "difficulty" }, "Difficulty Level"),
        difficulty
      ),
      h("div", {}, generate)
    ),
    customRow,
    status
  );
}

async function startGeneration() {
  const path = state.selected;
  if (!path) return;

  const options = state.options;
  if (!options.html && !options.quiz) {
    state.generationNotice = "Select HTML, quiz, or both.";
    renderGeneration();
    return;
  }

  const questionCount =
    options.questionMode === "Custom"
      ? Number(options.custom)
      : Number(options.questionMode);

  state.generationNotice = "";
  state.job = {
    id: null,
    lesson_id: path.lesson.id,
    lesson_name: path.lesson.name,
    stage: "loading_source",
    error: "",
    lesson: { requested: options.html, status: "pending" },
    quiz: { requested: options.quiz, status: "pending" },
  };
  renderGeneration();

  try {
    const started = await api.generate({
      lesson_id: path.lesson.id,
      track_name: path.track.name,
      module_name: path.module.name,
      chapter_name: path.chapter.name,
      generate_html: options.html,
      generate_quiz: options.quiz,
      question_count: questionCount,
      difficulty: options.difficulty.toLowerCase(),
    });
    state.job = { ...state.job, id: started.job_id };
    renderGeneration();
    ensurePolling();
  } catch (error) {
    state.job = null;
    state.generationNotice = error.message;
    renderGeneration();
  }
}

function ensurePolling() {
  if (pollTimer !== null) return;
  pollTimer = window.setTimeout(poll, 1000);
}

async function poll() {
  pollTimer = null;
  const active = state.job;
  if (!active?.id) return;

  try {
    const updated = await api.job(active.id);
    if (state.job?.id !== active.id) return;
    state.job = updated;
    if (state.view === "curriculum") renderGeneration();
    if (state.job.stage !== "done") ensurePolling();
  } catch (error) {
    if (state.job?.id !== active.id) return;
    const message =
      error.status === 404
        ? "The generation job was lost or the session expired. " +
          "Check Generation History or try again."
        : error.message;
    state.job.stage = "done";
    state.job.error = message;
    for (const kind of ["lesson", "quiz"]) {
      const result = state.job[kind];
      if (result?.requested && result.status !== "succeeded") {
        result.status = "failed";
        result.error = message;
      }
    }
    state.generationNotice = "";
    if (state.view === "curriculum") renderGeneration();
  }
}
