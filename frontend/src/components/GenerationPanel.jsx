import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { Alert, AlertDescription } from "./ui/alert";
import { Button } from "./ui/button";
import { Checkbox } from "./ui/checkbox";
import { Input } from "./ui/input";
import { Label } from "./ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "./ui/select";
import { Spinner } from "./ui/spinner";
import { OutputTabs } from "./OutputTabs";

function stageLabel(job) {
  if (!job) return "Starting generation...";
  if (job.stage === "loading_source") return "Loading source...";
  if (job.stage === "generating_lesson") return "Generating lesson...";
  if (job.stage === "generating_quiz") return "Generating quiz...";
  return "Generating...";
}

export function GenerationPanel({
  selected,
  options,
  setOptions,
  jobId,
  setJobId,
  configured,
}) {
  const [notice, setNotice] = useState("");

  const start = useMutation({
    mutationFn: (payload) => api.generate(payload),
    onSuccess: ({ job_id }) => setJobId(job_id),
  });

  const jobQuery = useQuery({
    queryKey: ["job", jobId],
    queryFn: () => api.job(jobId),
    enabled: Boolean(jobId),
    retry: false,
    refetchInterval: (query) => {
      if (query.state.status === "error") return false;
      const data = query.state.data;
      if (!data) return 1000;
      return data.stage === "done" ? false : 1000;
    },
  });

  const job = jobQuery.data;
  const jobActive =
    Boolean(jobId) &&
    jobQuery.status !== "error" &&
    (!job || job.stage !== "done");
  const running = start.isPending || jobActive;
  const statusForSelected =
    running && (!job || job.lesson_id === selected.lesson.id);
  const otherActive =
    jobActive && job && job.lesson_id !== selected.lesson.id;

  const jobError = jobQuery.error
    ? jobQuery.error.status === 404
      ? "The generation job was lost or the session expired. Check Generation History or try again."
      : jobQuery.error.message
    : "";

  const jobForSelected =
    job && job.lesson_id === selected.lesson.id ? job : null;

  function update(partial) {
    setOptions({ ...options, ...partial });
  }

  function handleGenerate() {
    if (!options.html && !options.quiz) {
      setNotice("Select HTML, quiz, or both.");
      return;
    }
    setNotice("");
    setJobId(null);

    const questionCount =
      options.questionMode === "Custom"
        ? Number(options.custom)
        : Number(options.questionMode);

    start.mutate({
      lesson_id: selected.lesson.id,
      track_name: selected.track.name,
      module_name: selected.module.name,
      chapter_name: selected.chapter.name,
      generate_html: options.html,
      generate_quiz: options.quiz,
      question_count: questionCount,
      difficulty: options.difficulty.toLowerCase(),
    });
  }

  return (
    <div className="space-y-4">
      <div>
        <p className="mb-2 font-semibold">What do you want to generate?</p>
        <div className="grid gap-3 sm:grid-cols-2">
          <label
            htmlFor="generate-html"
            className="flex items-center gap-2 text-sm"
          >
            <Checkbox
              id="generate-html"
              checked={options.html}
              disabled={running}
              onCheckedChange={(value) => update({ html: value === true })}
            />
            HTML Lesson (Learning Material)
          </label>
          <label
            htmlFor="generate-quiz"
            className="flex items-center gap-2 text-sm"
          >
            <Checkbox
              id="generate-quiz"
              checked={options.quiz}
              disabled={running}
              onCheckedChange={(value) => update({ quiz: value === true })}
            />
            MCQ Quiz
          </label>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-3 sm:items-end">
        <div className="space-y-1.5">
          <Label htmlFor="question-mode">Number of Questions</Label>
          <Select
            value={options.questionMode}
            onValueChange={(value) => update({ questionMode: value })}
            disabled={running}
          >
            <SelectTrigger id="question-mode">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="5">5</SelectItem>
              <SelectItem value="8">8</SelectItem>
              <SelectItem value="10">10</SelectItem>
              <SelectItem value="Custom">Custom</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="difficulty">Difficulty Level</Label>
          <Select
            value={options.difficulty}
            onValueChange={(value) => update({ difficulty: value })}
            disabled={running}
          >
            <SelectTrigger id="difficulty">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="Beginner">Beginner</SelectItem>
              <SelectItem value="Intermediate">Intermediate</SelectItem>
              <SelectItem value="Advanced">Advanced</SelectItem>
              <SelectItem value="Mixed">Mixed</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <Button
          type="button"
          id="generate-button"
          onClick={handleGenerate}
          disabled={!configured || running}
        >
          {running ? "Generating..." : "Generate Content"}
        </Button>
      </div>

      {options.questionMode === "Custom" ? (
        <div className="max-w-xs space-y-1.5">
          <Label htmlFor="question-custom">Custom number of questions</Label>
          <Input
            id="question-custom"
            type="number"
            min={1}
            max={20}
            value={options.custom}
            disabled={running}
            onChange={(event) =>
              update({ custom: Number(event.target.value) })
            }
          />
        </div>
      ) : null}

      {notice ? (
        <Alert variant="info">
          <AlertDescription>{notice}</AlertDescription>
        </Alert>
      ) : null}

      {start.isError ? (
        <Alert variant="destructive">
          <AlertDescription>{start.error.message}</AlertDescription>
        </Alert>
      ) : null}

      {statusForSelected ? (
        <div
          className="flex items-center gap-2 font-medium text-primary"
          role="status"
          aria-live="polite"
        >
          <Spinner />
          {stageLabel(job)}
        </div>
      ) : null}

      {otherActive ? (
        <Alert variant="info">
          <AlertDescription>
            A generation is already running for this session.
          </AlertDescription>
        </Alert>
      ) : null}

      <OutputTabs
        key={`${selected.lesson.id}:${jobForSelected?.id || "none"}`}
        selected={selected}
        job={jobForSelected}
        jobError={jobError}
      />
    </div>
  );
}
