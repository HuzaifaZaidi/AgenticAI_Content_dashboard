import { useEffect } from "react";
import { useOutletContext } from "react-router-dom";
import { useCurriculumState } from "../context/CurriculumState";
import { CurriculumTree } from "../components/CurriculumTree";
import { LessonPanel } from "../components/LessonPanel";
import { SearchCombobox } from "../components/SearchCombobox";
import { Label } from "../components/ui/label";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "../components/ui/card";

export default function CurriculumPage() {
  const { catalog } = useOutletContext();

  const {
    courseId,
    setCourseId,
    cohortId,
    setCohortId,
    finder,
    setFinder,
    expanded,
    setExpanded,
    selected,
    setSelected,
    jobId,
    setJobId,
    options,
    setOptions,
  } = useCurriculumState();

  useEffect(() => {
    if (!catalog.courses.length) return;
    if (!catalog.courses.some((course) => course.id === courseId)) {
      setCourseId(catalog.courses[0].id);
      setCohortId(null);
      setFinder(null);
      setExpanded(new Set());
      setSelected(null);
    }
  }, [catalog, courseId]);

  const activeCourse =
    catalog.courses.find((course) => course.id === courseId) ||
    catalog.courses[0];

  const courseCohorts = catalog.cohorts.filter(
    (cohort) => cohort.course_id === activeCourse?.id
  );
  const activeCohort =
    courseCohorts.find((cohort) => cohort.id === cohortId) || null;

  function resetTree() {
    setExpanded(new Set());
    setSelected(null);
  }

  function chooseCourse(value) {
    if (!value) return;
    setCourseId(Number(value));
    setCohortId(null);
    setFinder(null);
    resetTree();
  }

  function chooseCohort(value) {
    setCohortId(value || null);
    setFinder(null);
    resetTree();
  }

  function chooseFinder(value) {
    if (!value) {
      setFinder(null);
      return;
    }
    const separator = value.indexOf(":");
    const nextCourse = Number(value.slice(0, separator));
    const nextCohort = value.slice(separator + 1);
    setCourseId(nextCourse);
    setCohortId(nextCohort);
    setFinder({ courseId: nextCourse, cohortId: nextCohort });
    resetTree();
  }

  function toggleNode(key) {
    setExpanded((previous) => {
      const next = new Set(previous);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  const details = activeCohort
    ? [activeCohort.course_type, activeCohort.start_date]
        .filter(Boolean)
        .join(" · ")
    : "";

  return (
    <div className="space-y-5">
      <div className="grid gap-4 md:grid-cols-3">
        <div className="space-y-1.5">
          <Label htmlFor="find-cohort-input">
            Find a cohort (any course)
          </Label>
          <SearchCombobox
            id="find-cohort-input"
            options={[
              { value: "", label: "— choose a cohort —" },
              ...catalog.cohorts.map((pair) => ({
                value: `${pair.course_id}:${pair.id}`,
                label: pair.label,
              })),
            ]}
            value={
              finder ? `${finder.courseId}:${finder.cohortId}` : ""
            }
            placeholder="— choose a cohort —"
            onChange={chooseFinder}
          />
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="course-select-input">Course / Curriculum</Label>
          <SearchCombobox
            id="course-select-input"
            options={catalog.courses.map((course) => ({
              value: String(course.id),
              label: course.label,
            }))}
            value={activeCourse ? String(activeCourse.id) : ""}
            onChange={chooseCourse}
          />
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="cohort-select-input">Cohort</Label>
          <SearchCombobox
            id="cohort-select-input"
            options={[
              { value: "", label: "— choose a cohort —" },
              ...courseCohorts.map((cohort) => ({
                value: cohort.id,
                label: cohort.name,
              })),
            ]}
            value={cohortId || ""}
            placeholder="— choose a cohort —"
            onChange={chooseCohort}
          />
        </div>
      </div>

      {details ? (
        <p className="text-sm text-muted-foreground">{details}</p>
      ) : null}

      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <Card>
          <CardHeader>
            <CardTitle>Curriculum Explorer</CardTitle>
          </CardHeader>
          <CardContent>
            <CurriculumTree
              course={activeCourse}
              cohort={activeCohort}
              expanded={expanded}
              toggleNode={toggleNode}
              selected={selected}
              onSelect={setSelected}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Generate Content for Lesson</CardTitle>
          </CardHeader>
          <CardContent>
            <LessonPanel
              selected={selected}
              options={options}
              setOptions={setOptions}
              jobId={jobId}
              setJobId={setJobId}
            />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
