import { createContext, useContext, useState } from "react";

const CurriculumStateContext = createContext(null);

export function CurriculumStateProvider({ children }) {
  const [courseId, setCourseId] = useState(null);
  const [cohortId, setCohortId] = useState(null);
  const [finder, setFinder] = useState(null);
  const [expanded, setExpanded] = useState(() => new Set());
  const [selected, setSelected] = useState(null);
  const [jobId, setJobId] = useState(null);
  const [reviews, setReviews] = useState({});
  const [options, setOptions] = useState({
    html: true,
    quiz: true,
    questionMode: "8",
    custom: 8,
    difficulty: "Mixed",
  });

  return (
    <CurriculumStateContext.Provider
      value={{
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
        reviews,
        setReviews,
        options,
        setOptions,
      }}
    >
      {children}
    </CurriculumStateContext.Provider>
  );
}

export function useCurriculumState() {
  const context = useContext(CurriculumStateContext);
  if (!context) {
    throw new Error("useCurriculumState must be used inside its provider");
  }
  return context;
}
