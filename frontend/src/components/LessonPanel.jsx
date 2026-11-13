import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { Alert, AlertDescription } from "./ui/alert";
import { Spinner } from "./ui/spinner";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "./ui/table";
import { GenerationPanel } from "./GenerationPanel";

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

export function LessonPanel({
  selected,
  options,
  setOptions,
  jobId,
  setJobId,
}) {
  const configQuery = useQuery({
    queryKey: ["config"],
    queryFn: api.getConfig,
  });
  const configured = configQuery.data?.configured === true;

  const missingKeyWarning =
    !configQuery.isPending && !configured ? (
      <Alert variant="warning">
        <AlertDescription>
          Set your DeepSeek API key in Settings before generating. Your key is
          used only for your session.
        </AlertDescription>
      </Alert>
    ) : null;

  if (!selected) {
    return (
      <div className="space-y-4">
        {missingKeyWarning}
        <Alert variant="info">
          <AlertDescription>Select a lesson from the tree.</AlertDescription>
        </Alert>
      </div>
    );
  }

  return <SelectedLesson
    selected={selected}
    options={options}
    setOptions={setOptions}
    jobId={jobId}
    setJobId={setJobId}
    configured={configured}
    warning={missingKeyWarning}
  />;
}

function SelectedLesson({
  selected,
  options,
  setOptions,
  jobId,
  setJobId,
  configured,
  warning,
}) {
  const lessonQuery = useQuery({
    queryKey: ["lesson", selected.lesson.id],
    queryFn: () => api.lesson(selected.lesson.id),
  });

  const activities = lessonQuery.data?.activities || [];

  return (
    <div className="space-y-4">
      {warning}

      <div className="rounded-lg border bg-card p-4">
        <p className="font-semibold">{selected.lesson.name}</p>
        <p className="text-sm text-muted-foreground">{breadcrumb(selected)}</p>
        <p className="text-sm text-muted-foreground">
          Strapi lesson ID: {selected.lesson.id}
        </p>
      </div>

      <div>
        <p className="mb-2 font-semibold">Activities</p>

        {lessonQuery.isPending ? (
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Spinner />
            Loading activities...
          </div>
        ) : null}

        {lessonQuery.isError ? (
          <Alert variant="warning">
            <AlertDescription>{lessonQuery.error.message}</AlertDescription>
          </Alert>
        ) : null}

        {lessonQuery.data?.activity_error ? (
          <Alert variant="warning">
            <AlertDescription>
              {lessonQuery.data.activity_error}
            </AlertDescription>
          </Alert>
        ) : null}

        {lessonQuery.data && activities.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            No activities linked to this lesson.
          </p>
        ) : null}

        {activities.length > 0 ? (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Activity</TableHead>
                <TableHead>Link</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {activities.map((activity, index) => (
                <TableRow key={`${activity.title}-${index}`}>
                  <TableCell>{activity.title}</TableCell>
                  <TableCell>
                    {activity.url ? (
                      <a
                        href={activity.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="font-medium text-primary underline"
                      >
                        Open
                      </a>
                    ) : null}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        ) : null}
      </div>

      <GenerationPanel
        selected={selected}
        options={options}
        setOptions={setOptions}
        jobId={jobId}
        setJobId={setJobId}
        configured={configured}
      />
    </div>
  );
}
