export function QuizView({ doc }) {
  return (
    <div className="space-y-2">
      {doc.questions.map((question, index) => (
        <details
          key={`${index}-${question.question}`}
          open={index === 0}
          className="rounded-md border bg-card p-3"
        >
          <summary className="cursor-pointer font-semibold">
            Q{index + 1}. {question.question}
          </summary>

          <div className="mt-2 space-y-1">
            {question.options.map((option, optionIndex) => (
              <p key={optionIndex}>
                {String.fromCharCode(65 + optionIndex)}. {option}
              </p>
            ))}
          </div>

          <p className="mt-2 font-semibold text-green-700">
            Correct: {String.fromCharCode(65 + question.correct_index)}.{" "}
            {question.options[question.correct_index]}
          </p>

          <p className="text-sm text-muted-foreground">
            If correct: {question.correct_explanation}
          </p>

          {question.incorrect_explanation.trim() !==
          question.correct_explanation.trim() ? (
            <p className="text-sm text-muted-foreground">
              If incorrect: {question.incorrect_explanation}
            </p>
          ) : null}

          <p className="text-sm text-muted-foreground">
            Difficulty: {question.difficulty}
          </p>
        </details>
      ))}
    </div>
  );
}
