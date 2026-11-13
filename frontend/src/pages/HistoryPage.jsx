import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { Alert, AlertDescription } from "../components/ui/alert";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "../components/ui/card";
import { Spinner } from "../components/ui/spinner";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "../components/ui/table";

export default function HistoryPage() {
  const historyQuery = useQuery({
    queryKey: ["history"],
    queryFn: api.history,
    staleTime: 0,
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Generation History</CardTitle>
      </CardHeader>
      <CardContent>
        {historyQuery.isPending ? (
          <div className="flex items-center gap-2 text-muted-foreground">
            <Spinner />
            Loading history...
          </div>
        ) : null}

        {historyQuery.isError ? (
          <Alert variant="destructive">
            <AlertDescription>
              {historyQuery.error.message}
            </AlertDescription>
          </Alert>
        ) : null}

        {historyQuery.data?.rows.length === 0 ? (
          <Alert variant="info">
            <AlertDescription>
              No generations yet. Generate a lesson or quiz to start the
              history.
            </AlertDescription>
          </Alert>
        ) : null}

        {historyQuery.data?.rows.length ? (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Lesson</TableHead>
                <TableHead>Kind</TableHead>
                <TableHead>Prompt</TableHead>
                <TableHead>Model</TableHead>
                <TableHead>Tokens</TableHead>
                <TableHead>Created (UTC)</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {historyQuery.data.rows.map((row, index) => (
                <TableRow key={`${row.created_at}-${index}`}>
                  <TableCell>{row.lesson_name}</TableCell>
                  <TableCell>{row.kind}</TableCell>
                  <TableCell>{row.prompt_version}</TableCell>
                  <TableCell>{row.model}</TableCell>
                  <TableCell>
                    {row.tokens_in || 0} / {row.tokens_out || 0}
                  </TableCell>
                  <TableCell>{row.created_at}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        ) : null}
      </CardContent>
    </Card>
  );
}
