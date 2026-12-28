import type { ReactNode } from "react";
import type { AdminStatus, NavPage } from "../types";
import { StatusBadge } from "./StatusBadge";

interface LayoutProps {
  activePage: NavPage;
  onSelectPage: (page: NavPage) => void;
  status: AdminStatus | null;
  onSignOut: () => void;
  children: ReactNode;
}

const NAV_ITEMS: Array<{ id: NavPage; label: string; tag?: string }> = [
  { id: "overview", label: "Overview" },
  { id: "templates", label: "Document Library" },
  { id: "config", label: "Enterprise Configuration" },
  { id: "events", label: "Events & Triggers" },
  { id: "explorer", label: "Enterprise Explorer" },
];

const PAGE_TITLES: Record<NavPage, string> = {
  overview: "Overview",
  templates: "Document Library",
  docmaker: "Document Library",
  config: "Enterprise Configuration",
  events: "Events & Triggers",
  explorer: "Enterprise Explorer",
};

export function Layout({ activePage, onSelectPage, status, onSignOut, children }: LayoutProps) {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-block">
          <div className="brand-title">Kaveri Auto Works</div>
          <div className="brand-sub">Mock Enterprise Control Center</div>
        </div>
        <nav className="nav-list" aria-label="Main navigation">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`nav-btn ${activePage === item.id ? "active" : ""}`}
              onClick={() => onSelectPage(item.id)}
            >
              <span>{item.label}</span>
              {item.tag && <span className="nav-tag">{item.tag}</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div>Fictional synthetic environment</div>
          <div>Stage 05 active baseline</div>
          <button type="button" className="btn btn-sm" onClick={onSignOut}>
            Lock Session
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <h1 className="topbar-title">{PAGE_TITLES[activePage]}</h1>
          <div className="topbar-meta">
            {status && (
              <>
                <StatusBadge status={status.status} />
                <span>
                  Epoch: <strong className="mono">{status.epoch}</strong>
                </span>
                <span>
                  Business Clock:{" "}
                  <strong className="mono">{status.business_time ?? "Not initialized"}</strong>
                </span>
              </>
            )}
          </div>
        </header>
        <main className="content">{children}</main>
      </div>
    </div>
  );
}
