import { useCallback, useEffect, useState } from "react";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { deleteMemory, getMemory, getStatus, removeDemo, updateMemory } from "./api";
import Archive from "./components/Archive";
import Assistant from "./components/Assistant";
import Inspector from "./components/Inspector";
import MonthMap from "./components/MonthMap";
import Sidebar from "./components/Sidebar";
import YearMap from "./components/YearMap";
import type { AppStatus, Memory } from "./types";

export default function App() {
  const navigate = useNavigate();
  const location = useLocation();
  const [status, setStatus] = useState<AppStatus | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [inspectorMemory, setInspectorMemory] = useState<Memory | null>(null);
  const [statusError, setStatusError] = useState("");

  const refresh = useCallback(() => {
    setRefreshKey((value) => value + 1);
    getStatus()
      .then(setStatus)
      .catch((err: Error) => setStatusError(err.message));
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  useEffect(() => {
    const keepInspector =
      /^\/map\/\d+\/\d+/.test(location.pathname) || location.pathname === "/archive";
    if (!keepInspector) setInspectorMemory(null);
  }, [location.pathname]);

  const openMemory = useCallback((memory: Memory) => {
    setInspectorMemory(memory);
  }, []);

  async function saveEdit(
    memory: Memory,
    draft: { title: string; description: string; event_date: string; category: string },
  ) {
    const updated = await updateMemory(memory.id, {
      title: draft.title,
      description: draft.description,
      event_date: draft.event_date,
      category: draft.category,
    });
    setInspectorMemory(updated);
    refresh();
  }

  async function confirmDelete(memory: Memory) {
    await deleteMemory(memory.id);
    setInspectorMemory(null);
    refresh();
  }

  const isAssistant = location.pathname === "/assistant";

  return (
    <div className="app-shell">
      <button
        type="button"
        className="menu-btn"
        onClick={() => setSidebarOpen(true)}
        aria-label="Open navigation"
      >
        ☰
      </button>
      <Sidebar status={status} open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <main className={`content${isAssistant ? " content--chat" : ""}`}>
        {statusError ? <p className="banner error">{statusError}</p> : null}
        {status?.demo.present && !isAssistant ? (
          <div className="demo-banner">
            <span>Demo memories are loaded so you can explore the map. They are labeled and removable.</span>
            <button
              type="button"
              className="btn ghost"
              onClick={async () => {
                await removeDemo();
                setInspectorMemory(null);
                refresh();
              }}
            >
              Remove demo data
            </button>
          </div>
        ) : null}
        <Routes>
          <Route path="/" element={<Navigate to="/map" replace />} />
          <Route
            path="/map"
            element={<Navigate to={`/map/${new Date().getFullYear()}`} replace />}
          />
          <Route
            path="/map/:year"
            element={
              <YearMap
                refreshKey={refreshKey}
                onAddMemory={() => navigate("/assistant?compose=1")}
              />
            }
          />
          <Route
            path="/map/:year/:month"
            element={
              <MonthMap
                refreshKey={refreshKey}
                onAddMemory={() => navigate("/assistant?compose=1")}
                onOpenMemory={openMemory}
              />
            }
          />
          <Route
            path="/assistant"
            element={
              <Assistant
                status={status}
                refreshKey={refreshKey}
                onSaved={refresh}
                onReset={refresh}
                onEditMemory={(memory) => {
                  setInspectorMemory(memory);
                }}
              />
            }
          />
          <Route
            path="/archive"
            element={
              <Archive
                refreshKey={refreshKey}
                onOpenMemory={openMemory}
                onReset={() => {
                  setInspectorMemory(null);
                  refresh();
                }}
              />
            }
          />
          <Route
            path="/memories/:id"
            element={<MemoryRedirect onOpen={openMemory} />}
          />
        </Routes>
      </main>
      {inspectorMemory ? (
        <div className="inspector-wrap">
          <Inspector
            memory={inspectorMemory}
            onClose={() => setInspectorMemory(null)}
            onEditSave={saveEdit}
            onDelete={confirmDelete}
          />
        </div>
      ) : null}
    </div>
  );
}

function MemoryRedirect({ onOpen }: { onOpen: (memory: Memory) => void }) {
  const navigate = useNavigate();
  useEffect(() => {
    const id = window.location.pathname.split("/").pop();
    if (!id) return;
    getMemory(id)
      .then((memory) => {
        onOpen(memory);
        navigate(memory.map_path, { replace: true });
      })
      .catch(() => navigate("/archive", { replace: true }));
  }, [navigate, onOpen]);
  return <p className="muted">Opening memory…</p>;
}
