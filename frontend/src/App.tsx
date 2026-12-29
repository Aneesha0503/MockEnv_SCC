import { useCallback, useEffect, useState } from "react";
import { api, HttpApiError } from "./api/client";
import { Layout } from "./components/Layout";
import { ConfigPage } from "./pages/ConfigPage";
import { DocMakerPage } from "./pages/DocMakerPage";
import { DocumentLibraryPage } from "./pages/DocumentLibraryPage";
import { EventsPage } from "./pages/EventsPage";
import { ExplorerPage } from "./pages/ExplorerPage";
import { OverviewPage } from "./pages/OverviewPage";
import type { AdminStatus, NavPage, RunHistoryItem } from "./types";

const ADMIN_TOKEN = "";

export function App() {
  const [activePage, setActivePage] = useState<NavPage>("overview");
  const [status, setStatus] = useState<AdminStatus | null>(null);
  const [runs, setRuns] = useState<RunHistoryItem[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);

  const refreshAdminState = useCallback(async () => {
    try {
      const [st, runRes] = await Promise.all([api.getStatus(ADMIN_TOKEN), api.getRuns(ADMIN_TOKEN)]);
      setStatus(st);
      setRuns(runRes.runs);
      setLoadError(null);
    } catch (err) {
      if (err instanceof HttpApiError) {
        setLoadError(`Backend error (${err.status} ${err.code}): ${err.message}`);
      } else {
        setLoadError("Could not reach backend API. Verify the backend is running.");
      }
    }
  }, []);

  useEffect(() => {
    void refreshAdminState();
  }, [refreshAdminState]);

  return (
    <Layout activePage={activePage} onSelectPage={setActivePage} status={status}>
      {loadError && (
        <div className="alert alert-error" style={{ marginBottom: "1rem" }}>
          {loadError}
        </div>
      )}
      {activePage === "overview" && (
        <OverviewPage
          adminToken={ADMIN_TOKEN}
          status={status}
          runs={runs}
          onRefresh={refreshAdminState}
          onNavigate={setActivePage}
        />
      )}
      {activePage === "docmaker" && <DocMakerPage adminToken={ADMIN_TOKEN} />}
      {activePage === "config" && <ConfigPage adminToken={ADMIN_TOKEN} />}
      {activePage === "templates" && (
        <DocumentLibraryPage adminToken={ADMIN_TOKEN} onNavigate={setActivePage} />
      )}
      {activePage === "events" && (
        <EventsPage adminToken={ADMIN_TOKEN} onRefresh={refreshAdminState} />
      )}
      {activePage === "explorer" && <ExplorerPage adminToken={ADMIN_TOKEN} />}
    </Layout>
  );
}

export default App;
