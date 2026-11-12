export const state = {
  catalog: null,
  courseId: null,
  cohortId: null,
  finder: null,
  expanded: new Set(),
  selected: null,
  activities: [],
  activityError: "",
  job: null,
  config: { configured: false, model: "", baseUrl: "" },
  options: {
    html: true,
    quiz: true,
    questionMode: "8",
    custom: 8,
    difficulty: "Mixed",
  },
  view: "curriculum",
  generationNotice: "",
  settingsSaved: false,
  settingsError: "",
};

export function courses() {
  return state.catalog?.courses || [];
}

export function cohortsFor(courseId) {
  return (state.catalog?.cohorts || []).filter(
    (cohort) => cohort.course_id === courseId
  );
}

export function findCohort(courseId, cohortId) {
  return cohortsFor(courseId).find((cohort) => cohort.id === cohortId) || null;
}

export function resetTree() {
  state.expanded = new Set();
  state.selected = null;
  state.activities = [];
  state.activityError = "";
  state.job = null;
}

export function setCourse(courseId) {
  if (state.courseId === courseId) return;
  state.courseId = courseId;
  state.cohortId = null;
  state.finder = null;
  resetTree();
}

export function setCohort(cohortId) {
  if (state.cohortId === cohortId) return;
  state.cohortId = cohortId;
  state.finder = null;
  resetTree();
}

export function applyFinder(courseId, cohortId) {
  state.courseId = courseId;
  state.cohortId = cohortId;
  state.finder = { courseId, cohortId };
  resetTree();
}

export function toggleNode(key) {
  if (state.expanded.has(key)) state.expanded.delete(key);
  else state.expanded.add(key);
  return state.expanded.has(key);
}

export function isExpanded(key) {
  return state.expanded.has(key);
}

export function selectLesson(path) {
  state.selected = path;
  state.activities = [];
  state.activityError = "";
}
