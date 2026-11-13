import {
  NavLink,
  Navigate,
  Outlet,
  Route,
  Routes,
} from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BookOpen,
  History,
  KeyRound,
  RefreshCw,
} from "lucide-react";
import { api } from "./api";
import { cn } from "./lib/utils";
import { Button } from "./components/ui/button";
import { Alert, AlertDescription } from "./components/ui/alert";
import { Spinner } from "./components/ui/spinner";
import CurriculumPage from "./pages/CurriculumPage";
import HistoryPage from "./pages/HistoryPage";
import SettingsPage from "./pages/SettingsPage";
import { CurriculumStateProvider } from "./context/CurriculumState";

function navClass({ isActive }) {
  return cn(
    "flex items-center gap-2 rounded-md px-3 py-2 text-sm transition-colors",
    isActive
      ? "bg-slate-800 font-medium text-white"
      : "text-slate-300 hover:bg-slate-800 hover:text-white"
  );
}

function Shell() {
  const queryClient = useQueryClient();
  const catalogQuery = useQuery({
    queryKey: ["catalog"],
    queryFn: api.catalog,
  });
  const reload = useMutation({
    mutationFn: api.reload,
    onSuccess: () => queryClient.invalidateQueries(),
  });

  const catalog = catalogQuery.data;
  const counts = catalog?.counts;

  return (
    <div className="min-h-screen bg-background lg:grid lg:grid-cols-[250px_minmax(0,1fr)]">
      <aside className="flex flex-col gap-4 bg-slate-900 p-5 text-slate-100 lg:sticky lg:top-0 lg:h-screen">
        <h1 className="text-lg font-semibold">Alma Content Studio</h1>

        <nav className="flex flex-wrap gap-1 lg:flex-col">
          <NavLink to="/" end className={navClass}>
            <BookOpen className="h-4 w-4" />
            Curriculum
          </NavLink>
          <NavLink to="/history" className={navClass}>
            <History className="h-4 w-4" />
            Generation History
          </NavLink>
          <NavLink to="/settings" className={navClass}>
            <KeyRound className="h-4 w-4" />
            Settings
          </NavLink>
        </nav>

        <p className="text-xs text-slate-400">
          {catalog
            ? catalog.source === "live"
              ? "Data: LIVE Metabase"
              : "Data: SAMPLE (synthetic)"
            : "Data: loading..."}
        </p>

        <Button
          variant="secondary"
          onClick={() => reload.mutate()}
          disabled={reload.isPending}
        >
          <RefreshCw
            className={cn("h-4 w-4", reload.isPending && "animate-spin")}
          />
          Reload data
        </Button>
      </aside>

      <main className="min-w-0 p-4 lg:p-8">
        <header className="mb-5">
          <h2 className="text-2xl font-semibold tracking-tight">
            Alma Content Studio
          </h2>
          <p className="mt-1 text-muted-foreground">
            Explore the curriculum and generate HTML lesson material and MCQ
            quizzes for any lesson, on demand.
          </p>

          {catalog?.error ? (
            <Alert variant="warning" className="mt-3">
              <AlertDescription>
                Live Metabase is unavailable, so the app is showing synthetic
                sample data. {catalog.error}
              </AlertDescription>
            </Alert>
          ) : null}

          {reload.isError ? (
            <Alert variant="destructive" className="mt-3">
              <AlertDescription>{reload.error.message}</AlertDescription>
            </Alert>
          ) : null}

          {counts ? (
            <p className="mt-3 text-sm text-muted-foreground">
              Data source: {catalog.data_source_label} · {counts.cohorts}{" "}
              cohorts · {counts.courses} courses · {counts.tracks} tracks ·{" "}
              {counts.modules} modules · {counts.chapters} chapters ·{" "}
              {counts.lessons} lessons
            </p>
          ) : null}
        </header>

        {catalogQuery.isPending ? (
          <div className="flex items-center gap-2 text-muted-foreground">
            <Spinner />
            Loading curriculum...
          </div>
        ) : null}

        {catalogQuery.isError ? (
          <Alert variant="destructive">
            <AlertDescription>
              {catalogQuery.error.message}
            </AlertDescription>
          </Alert>
        ) : null}

        {catalog ? <Outlet context={{ catalog }} /> : null}
      </main>
    </div>
  );
}

export default function App() {
  return (
    <CurriculumStateProvider>
      <Routes>
        <Route element={<Shell />}>
          <Route index element={<CurriculumPage />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </CurriculumStateProvider>
  );
}

