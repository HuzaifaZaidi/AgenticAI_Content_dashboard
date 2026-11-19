import { useState } from "react";
import { api } from "../api";
import { useCurriculumState } from "../context/CurriculumState";
import { Alert, AlertDescription } from "./ui/alert";
import { Button } from "./ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./ui/tabs";
import { QuizReview } from "./QuizReview";

function metadata(result) {
  return (
    `${result.model} · ${result.prompt_version} · ` +
    `${result.tokens_in || 0} in / ${result.tokens_out || 0} out tokens`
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

async function saveResponse(response, fallbackName) {
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  const disposition = response.headers.get("content-disposition") || "";
  const match = disposition.match(/filename="([^"]+)"/);
  anchor.href = url;
  anchor.download = match?.[1] || fallbackName;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export function OutputTabs({ selected, job, jobError }) {
  const [downloadError, setDownloadError] = useState("");
  const { reviews, setReviews } = useCurriculumState();

  const reviewKey = job?.id || `lesson:${selected.lesson.id}`;
  const review = reviews[reviewKey] || { rejected: [], filter: "all" };
  const rejected = new Set(review.rejected);
  const filter = review.filter;

  const lesson = job?.lesson;
  const quiz = job?.quiz;
  const questions = quiz?.quiz_doc?.questions || [];
  const acceptedIndices = questions
    .map((_question, index) => index)
    .filter((index) => !rejected.has(index));

  function updateReview(updater) {
    setReviews((previous) => ({
      ...previous,
      [reviewKey]: updater(
        previous[reviewKey] || { rejected: [], filter: "all" }
      ),
    }));
  }

  function toggleQuestion(index) {
    updateReview((current) => {
      const has = current.rejected.includes(index);
      return {
        ...current,
        rejected: has
          ? current.rejected.filter((item) => item !== index)
          : [...current.rejected, index],
      };
    });
  }

  function acceptAll() {
    updateReview((current) => ({ ...current, rejected: [] }));
  }

  function rejectAll() {
    updateReview((current) => ({
      ...current,
      rejected: questions.map((_question, index) => index),
    }));
  }

  function changeFilter(value) {
    updateReview((current) => ({ ...current, filter: value }));
  }

  async function downloadHtml() {
    if (!job?.id) return;
    setDownloadError("");
    try {
      const response = await api.download(
        `/api/jobs/${job.id}/download/html`
      );
      await saveResponse(response, `${selected.lesson.name}.html`);
    } catch (error) {
      setDownloadError(error.message);
    }
  }

  async function downloadCurated(format) {
    if (!job?.id || acceptedIndices.length === 0) return;
    setDownloadError("");
    try {
      const response = await api.exportQuiz(
        job.id,
        acceptedIndices,
        format
      );
      await saveResponse(
        response,
        `${selected.lesson.name}.${format === "json" ? "json" : "xlsx"}`
      );
    } catch (error) {
      setDownloadError(error.message);
    }
  }

  return (
    <div className="space-y-3">
      {jobError ? (
        <Alert variant="destructive">
          <AlertDescription>{jobError}</AlertDescription>
        </Alert>
      ) : null}

      {job?.error ? (
        <Alert variant="destructive">
          <AlertDescription>{job.error}</AlertDescription>
        </Alert>
      ) : null}

      <Tabs key={selected.lesson.id} defaultValue="html">
        <TabsList>
          <TabsTrigger value="html">Generated HTML</TabsTrigger>
          <TabsTrigger value="quiz">Generated Quiz</TabsTrigger>
        </TabsList>

        <TabsContent value="html">
          {lesson?.status === "failed" ? (
            <Alert variant="destructive">
              <AlertDescription>
                {lesson.error || "Lesson generation failed."}
              </AlertDescription>
            </Alert>
          ) : lesson?.status === "succeeded" ? (
            <div className="space-y-3">
              <p className="text-xs text-muted-foreground">
                {metadata(lesson)}
              </p>
              <iframe
                title="Generated lesson preview"
                sandbox=""
                srcDoc={lesson.full_html}
                className="h-[600px] w-full rounded-md border bg-white"
              />
              {lesson.history_warning ? (
                <Alert variant="warning">
                  <AlertDescription>
                    {lesson.history_warning}
                  </AlertDescription>
                </Alert>
              ) : null}
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" disabled>
                  Edit
                </Button>
                <Button onClick={downloadHtml}>Download HTML</Button>
              </div>
            </div>
          ) : (
            <Alert variant="info">
              <AlertDescription>{pendingText(job, "html")}</AlertDescription>
            </Alert>
          )}
        </TabsContent>

        <TabsContent value="quiz">
          {quiz?.status === "failed" ? (
            <Alert variant="destructive">
              <AlertDescription>
                {quiz.error || "Quiz generation failed."}
              </AlertDescription>
            </Alert>
          ) : quiz?.status === "succeeded" && quiz.quiz_doc ? (
            <div className="space-y-3">
              <p className="text-xs text-muted-foreground">
                {metadata(quiz)}
              </p>

              <QuizReview
                questions={questions}
                rejected={rejected}
                onToggle={toggleQuestion}
                filter={filter}
                onFilterChange={changeFilter}
                onAcceptAll={acceptAll}
                onRejectAll={rejectAll}
              />

              {quiz.history_warning ? (
                <Alert variant="warning">
                  <AlertDescription>{quiz.history_warning}</AlertDescription>
                </Alert>
              ) : null}

              <Alert variant="info">
                <AlertDescription>
                  Only accepted questions are included in the downloads. The
                  reviewed JSON is the handoff for the future quiz service.
                </AlertDescription>
              </Alert>

              {acceptedIndices.length === 0 ? (
                <Alert variant="warning">
                  <AlertDescription>
                    Accept at least one question to enable the downloads.
                  </AlertDescription>
                </Alert>
              ) : null}

              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" disabled>
                  Edit
                </Button>
                <Button
                  onClick={() => downloadCurated("xlsx")}
                  disabled={acceptedIndices.length === 0}
                >
                  Download Excel ({acceptedIndices.length})
                </Button>
                <Button
                  variant="outline"
                  onClick={() => downloadCurated("json")}
                  disabled={acceptedIndices.length === 0}
                >
                  Download reviewed JSON
                </Button>
              </div>
            </div>
          ) : (
            <Alert variant="info">
              <AlertDescription>{pendingText(job, "quiz")}</AlertDescription>
            </Alert>
          )}
        </TabsContent>
      </Tabs>

      {downloadError ? (
        <Alert variant="destructive">
          <AlertDescription>{downloadError}</AlertDescription>
        </Alert>
      ) : null}
    </div>
  );
}
