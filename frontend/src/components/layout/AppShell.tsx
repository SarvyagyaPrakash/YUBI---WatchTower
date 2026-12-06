import type { ReactNode } from "react";
import { Link, NavLink } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Bug,
  FlaskConical,
  Gauge,
  GitCompare,
  Home,
  LayoutDashboard,
  Search,
  Server,
} from "lucide-react";
import { useEventStream } from "../../hooks/useEventStream";
import { WatchTowerMark } from "../common/WatchTowerMark";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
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
          <Link to="/" className="brand-row">
            <WatchTowerMark size={26} />
            <h1>WATCHTOWER</h1>
          </Link>
          <p>AI SHOULD BE SMART. SAFETY SHOULD BE CERTAIN.</p>
        </div>
        <NavLink to="/" className="nav-link" end>
          <Home size={15} />
          <span>Product Overview</span>
        </NavLink>
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/dashboard"}
              className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
            >
              <Icon size={15} />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </aside>
      <div className="main-area">
        <header className="topbar">
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Activity size={14} color={connected ? "#15803D" : "#A16207"} />
            <span>
              SSE Stream: <strong>{connected ? "Connected" : "Reconnecting..."}</strong>
            </span>
            {lastEvent ? (
              <span style={{ color: "#555D57", marginLeft: 12 }}>
                Latest: {lastEvent.event_type} ({lastEvent.call_id ?? "system"})
              </span>
            ) : null}
          </div>
          <div style={{ color: "#555D57", fontWeight: 600, fontSize: 11.5, textTransform: "uppercase", letterSpacing: "0.06em" }}>
            Independent Verification Console
          </div>
        </header>
        <main className="content">{children}</main>
        <footer className="console-footer">
          <span>WATCHTOWER SAFETY VERIFICATION CONSOLE</span>
          <span style={{ color: "#171E19", fontWeight: 700 }}>Made by Sarvyagya Prakash</span>
        </footer>
      </div>
    </div>
  );
}
