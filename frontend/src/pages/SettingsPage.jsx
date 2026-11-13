import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { Alert, AlertDescription } from "../components/ui/alert";
import { Button } from "../components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "../components/ui/card";
import { Checkbox } from "../components/ui/checkbox";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";
import { Spinner } from "../components/ui/spinner";

export default function SettingsPage() {
  const queryClient = useQueryClient();
  const configQuery = useQuery({
    queryKey: ["config"],
    queryFn: api.getConfig,
  });

  const [model, setModel] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [clearKey, setClearKey] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (configQuery.data?.model) setModel(configQuery.data.model);
  }, [configQuery.data?.model]);

  const save = useMutation({
    mutationFn: (payload) => api.saveConfig(payload),
    onSuccess: (data) => {
      queryClient.setQueryData(["config"], data);
      setApiKey("");
      setClearKey(false);
      setSaved(true);
      setError("");
    },
    onError: (mutationError) => {
      setSaved(false);
      setError(mutationError.message);
    },
  });

  function handleSubmit(event) {
    event.preventDefault();
    setSaved(false);
    setError("");
    save.mutate({
      model,
      api_key: apiKey,
      clear_key: clearKey,
    });
  }

  const config = configQuery.data;

  return (
    <div className="space-y-4">
      {configQuery.isPending ? (
        <div className="flex items-center gap-2 text-muted-foreground">
          <Spinner />
          Loading settings...
        </div>
      ) : null}

      {configQuery.isError ? (
        <Alert variant="destructive">
          <AlertDescription>{configQuery.error.message}</AlertDescription>
        </Alert>
      ) : null}

      {config ? (
        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">DeepSeek API key</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <p>
                {config.configured
                  ? "Status: Configured for this session"
                  : "Status: Not configured"}
              </p>
              {!config.configured ? (
                <Alert variant="warning">
                  <AlertDescription>
                    Set your DeepSeek API key below before generating.
                  </AlertDescription>
                </Alert>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">DeepSeek model</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <p>Current model: {config.model}</p>
              <p className="text-sm text-muted-foreground">
                Base URL: {config.base_url}
              </p>
            </CardContent>
          </Card>
        </div>
      ) : null}

      {saved ? (
        <Alert variant="success">
          <AlertDescription>
            Settings saved for this session.
          </AlertDescription>
        </Alert>
      ) : null}

      {error ? (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <Card>
        <CardContent className="pt-5">
          <form onSubmit={handleSubmit} className="max-w-xl space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="settings-model">DeepSeek model</Label>
              <Input
                id="settings-model"
                value={model}
                onChange={(event) => setModel(event.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="settings-key">DeepSeek API key</Label>
              <Input
                id="settings-key"
                type="password"
                value={apiKey}
                onChange={(event) => setApiKey(event.target.value)}
                placeholder={
                  config?.configured
                    ? "Leave blank to keep the current session key"
                    : "Enter your DeepSeek API key"
                }
              />
            </div>

            <label
              htmlFor="settings-clear"
              className="flex items-center gap-2 text-sm"
            >
              <Checkbox
                id="settings-clear"
                checked={clearKey}
                onCheckedChange={(value) => setClearKey(value === true)}
              />
              Remove the key from this session
            </label>

            <Button type="submit" disabled={save.isPending}>
              {save.isPending ? "Saving..." : "Save settings"}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
