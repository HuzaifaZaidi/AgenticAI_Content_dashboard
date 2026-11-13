import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { Alert, AlertDescription } from "./ui/alert";
import { Spinner } from "./ui/spinner";
import { TreeRow } from "./TreeRow";

export function CurriculumTree({
  course,
  cohort,
  expanded,
  toggleNode,
  selected,
  onSelect,
}) {
  if (!course) return null;

  if (course.id === 0) {
    return (
      <Alert variant="info">
        <AlertDescription>
          These cohorts have no reachable curriculum: no journey →
          course_content link leads to a course with linked tracks.
        </AlertDescription>
      </Alert>
    );
  }

  if (!cohort) {
    return (
      <Alert variant="info">
        <AlertDescription>
          Select a cohort to view its curriculum.
        </AlertDescription>
      </Alert>
    );
  }

  return (
    <div className="space-y-1">
      <p className="font-semibold">📁 {course.name}</p>
      <p className="pb-2 text-xs text-muted-foreground">
        Tracks linked to this curriculum (course_contents).
      </p>
      <Tracks
        course={course}
        cohort={cohort}
        expanded={expanded}
        toggleNode={toggleNode}
        selected={selected}
        onSelect={onSelect}
      />
    </div>
  );
}

function Tracks({ course, ...props }) {
  const tracksQuery = useQuery({
    queryKey: ["tracks", course.id],
    queryFn: () => api.tracks(course.id),
  });

  if (tracksQuery.isPending) return <Spinner />;
  if (tracksQuery.isError) {
    return (
      <Alert variant="destructive">
        <AlertDescription>{tracksQuery.error.message}</AlertDescription>
      </Alert>
    );
  }

  return tracksQuery.data.tracks.map((track) => (
    <TrackNode key={track.id} course={course} track={track} {...props} />
  ));
}

function TrackNode({ course, cohort, track, expanded, toggleNode, selected, onSelect }) {
  const key = `track:${track.id}`;
  const open = expanded.has(key);

  return (
    <>
      <TreeRow
        depth={1}
        label={track.label}
        open={open}
        onToggle={() => toggleNode(key)}
      />
      {open ? (
        <TrackChildren
          course={course}
          cohort={cohort}
          track={track}
          expanded={expanded}
          toggleNode={toggleNode}
          selected={selected}
          onSelect={onSelect}
        />
      ) : null}
    </>
  );
}

function TrackChildren({
  course,
  cohort,
  track,
  expanded,
  toggleNode,
  selected,
  onSelect,
}) {
  const modulesQuery = useQuery({
    queryKey: ["modules", track.id],
    queryFn: () => api.modules(track.id),
  });
  const journeysQuery = useQuery({
    queryKey: ["journeys", track.id],
    queryFn: () => api.journeys(track.id),
  });

  return (
    <>
      {modulesQuery.isPending ? (
        <div className="pl-6 py-1">
          <Spinner />
        </div>
      ) : null}

      {modulesQuery.isError ? (
        <Alert variant="destructive" className="my-1">
          <AlertDescription>{modulesQuery.error.message}</AlertDescription>
        </Alert>
      ) : null}

      {modulesQuery.data?.modules.length === 0 ? (
        <p className="pl-6 py-1 text-xs text-muted-foreground">
          No authored lessons yet.
        </p>
      ) : null}

      {modulesQuery.data?.modules.map((module) => (
        <ModuleNode
          key={module.id}
          course={course}
          cohort={cohort}
          track={track}
          module={module}
          expanded={expanded}
          toggleNode={toggleNode}
          selected={selected}
          onSelect={onSelect}
        />
      ))}

      {journeysQuery.data?.journeys.length ? (
        <p className="pl-6 py-1 text-xs text-muted-foreground">
          Journeys (derived from lesson links):{" "}
          {journeysQuery.data.journeys.map((journey) => journey.name).join(" · ")}
        </p>
      ) : null}
    </>
  );
}

function ModuleNode({
  course,
  cohort,
  track,
  module,
  expanded,
  toggleNode,
  selected,
  onSelect,
}) {
  const key = `module:${module.id}`;
  const open = expanded.has(key);

  return (
    <>
      <TreeRow
        depth={2}
        label={module.name}
        open={open}
        onToggle={() => toggleNode(key)}
      />
      {open ? (
        <ModuleChildren
          course={course}
          cohort={cohort}
          track={track}
          module={module}
          expanded={expanded}
          toggleNode={toggleNode}
          selected={selected}
          onSelect={onSelect}
        />
      ) : null}
    </>
  );
}

function ModuleChildren({
  course,
  cohort,
  track,
  module,
  expanded,
  toggleNode,
  selected,
  onSelect,
}) {
  const chaptersQuery = useQuery({
    queryKey: ["chapters", module.id],
    queryFn: () => api.chapters(module.id),
  });

  if (chaptersQuery.isPending) {
    return (
      <div className="pl-12 py-1">
        <Spinner />
      </div>
    );
  }
  if (chaptersQuery.isError) {
    return (
      <Alert variant="destructive" className="my-1">
        <AlertDescription>{chaptersQuery.error.message}</AlertDescription>
      </Alert>
    );
  }

  return chaptersQuery.data.chapters.map((chapter) => (
    <ChapterNode
      key={chapter.id}
      course={course}
      cohort={cohort}
      track={track}
      module={module}
      chapter={chapter}
      expanded={expanded}
      toggleNode={toggleNode}
      selected={selected}
      onSelect={onSelect}
    />
  ));
}

function ChapterNode({
  course,
  cohort,
  track,
  module,
  chapter,
  expanded,
  toggleNode,
  selected,
  onSelect,
}) {
  const key = `chapter:${chapter.id}`;
  const open = expanded.has(key);

  return (
    <>
      <TreeRow
        depth={3}
        label={chapter.name}
        open={open}
        onToggle={() => toggleNode(key)}
      />
      {open ? (
        <ChapterChildren
          course={course}
          cohort={cohort}
          track={track}
          module={module}
          chapter={chapter}
          selected={selected}
          onSelect={onSelect}
        />
      ) : null}
    </>
  );
}

function ChapterChildren({
  course,
  cohort,
  track,
  module,
  chapter,
  selected,
  onSelect,
}) {
  const lessonsQuery = useQuery({
    queryKey: ["lessons", chapter.id],
    queryFn: () => api.lessons(chapter.id),
  });

  if (lessonsQuery.isPending) {
    return (
      <div className="pl-24 py-1">
        <Spinner />
      </div>
    );
  }
  if (lessonsQuery.isError) {
    return (
      <Alert variant="destructive" className="my-1">
        <AlertDescription>{lessonsQuery.error.message}</AlertDescription>
      </Alert>
    );
  }

  return lessonsQuery.data.lessons.map((lesson) => (
    <TreeRow
      key={lesson.id}
      depth={4}
      label={lesson.label}
      selected={selected?.lesson.id === lesson.id}
      onClick={() =>
        onSelect({ cohort, course, track, module, chapter, lesson })
      }
    />
  ));
}
