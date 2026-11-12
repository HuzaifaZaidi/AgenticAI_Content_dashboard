import { api } from "../api.js";
import {
  state,
  courses,
  cohortsFor,
  findCohort,
  setCourse,
  setCohort,
  applyFinder,
  toggleNode,
  isExpanded,
  selectLesson,
} from "../state.js";
import { byId, clear, h, message } from "../dom.js";
import { renderGeneration } from "./generation.js";

let renderVersion = 0;

export function renderCurriculum() {
  const version = ++renderVersion;
  const catalog = state.catalog;

  if (!catalog) {
    return;
  }

  const courseList = courses();
  if (!courseList.length) {
    clear(byId("tree"));
    byId("tree").append(message("No courses or cohorts available.", "info"));
    renderFilters();
    renderGeneration();
    return;
  }

  if (!courseList.some((course) => course.id === state.courseId)) {
    state.courseId = courseList[0].id;
    state.cohortId = null;
    state.finder = null;
  }

  renderFilters();
  renderGeneration();
  renderTree(version);
}

function renderFilters() {
  const catalog = state.catalog;

  const finder = byId("find-cohort");
  clear(finder);
  finder.append(h("option", { value: "" }, "— choose a cohort —"));
  for (const pair of catalog.cohorts) {
    finder.append(
      h(
        "option",
        { value: `${pair.course_id}:${pair.id}` },
        pair.label
      )
    );
  }
  finder.value = state.finder
    ? `${state.finder.courseId}:${state.finder.cohortId}`
    : "";
  finder.onchange = () => {
    if (!finder.value) {
      state.finder = null;
      renderCurriculum();
      return;
    }
    const separator = finder.value.indexOf(":");
    applyFinder(
      Number(finder.value.slice(0, separator)),
      finder.value.slice(separator + 1)
    );
    renderCurriculum();
  };

  const courseSelect = byId("course-select");
  clear(courseSelect);
  for (const course of catalog.courses) {
    courseSelect.append(
      h("option", { value: String(course.id) }, course.label)
    );
  }
  courseSelect.value =
    state.courseId === null ? "" : String(state.courseId);
  courseSelect.onchange = () => {
    setCourse(Number(courseSelect.value));
    renderCurriculum();
  };

  const cohortSelect = byId("cohort-select");
  clear(cohortSelect);
  cohortSelect.append(h("option", { value: "" }, "— choose a cohort —"));
  for (const cohort of cohortsFor(state.courseId)) {
    cohortSelect.append(h("option", { value: cohort.id }, cohort.name));
  }
  cohortSelect.value = state.cohortId ?? "";
  cohortSelect.onchange = () => {
    setCohort(cohortSelect.value || null);
    renderCurriculum();
  };
}

function treeRow(depth, label, onclick, { selected = false, expanded = null } = {}) {
  const props = {
    type: "button",
    class: `tree-row${selected ? " selected" : ""}`,
    dataset: { depth: String(depth) },
    onclick,
  };
  if (expanded !== null) props["aria-expanded"] = expanded ? "true" : "false";
  return h("button", props, label);
}

async function renderTree(version) {
  const tree = byId("tree");
  clear(tree);

  const course = courses().find((item) => item.id === state.courseId);
  if (!course) return;

  if (course.id === 0) {
    tree.append(
      message(
        "These cohorts have no reachable curriculum: no journey → " +
          "course_content link leads to a course with linked tracks.",
        "info"
      )
    );
    return;
  }

  if (state.cohortId === null) {
    tree.append(message("Select a cohort to view its curriculum.", "info"));
    return;
  }

  const cohort = findCohort(state.courseId, state.cohortId);
  if (!cohort) return;

  const details = [cohort.course_type, cohort.start_date]
    .filter(Boolean)
    .join(" · ");
  if (details) tree.append(h("p", { class: "tree-caption" }, details));

  tree.append(h("p", {}, h("strong", {}, `📁 ${course.name}`)));
  tree.append(
    h(
      "p",
      { class: "tree-caption" },
      "Tracks linked to this curriculum (course_contents)."
    )
  );

  try {
    const tracks = (await api.tracks(course.id)).tracks;
    if (version !== renderVersion) return;

    for (const track of tracks) {
      const trackKey = `track:${track.id}`;
      const trackOpen = isExpanded(trackKey);
      tree.append(
        treeRow(
          1,
          `${trackOpen ? "▾" : "▸"} ${track.label}`,
          () => {
            toggleNode(trackKey);
            renderCurriculum();
          },
          { expanded: trackOpen }
        )
      );
      if (!trackOpen) continue;

      const modules = (await api.modules(track.id)).modules;
      if (version !== renderVersion) return;

      if (!modules.length) {
        tree.append(
          h("p", { class: "tree-caption" }, "No authored lessons yet.")
        );
      }

      for (const module of modules) {
        const moduleKey = `module:${module.id}`;
        const moduleOpen = isExpanded(moduleKey);
        tree.append(
          treeRow(
            2,
            `${moduleOpen ? "▾" : "▸"} ${module.name}`,
            () => {
              toggleNode(moduleKey);
              renderCurriculum();
            },
            { expanded: moduleOpen }
          )
        );
        if (!moduleOpen) continue;

        const chapters = (await api.chapters(module.id)).chapters;
        if (version !== renderVersion) return;

        for (const chapter of chapters) {
          const chapterKey = `chapter:${chapter.id}`;
          const chapterOpen = isExpanded(chapterKey);
          tree.append(
            treeRow(
              3,
              `${chapterOpen ? "▾" : "▸"} ${chapter.name}`,
              () => {
                toggleNode(chapterKey);
                renderCurriculum();
              },
              { expanded: chapterOpen }
            )
          );
          if (!chapterOpen) continue;

          const lessons = (await api.lessons(chapter.id)).lessons;
          if (version !== renderVersion) return;

          for (const lesson of lessons) {
            const chosen =
              state.selected !== null &&
              state.selected.lesson.id === lesson.id;
            tree.append(
              treeRow(
                4,
                lesson.label,
                () =>
                  chooseLesson({
                    cohort,
                    course,
                    track,
                    module,
                    chapter,
                    lesson,
                  }),
                { selected: chosen }
              )
            );
          }
        }
      }

      const journeys = (await api.journeys(track.id)).journeys;
      if (version !== renderVersion) return;
      if (journeys.length) {
        tree.append(
          h(
            "p",
            { class: "tree-caption" },
            "Journeys (derived from lesson links): " +
              journeys.map((journey) => journey.name).join(" · ")
          )
        );
      }
    }
  } catch (error) {
    if (version !== renderVersion) return;
    tree.append(message(error.message, "error"));
  }
}

async function chooseLesson(path) {
  selectLesson(path);
  renderCurriculum();

  try {
    const detail = await api.lesson(path.lesson.id);
    if (state.selected?.lesson.id !== path.lesson.id) return;
    state.activities = detail.activities;
    state.activityError = detail.activity_error;
  } catch (error) {
    if (state.selected?.lesson.id !== path.lesson.id) return;
    state.activities = [];
    state.activityError = error.message;
  }
  renderCurriculum();
}
