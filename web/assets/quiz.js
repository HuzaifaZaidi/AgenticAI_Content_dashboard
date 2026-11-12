import { h } from "./dom.js";

const LETTERS = ["A", "B", "C", "D"];

export function renderQuiz(container, doc) {
  for (const [index, question] of doc.questions.entries()) {
    container.append(
      h(
        "details",
        { class: "quiz-question", open: index === 0 },
        h("summary", {}, `Q${index + 1}. ${question.question}`),
        ...question.options.map((option, optionIndex) =>
          h(
            "p",
            { class: "quiz-option" },
            `${LETTERS[optionIndex]}. ${option}`
          )
        ),
        h(
          "p",
          { class: "quiz-correct" },
          `Correct: ${LETTERS[question.correct_index]}. ` +
            `${question.options[question.correct_index]}`
        ),
        h(
          "p",
          { class: "muted" },
          `If correct: ${question.correct_explanation}`
        ),
        question.incorrect_explanation.trim() !==
        question.correct_explanation.trim()
          ? h(
              "p",
              { class: "muted" },
              `If incorrect: ${question.incorrect_explanation}`
            )
          : null,
        h("p", { class: "muted" }, `Difficulty: ${question.difficulty}`)
      )
    );
  }
}
