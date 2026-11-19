import { CheckCircle2, XCircle } from "lucide-react";
import { cn } from "../lib/utils";
import { Alert, AlertDescription } from "./ui/alert";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";
import { Card, CardContent } from "./ui/card";

const LETTERS = ["A", "B", "C", "D"];

const FILTERS = [
  { value: "all", label: "All" },
  { value: "accepted", label: "Accepted" },
  { value: "rejected", label: "Rejected" },
];

export function QuizReview({
  questions,
  rejected,
  onToggle,
  filter,
  onFilterChange,
  onAcceptAll,
  onRejectAll,
}) {
  const acceptedCount = questions.length - rejected.size;
  const rejectedCount = rejected.size;

  const visible = questions
    .map((question, index) => ({ question, index }))
    .filter(({ index }) => {
      if (filter === "accepted") return !rejected.has(index);
      if (filter === "rejected") return rejected.has(index);
      return true;
    });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="outline">{questions.length} questions</Badge>
          <Badge variant="success">{acceptedCount} accepted</Badge>
          <Badge variant="destructive">{rejectedCount} rejected</Badge>
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant="outline" onClick={onAcceptAll}>
            Accept all
          </Button>
          <Button size="sm" variant="outline" onClick={onRejectAll}>
            Reject all
          </Button>
        </div>
      </div>

      <div className="flex flex-wrap gap-1">
        {FILTERS.map((item) => (
          <Button
            key={item.value}
            size="sm"
            variant={filter === item.value ? "default" : "outline"}
            onClick={() => onFilterChange(item.value)}
          >
            {item.label}
          </Button>
        ))}
      </div>

      {visible.length === 0 ? (
        <Alert variant="info">
          <AlertDescription>
            No {filter} questions in this quiz.
          </AlertDescription>
        </Alert>
      ) : null}

      <div className="space-y-3">
        {visible.map(({ question, index }) => {
          const isRejected = rejected.has(index);
          return (
            <Card
              key={index}
              className={cn(
                "overflow-hidden transition-colors",
                isRejected && "border-red-200 bg-red-50/40"
              )}
            >
              <CardContent className="space-y-3 p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="outline">Q{index + 1}</Badge>
                    <Badge variant="secondary">{question.difficulty}</Badge>
                    <Badge
                      variant={isRejected ? "destructive" : "success"}
                    >
                      {isRejected ? "Rejected" : "Accepted"}
                    </Badge>
                  </div>
                  <Button
                    size="sm"
                    variant={isRejected ? "default" : "outline"}
                    onClick={() => onToggle(index)}
                  >
                    {isRejected ? (
                      <CheckCircle2 className="h-4 w-4" />
                    ) : (
                      <XCircle className="h-4 w-4" />
                    )}
                    {isRejected ? "Accept" : "Reject"}
                  </Button>
                </div>

                <p className="font-medium leading-relaxed">
                  {question.question}
                </p>

                <div className="grid gap-2 sm:grid-cols-2">
                  {question.options.map((option, optionIndex) => {
                    const isCorrect =
                      optionIndex === question.correct_index;
                    return (
                      <div
                        key={optionIndex}
                        className={cn(
                          "flex items-start gap-2 rounded-md border px-3 py-2 text-sm",
                          isCorrect
                            ? "border-green-300 bg-green-50"
                            : "border-border bg-card"
                        )}
                      >
                        <span className="font-semibold">
                          {LETTERS[optionIndex]}.
                        </span>
                        <span>{option}</span>
                        {isCorrect ? (
                          <CheckCircle2 className="ml-auto h-4 w-4 shrink-0 text-green-600" />
                        ) : null}
                      </div>
                    );
                  })}
                </div>

                <div className="space-y-1 text-sm text-muted-foreground">
                  <p>
                    <span className="font-medium text-foreground">
                      Correct answer:
                    </span>{" "}
                    {LETTERS[question.correct_index]}.{" "}
                    {question.options[question.correct_index]}
                  </p>
                  <p>
                    <span className="font-medium text-foreground">
                      If correct:
                    </span>{" "}
                    {question.correct_explanation}
                  </p>
                  {question.incorrect_explanation.trim() !==
                  question.correct_explanation.trim() ? (
                    <p>
                      <span className="font-medium text-foreground">
                        If incorrect:
                      </span>{" "}
                      {question.incorrect_explanation}
                    </p>
                  ) : null}
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
