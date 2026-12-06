import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Bug,
  FlaskConical,
  Gauge,
  GitCompare,
  LayoutDashboard,
  Search,
  Server,
} from "lucide-react";
import { useEventStream } from "../../hooks/useEventStream";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard },
  { to: "/audits", label: "Audit Explorer", icon: Search },
  { to: "/comparisons", label: "Differential Compare", icon: GitCompare },
  { to: "/reviews", label: "Disagreement Review", icon: AlertTriangle },
  { to: "/adversarial", label: "Adversarial Lab", icon: FlaskConical },
  { to: "/regressions", label: "Regression Lab", icon: Bug },
  { to: "/performance", label: "Performance", icon: Gauge },
  { to: "/health", label: "System Health", icon: Server },
  { to: "/how-it-works", label: "How WatchTower Works", icon: BookOpen },
];

export function AppShell({ children }: { children: ReactNode }) {
  const { connected, lastEvent } = useEventStream();

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <h1>WatchTower</h1>
          <p>Independent verification. Adversarial testing. Safer AI agents.</p>
        </div>
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
            >
              <Icon size={16} />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </aside>
      <div className="main-area">
        <header className="topbar">
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Activity size={15} color={connected ? "#34d399" : "#fbbf24"} />
            <span>
              SSE Stream: <strong>{connected ? "Connected" : "Reconnecting..."}</strong>
            </span>
            {lastEvent ? (
              <span style={{ color: "#93a4c7", marginLeft: 12 }}>
                Latest: {lastEvent.event_type} ({lastEvent.call_id ?? "system"})
              </span>
            ) : null}
          </div>
          <div style={{ color: "#93a4c7" }}>Synthetic Demonstration Environment</div>
        </header>
        <main className="content">{children}</main>
      </div>
    </div>
  );
}
