import { useState } from "react";
import { api } from "../api";
import { Alert, AlertDescription } from "./ui/alert";
import { Button } from "./ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./ui/tabs";
import { QuizView } from "./QuizView";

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

export function OutputTabs({ selected, job, jobError }) {
  const [downloadError, setDownloadError] = useState("");

  async function download(kind) {
    if (!job?.id) return;
    setDownloadError("");
    try {
      const response = await api.download(
        `/api/jobs/${job.id}/download/${kind}`
      );
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      const disposition =
        response.headers.get("content-disposition") || "";
      const match = disposition.match(/filename="([^"]+)"/);
      anchor.href = url;
      anchor.download =
        match?.[1] ||
        `${selected.lesson.name}.${kind === "html" ? "html" : "xlsx"}`;
      document.body.append(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (error) {
      setDownloadError(error.message);
    }
  }

  const lesson = job?.lesson;
  const quiz = job?.quiz;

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
                <Button onClick={() => download("html")}>Download HTML</Button>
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
              <QuizView doc={quiz.quiz_doc} />
              {quiz.history_warning ? (
                <Alert variant="warning">
                  <AlertDescription>{quiz.history_warning}</AlertDescription>
                </Alert>
              ) : null}
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" disabled>
                  Edit
                </Button>
                <Button onClick={() => download("quiz")}>Download Excel</Button>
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
