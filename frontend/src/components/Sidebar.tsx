import { NavLink } from "react-router-dom";
import type { AppStatus } from "../types";

type Props = {
  status: AppStatus | null;
  open: boolean;
  onClose: () => void;
};

export default function Sidebar({ status, open, onClose }: Props) {
  const assistant = status?.assistant ?? status?.hermes;
  const hermesLabel = assistant?.available
    ? assistant.mode === "test-double"
      ? "Test double"
      : assistant.mode === "openai"
        ? "OpenAI connected"
        : "Assistant connected"
    : "Assistant unavailable";

  return (
    <>
      <div className={`sidebar-backdrop${open ? " is-open" : ""}`} onClick={onClose} />
      <aside className={`sidebar${open ? " is-open" : ""}`}>
        <div className="brand">ATHAR</div>
        <nav>
          <NavLink to="/map" onClick={onClose} className={({ isActive }) => (isActive ? "active" : "")}>
            <span className="nav-icon">◎</span>
            Memory Map
          </NavLink>
          <NavLink
            to="/assistant"
            onClick={onClose}
            className={({ isActive }) => (isActive ? "active" : "")}
          >
            <span className="nav-icon">◌</span>
            Assistant
          </NavLink>
          <NavLink
            to="/archive"
            onClick={onClose}
            className={({ isActive }) => (isActive ? "active" : "")}
          >
            <span className="nav-icon">▤</span>
            Archive
          </NavLink>
        </nav>
        <div className="sidebar-status">
          <span className={`status-dot${(status?.assistant ?? status?.hermes)?.available ? " is-on" : ""}`} />
          {hermesLabel}
        </div>
      </aside>
    </>
  );
}
