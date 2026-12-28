import { useCallback, useState } from "react";
import { api, HttpApiError } from "./api/client";
import { Layout } from "./components/Layout";
import { ConfigPage } from "./pages/ConfigPage";
import { DocMakerPage } from "./pages/DocMakerPage";
import { DocumentLibraryPage } from "./pages/DocumentLibraryPage";
import { EventsPage } from "./pages/EventsPage";
import { ExplorerPage } from "./pages/ExplorerPage";
import { OverviewPage } from "./pages/OverviewPage";
import type { AdminStatus, NavPage, RunHistoryItem } from "./types";

export function App() {
  // Keep admin token strictly in React memory state (never localStorage/sessionStorage).
  const [adminToken, setAdminToken] = useState<string>("");
  const [tokenInput, setTokenInput] = useState<string>("");
  const [authError, setAuthError] = useState<string | null>(null);
  const [authBusy, setAuthBusy] = useState(false);

  const [activePage, setActivePage] = useState<NavPage>("overview");
  const [status, setStatus] = useState<AdminStatus | null>(null);
  const [runs, setRuns] = useState<RunHistoryItem[]>([]);

  const refreshAdminState = useCallback(async (token: string) => {
    const [st, runRes] = await Promise.all([api.getStatus(token), api.getRuns(token)]);
    setStatus(st);
    setRuns(runRes.runs);
  }, []);

  const handleSignIn = async (e: React.FormEvent) => {
    e.preventDefault();
    const candidate = tokenInput.trim();
    if (!candidate) {
      setAuthError("Enter the local ADMIN_API_KEY.");
      return;
    }
    setAuthBusy(true);
    setAuthError(null);
    try {
      await refreshAdminState(candidate);
      setAdminToken(candidate);
      setTokenInput("");
    } catch (err) {
      if (err instanceof HttpApiError) {
        setAuthError(`Authentication failed (${err.status} ${err.code}): ${err.message}`);
      } else {
        setAuthError("Could not reach backend API. Verify the backend is running.");
      }
    } finally {
      setAuthBusy(false);
    }
  };

  const handleSignOut = () => {
    setAdminToken("");
    setTokenInput("");
    setStatus(null);
    setRuns([]);
    setAuthError(null);
    setActivePage("overview");
  };

  if (!adminToken) {
    return (
      <div className="auth-screen">
        <div className="auth-card">
          <span className="auth-brand">Kaveri Auto Works · Mock Environment</span>
          <h1>Control Center Sign In</h1>
          <p>
            Enter the local <code className="mono">ADMIN_API_KEY</code> configured for this mock environment.
            Tokens remain in browser memory only and are never saved to local storage.
          </p>
          {authError && <div className="alert alert-error">{authError}</div>}
          <form onSubmit={handleSignIn}>
            <div className="field">
              <label htmlFor="admin-token-input">Admin Bearer Token</label>
              <input
                id="admin-token-input"
                type="password"
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value)}
                placeholder="Paste ADMIN_API_KEY"
                autoComplete="off"
                autoFocus
              />
            </div>
            <button type="submit" className="btn btn-primary" style={{ width: "100%" }} disabled={authBusy}>
              {authBusy ? "Verifying..." : "Unlock Control Center"}
            </button>
          </form>
        </div>
      </div>
    );
  }

  return (
    <Layout
      activePage={activePage}
      onSelectPage={setActivePage}
      status={status}
      onSignOut={handleSignOut}
    >
      {activePage === "overview" && (
        <OverviewPage
          adminToken={adminToken}
          status={status}
          runs={runs}
          onRefresh={() => refreshAdminState(adminToken)}
          onNavigate={setActivePage}
        />
      )}
      {activePage === "docmaker" && <DocMakerPage adminToken={adminToken} />}
      {activePage === "config" && <ConfigPage adminToken={adminToken} />}
      {activePage === "templates" && (
        <DocumentLibraryPage adminToken={adminToken} onNavigate={setActivePage} />
      )}
      {activePage === "events" && (
        <EventsPage
          adminToken={adminToken}
          onRefresh={() => refreshAdminState(adminToken)}
        />
      )}
      {activePage === "explorer" && <ExplorerPage adminToken={adminToken} />}
    </Layout>
  );
}

export default App;
