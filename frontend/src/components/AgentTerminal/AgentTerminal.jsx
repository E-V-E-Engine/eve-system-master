import React, { useEffect, useRef, useState, useCallback, useMemo } from "react";
import {
  Activity,
  Wifi,
  AlertTriangle,
  Clock,
  RotateCcw,
  Cpu,
  Zap,
  CheckCircle2,
  Loader2,
  ArrowDownToLine,
} from "lucide-react";

// helpers
const getLineColor = (line) => {
  const l = line.toLowerCase();
  // Heartbeat lines — always pink regardless of worker prefix
  if (l.includes("heartbeat") || l.includes("💓") || l.includes("❤"))
    return "text-pink-400";
  if (l.includes("error") || l.includes("failed") || l.includes("exception"))
    return "text-red-400";
  if (l.includes("warning") || l.includes("warn"))
    return "text-yellow-400";
  if (
    l.includes("success") || l.includes("✅") ||
    l.includes("registered") || l.includes("ready") || l.includes("complete")
  )
    return "text-green-400";
  if (l.startsWith("[master]"))
    return "text-purple-400";
  if (l.startsWith("[coding]"))
    return "text-cyan-400";
  if (l.startsWith("[documentation]") || l.startsWith("[doc]"))
    return "text-blue-300";
  if (l.startsWith("[analysis]"))
    return "text-teal-400";
  if (l.includes("info") || l.includes("🚀") || l.includes("📡"))
    return "text-blue-300";
  return "text-slate-300";
};

const statusColor = (status) => {
  if (!status) return "text-slate-500";
  const s = status.toLowerCase();
  if (s === "healthy" || s === "active") return "text-green-400";
  if (s === "degraded" || s === "busy") return "text-yellow-400";
  if (s === "dead" || s === "offline") return "text-red-400";
  return "text-slate-400";
};

const statusDot = (status) => {
  if (!status) return "bg-slate-600";
  const s = status.toLowerCase();
  if (s === "healthy" || s === "active") return "bg-green-400 animate-pulse";
  if (s === "degraded" || s === "busy") return "bg-yellow-400 animate-pulse";
  if (s === "dead" || s === "offline") return "bg-red-500";
  return "bg-slate-500";
};

// Extract active task rows from queue.agents + capability_queues in workerStatus
const buildActiveTasks = (queue, dbAgents) => {
  if (!queue || !queue.agents) return [];
  const tasks = [];
  const agents = queue.agents || {};
  const capQueues = queue.capability_queues || {};

  Object.entries(agents).forEach(([agentId, info]) => {
    if (info.status === "busy" || info.current_task) {
      // Try to find a friendly name from db_agents
      const dbMatch = dbAgents?.find(
        (a) =>
          (a.name || "").toLowerCase() === agentId.toLowerCase() ||
          (a.specialization || "").toLowerCase() === (info.capabilities?.[0] || "").toLowerCase()
      );
      const cap = info.capabilities?.[0] || "unknown";
      const capStats = capQueues[cap] || {};
      tasks.push({
        agentId,
        name: dbMatch?.name || agentId,
        capability: cap,
        currentTask: info.current_task || null,
        status: info.status,
        waiting: capStats.waiting || 0,
        enqueued: capStats.enqueued || 0,
      });
    }
  });

  // Also show idle agents with waiting tasks
  Object.entries(agents).forEach(([agentId, info]) => {
    if (info.status !== "busy" && !info.current_task) {
      const cap = info.capabilities?.[0] || "unknown";
      const capStats = capQueues[cap] || {};
      if (capStats.waiting > 0) {
        const dbMatch = dbAgents?.find(
          (a) =>
            (a.name || "").toLowerCase() === agentId.toLowerCase() ||
            (a.specialization || "").toLowerCase() === cap.toLowerCase()
        );
        tasks.push({
          agentId,
          name: dbMatch?.name || agentId,
          capability: cap,
          currentTask: null,
          status: info.status,
          waiting: capStats.waiting || 0,
          enqueued: capStats.enqueued || 0,
        });
      }
    }
  });

  return tasks;
};

// ── Task block parser ─────────────────────────────────────────────────────
// Detects structured task execution blocks emitted by workers and turns them
// into rich objects for styled rendering.

const TASK_HEADERS = [
  { pattern: /🔥.*CODING.*TASK/i, type: "coding", icon: "🔥", label: "CODING TASK" },
  { pattern: /📊.*ANALYSIS.*TASK|🔍.*ANALYSIS|🧠.*ANALYSIS/i, type: "analysis", icon: "📊", label: "ANALYSIS TASK" },
  { pattern: /📝.*DOC.*TASK|📄.*DOCUMENT.*TASK/i, type: "documentation", icon: "📝", label: "DOCUMENTATION TASK" },
  { pattern: /🤖.*GENERAL.*TASK|🤖.*TASK RECEIVED/i, type: "general", icon: "🤖", label: "TASK" },
  // catch-all after specific ones
  { pattern: /TASK RECEIVED/i, type: "general", icon: "⚡", label: "TASK" },
];

const DONE_PATTERNS = [
  /✅.*completed.*in\s+([\d.]+)s/i,
  /✅.*task.*completed/i,
  /❌.*failed/i,
  /❌.*error/i,
];

const parseTaskBlocks = (lines) => {
  const blocks = [];
  let current = null;

  for (let i = 0; i < lines.length; i++) {
    const raw = lines[i];
    // strip timestamp prefix [HH:MM:SS] and worker prefix [CODING] / [MASTER] etc.
    const line = raw
      .replace(/^\[\d{2}:\d{2}:\d{2}\]\s*/, "")
      .replace(/^\[(CODING|DOCUMENTATION|DOC|ANALYSIS|MASTER)\]\s*/i, "");

    // Check if this line starts a new task block
    const header = TASK_HEADERS.find((h) => h.pattern.test(line));
    if (header) {
      if (current) blocks.push(current);
      current = {
        type: header.type,
        icon: header.icon,
        label: header.label,
        lines: [line],
        prompt: "",
        status: "running",   // running | success | error
        elapsed: null,
        httpStatus: null,
        startIdx: i,
      };
      continue;
    }

    if (!current) continue;

    current.lines.push(line);

    // Extract prompt (first occurrence of "Prompt:")
    if (!current.prompt && /^Prompt:/i.test(line)) {
      current.prompt = line.replace(/^Prompt:\s*/i, "").trim();
    }

    // Check for success completion
    // Matches worker completion prints: "✅ Coding task completed in 2.3s"
    // Also matches master completion prints: "✅ CODING task completed by Worker Analysis in 11.31s"
    const doneMatch = line.match(/✅.*completed.*in\s+([\d.]+)s/i) || line.match(/✅.*completed/i);
    if (doneMatch) {
      current.status = "success";
      current.elapsed = doneMatch[1] ? parseFloat(doneMatch[1]) : null;
    } else if (/❌/.test(line) && /failed|error|exception/i.test(line)) {
      if (current.status !== "success") current.status = "error";
    }

    // HTTP completion line from worker uvicorn (worker-side terminator)
    const httpMatch = line.match(/"(POST|GET)\s+\/[a-zA-Z0-9_\/-]*"\s+(\d+)/);
    if (httpMatch && line.includes("/execute")) {
      current.httpStatus = parseInt(httpMatch[2], 10);
    }

    // Master-side terminator: closing ══ separator AFTER we already have a status
    if (/^={50,}/.test(line) && current.status !== "running" && current.lines.length > 3) {
      blocks.push(current);
      current = null;
    }
  }

  if (current) blocks.push(current);

  // Return last 10 blocks (most recent last)
  return blocks.slice(-10);
};

// ── TaskExecutionCard component ───────────────────────────────────────────────
const TaskExecutionCard = ({ block, isLatest, isLast }) => {
  const [expanded, setExpanded] = React.useState(isLatest);

  const bgClass =
    block.status === "success"
      ? "bg-green-950/10"
      : block.status === "error"
        ? "bg-red-950/10"
        : "bg-cyan-950/10 animate-pulse";

  const statusBadge =
    block.status === "success"
      ? <span className="text-green-400 text-xs">✅ COMPLETED{block.elapsed ? ` · ${block.elapsed.toFixed(2)}s` : ""}</span>
      : block.status === "error"
        ? <span className="text-red-400 text-xs">❌ FAILED</span>
        : <span className="text-cyan-400 text-xs flex items-center gap-1"><Loader2 size={10} className="animate-spin" /> EXECUTING…</span>;

  return (
    <div className={`${bgClass} ${isLast ? '' : 'border-b border-white/10'}`}>
      {/* Header row */}
      <button
        onClick={() => setExpanded((e) => !e)}
        className="w-full flex items-center gap-3 px-3 py-2 hover:bg-white/5 transition text-left"
      >
        <span className="text-base">{block.icon}</span>
        <span className="font-bold text-xs tracking-widest text-white flex-1">{block.label}</span>
        {statusBadge}
        {block.httpStatus && (
          <span className={`text-xs ml-2 w-14 text-right ${block.httpStatus < 300 ? "text-green-500" : "text-red-400"}`}>
            HTTP {block.httpStatus}
          </span>
        )}
        <span className="text-slate-600 text-xs ml-2 w-4 text-center">{expanded ? "▲" : "▼"}</span>
      </button>

      {/* Body */}
      {expanded && (
        <div className="px-3 pb-3">
          {/* Separator */}
          <div className="text-slate-600 text-xs mb-2">{"═".repeat(60)}</div>

          {/* Prompt preview */}
          {block.prompt && (
            <div className="mb-2">
              <div className="text-slate-500 text-xs mb-0.5">Prompt:</div>
              <div className="text-slate-200 text-xs bg-[#0b1220] rounded px-2 py-1.5 border border-white/10 break-words">
                {block.prompt.slice(0, 400)}{block.prompt.length > 400 ? "…" : ""}
              </div>
            </div>
          )}

          {/* All log lines */}
          <div className="font-mono text-xs space-y-0.5 max-h-72 overflow-y-auto terminal-scroll">
            {block.lines.map((l, i) => (
              <div key={i} className={`${getLineColor(l)} whitespace-pre-wrap break-all leading-relaxed`}>
                {l}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

const AgentTerminal = ({ agentName, nodeId, showTaskExecution = true }) => {
  const [logs, setLogs] = useState([]);
  const [heartbeat, setHeartbeat] = useState({ cpu: 0, ram: 0, timestamp: null });
  const [workerStatus, setWorkerStatus] = useState({ workers: [], db_agents: [], queue: {}, reachable: false });
  const [fetchInfo, setFetchInfo] = useState({ count: 0, last: null, logCount: 0, source: "SSE" });
  const [isLoading, setIsLoading] = useState(false);
  const [activeTasks, setActiveTasks] = useState([]);
  const [taskBlocks, setTaskBlocks] = useState([]);
  const [autoScroll, setAutoScroll] = useState(true);
  const [sseStatus, setSseStatus] = useState("connecting"); // connecting | connected | error
  const [sseKey, setSseKey] = useState(0); // increment to force SSE reconnect

  const terminalRef = useRef(null);

  const parseHeartbeat = useCallback((lines) => {
    for (let i = lines.length - 1; i >= 0; i--) {
      const line = lines[i];
      if (line.includes("Heartbeat") || line.includes("heartbeat")) {
        const cpu = line.match(/CPU:\s*([\d.]+)%/);
        const ram = line.match(/RAM:\s*([\d.]+)%/);
        if (cpu || ram) {
          setHeartbeat({
            cpu: cpu ? parseFloat(cpu[1]) : 0,
            ram: ram ? parseFloat(ram[1]) : 0,
            timestamp: new Date().toLocaleTimeString(),
          });
          break;
        }
      }
    }
  }, []);

  // Derive the log prefix tag for this agent from the agentName prop
  // e.g. "E.V.E. CODING NODE" → "coding"  →  SSE param agent=coding
  const agentTag = useMemo(() => {
    const n = (agentName || "").toUpperCase();
    if (n.includes("CODING")) return "coding";
    if (n.includes("DOCUMENTATION") || n.includes("DOC")) return "documentation";
    if (n.includes("ANALYSIS")) return "analysis";
    if (n.includes("MISC") || n.includes("SYSTEM")) return "misc";
    return "all"; // show all logs if no specific agent
  }, [agentName]);

  const fetchWorkerStatus = useCallback(async () => {
    try {
      const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";
      const res = await fetch(`${API_BASE}/api/logs/worker-status`);
      if (res.ok) {
        const data = await res.json();
        setWorkerStatus(data);
        setActiveTasks(buildActiveTasks(data.queue, data.db_agents));
      }
    } catch (_) { }
  }, []);

  // ── SSE connection for real-time log streaming ──────────────────────────
  // Reconnects whenever agentTag changes or sseKey increments (manual refresh)
  useEffect(() => {
    setSseStatus("connecting");
    setLogs([]);

    const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";
    const url = `${API_BASE}/api/logs/stream?agent=${encodeURIComponent(agentTag)}&limit=500`;
    const source = new EventSource(url);

    source.onopen = () => setSseStatus("connected");
    source.onerror = () => setSseStatus("error");

    // Initial history — sent once as a JSON array
    source.addEventListener("init", (e) => {
      try {
        const lines = JSON.parse(e.data);
        setLogs(lines);
      } catch (_) { }
    });

    // Individual new lines streamed in real-time
    source.onmessage = (e) => {
      const line = e.data;
      if (!line) return;
      setLogs((prev) => {
        const updated = [...prev, line];
        return updated.length > 2000 ? updated.slice(-2000) : updated;
      });
    };

    return () => source.close();
  }, [agentTag, sseKey]);

  // ── Parse heartbeat & task blocks whenever logs change ──────────────────
  useEffect(() => {
    if (logs.length === 0) return;
    parseHeartbeat(logs);
    setFetchInfo((prev) => ({
      ...prev,
      logCount: logs.length,
      source: "SSE",
      last: new Date().toLocaleTimeString(),
    }));
  }, [logs, parseHeartbeat]);

  // Debounced task-block parsing (slightly expensive — runs 200 ms after last log update)
  useEffect(() => {
    const t = setTimeout(() => setTaskBlocks(parseTaskBlocks(logs)), 200);
    return () => clearTimeout(t);
  }, [logs]);

  // Auto-scroll to bottom when logs change and autoScroll is enabled
  useEffect(() => {
    if (autoScroll && terminalRef.current) {
      terminalRef.current.scrollTop = terminalRef.current.scrollHeight;
    }
  }, [logs, autoScroll]);

  // Detect manual scrolling — pause auto-scroll when user scrolls up,
  // re-enable when they scroll back to the bottom
  const handleTerminalScroll = useCallback(() => {
    if (!terminalRef.current) return;
    const el = terminalRef.current;
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 50;
    setAutoScroll(atBottom);
  }, []);

  // Worker-status polling (every 3 s)
  useEffect(() => {
    fetchWorkerStatus();
    const statusInterval = setInterval(fetchWorkerStatus, 3000);
    return () => clearInterval(statusInterval);
  }, [fetchWorkerStatus]);

  const handleRefresh = async () => {
    setIsLoading(true);
    // Re-open SSE connection (clears logs + reconnects)
    setSseKey((k) => k + 1);
    await fetchWorkerStatus();
    setIsLoading(false);
  };

  const displayAgents = workerStatus.db_agents?.length
    ? workerStatus.db_agents
    : workerStatus.workers || [];

  const thisAgent = displayAgents.find((a) =>
    agentName?.toLowerCase().includes((a.specialization || a.name || "").toLowerCase())
  );

  const state =
    thisAgent?.status === "active" || thisAgent?.status === "busy"
      ? "EXECUTING"
      : "IDLE";

  const health = thisAgent?.status === "active" || thisAgent?.status === "idle"
    ? "HEALTHY"
    : thisAgent?.status ? thisAgent.status.toUpperCase() : "HEALTHY";

  const connected = workerStatus.reachable !== false;
  const queueStats = workerStatus.queue || {};
  const totalQueued = typeof queueStats.total_waiting === "number" ? queueStats.total_waiting : 0;
  const totalInFlight = typeof queueStats.total_in_flight === "number" ? queueStats.total_in_flight
    : typeof queueStats.processing === "number" ? queueStats.processing : 0;
  const capQueues = queueStats.capability_queues || {};

  return (
    <div className="min-h-screen bg-[#0b1220] text-white font-mono p-6 pt-40">
      {/* Header */}
      <div className="flex justify-between items-center border-b border-white/10 pb-4 mb-6">
        <div>
          <div className="text-xs text-slate-400 tracking-widest">[AGENT]</div>
          <h1 className="text-xl text-cyan-400 font-bold">{agentName}</h1>
        </div>
        <div className="flex gap-8 text-sm items-start">
          <div>
            <div className="text-slate-400 text-xs">[NODE ID]</div>
            <div>{nodeId}</div>
          </div>
          <div>
            <div className="text-slate-400 text-xs">[STATE]</div>
            <div className={state === "EXECUTING" ? "text-cyan-400 animate-pulse" : "text-blue-400"}>{state}</div>
          </div>
          <div>
            <div className="text-slate-400 text-xs">[HEALTH]</div>
            <div className="flex items-center gap-2 text-green-400">
              <Activity size={16} />
              {health}
            </div>
          </div>
          <div>
            <div className="text-slate-400 text-xs">[MASTER]</div>
            <div className={`flex items-center gap-2 ${connected ? "text-green-400" : "text-red-400"}`}>
              <Wifi size={16} />
              {connected ? "CONNECTED" : "OFFLINE"}
            </div>
          </div>
          <button
            onClick={() => setAutoScroll((v) => !v)}
            className={`px-3 py-1 text-xs rounded border flex items-center gap-2 transition ${autoScroll
              ? "bg-green-900/50 hover:bg-green-700 text-green-300 border-green-500/50"
              : "bg-slate-800/50 hover:bg-slate-700 text-slate-400 border-slate-500/50"
              }`}
          >
            <ArrowDownToLine size={14} />
            {autoScroll ? "AUTO-SCROLL ON" : "AUTO-SCROLL OFF"}
          </button>
          <button
            onClick={handleRefresh}
            disabled={isLoading}
            className="px-3 py-1 bg-blue-900/50 hover:bg-blue-700 text-blue-300 text-xs rounded border border-blue-500/50 flex items-center gap-2 transition disabled:opacity-50"
          >
            <RotateCcw size={14} className={isLoading ? "animate-spin" : ""} />
            {isLoading ? "LOADING…" : "REFRESH"}
          </button>
        </div>
      </div>

      {/* Heartbeat Banner */}
      <div className="mb-6 bg-gradient-to-r from-red-900/30 to-cyan-900/30 border border-white/10 rounded p-4 grid grid-cols-3 divide-x divide-white/10">
        <div className="text-center">
          <div className="text-xs text-slate-400 mb-1">[HEARTBEAT]</div>
          <div className="text-2xl">❤</div>
          <div className={`text-xs mt-1 ${heartbeat.timestamp ? "text-red-400 animate-pulse" : "text-slate-500"}`}>
            {heartbeat.timestamp ? "ACTIVE" : "WAITING"}
          </div>
        </div>
        <div className="text-center">
          <div className="text-xs text-slate-400 mb-1">[CPU]</div>
          <div className="text-3xl font-bold text-red-400">{heartbeat.cpu.toFixed(1)}%</div>
          <div className="w-3/4 mx-auto mt-1 h-1 bg-[#111a2d] rounded">
            <div className="h-1 bg-red-500 rounded transition-all" style={{ width: `${Math.min(heartbeat.cpu, 100)}%` }} />
          </div>
        </div>
        <div className="text-center">
          <div className="text-xs text-slate-400 mb-1">[RAM]</div>
          <div className="text-3xl font-bold text-cyan-400">{heartbeat.ram.toFixed(1)}%</div>
          <div className="w-3/4 mx-auto mt-1 h-1 bg-[#111a2d] rounded">
            <div className="h-1 bg-cyan-500 rounded transition-all" style={{ width: `${Math.min(heartbeat.ram, 100)}%` }} />
          </div>
        </div>
      </div>

      {/* Live Worker Activity Strip */}
      {displayAgents.length > 0 && (
        <div className="mb-6 border border-white/10 rounded bg-[#0f1623] p-4">
          <div className="text-xs text-slate-400 mb-3 tracking-widest">[LIVE WORKER ACTIVITY]</div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {displayAgents.map((agent) => {
              const agentStatus = agent.status || "idle";
              const spec = agent.specialization || agent.name || "unknown";
              const cpu = typeof agent.cpu === "number" ? agent.cpu : 0;
              const mem = typeof agent.memory === "number" ? agent.memory : 0;
              const agentKey = spec.toLowerCase();
              const lastActivity = [...logs].reverse().find(
                (l) => l.toLowerCase().includes(agentKey) || l.toLowerCase().includes(`worker-${agentKey}`)
              );

              return (
                <div key={agent.id || spec} className="bg-[#0b1220] border border-white/10 rounded p-3 space-y-2">
                  <div className="flex items-center gap-2">
                    <span className={`w-2 h-2 rounded-full flex-shrink-0 ${statusDot(agentStatus)}`} />
                    <span className="text-cyan-300 font-bold text-xs uppercase tracking-wide truncate">
                      {agent.name || `Worker-${spec}`}
                    </span>
                    <span className={`ml-auto text-xs font-mono ${statusColor(agentStatus)}`}>
                      {agentStatus.toUpperCase()}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500">
                    Spec: <span className="text-slate-300">{spec}</span>
                  </div>
                  <div className="space-y-1">
                    <div className="flex items-center gap-2 text-xs">
                      <span className="text-slate-500 w-7">CPU</span>
                      <div className="flex-1 h-1 bg-[#1a2540] rounded">
                        <div className="h-1 bg-red-500 rounded" style={{ width: `${Math.min(cpu, 100)}%` }} />
                      </div>
                      <span className="text-red-400 w-12 text-right">{cpu.toFixed(1)}%</span>
                    </div>
                    <div className="flex items-center gap-2 text-xs">
                      <span className="text-slate-500 w-7">RAM</span>
                      <div className="flex-1 h-1 bg-[#1a2540] rounded">
                        <div className="h-1 bg-cyan-500 rounded" style={{ width: `${Math.min(mem, 100)}%` }} />
                      </div>
                      <span className="text-cyan-400 w-12 text-right">{mem.toFixed(1)}%</span>
                    </div>
                  </div>
                  {lastActivity && (
                    <div className="text-xs text-slate-500 truncate border-t border-white/5 pt-1" title={lastActivity}>
                      ↳ {lastActivity.slice(0, 65)}{lastActivity.length > 65 ? "…" : ""}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Active Task Execution Panel */}
      {showTaskExecution && <div className="mb-6 border border-cyan-500/20 rounded bg-[#0a1628] p-4">
        <div className="flex items-center justify-between mb-3">
          <div className="text-xs text-cyan-400 tracking-widest flex items-center gap-2">
            <Zap size={12} className="text-cyan-400" />
            [ACTIVE TASK EXECUTION]
          </div>
          <div className="flex gap-3 text-xs">
            <span className="text-slate-400">In-Flight: <span className="text-cyan-400 font-bold">{totalInFlight}</span></span>
            <span className="text-slate-400">Queued: <span className="text-yellow-400 font-bold">{totalQueued}</span></span>
          </div>
        </div>

        {activeTasks.length === 0 && totalInFlight === 0 ? (
          <div className="text-slate-600 text-xs italic">No tasks currently executing — system idle</div>
        ) : (
          <div className="space-y-2">
            {activeTasks.length > 0 ? (
              <div className="border border-cyan-500/20 rounded overflow-hidden">
                {activeTasks.map((t, i) => (
                  <div
                    key={t.agentId}
                    className={`flex items-center gap-3 px-3 py-2 text-xs ${i !== activeTasks.length - 1 ? 'border-b border-white/5' : ''} ${t.status === "busy" ? "bg-cyan-900/10" : "bg-[#0f1623]"}`}
                  >
                    <div className="flex items-center gap-2 w-1/4">
                      {t.status === "busy" ? (
                        <Loader2 size={10} className="text-cyan-400 animate-spin flex-shrink-0" />
                      ) : (
                        <Clock size={10} className="text-yellow-400 flex-shrink-0" />
                      )}
                      <span className={`font-bold truncate ${t.status === "busy" ? "text-cyan-300" : "text-slate-300"}`}>
                        {t.name}
                      </span>
                    </div>
                    <span
                      className={`flex-shrink-0 px-1.5 py-0.5 rounded text-[10px] font-mono ${t.status === "busy"
                        ? "bg-cyan-900/60 text-cyan-300"
                        : "bg-slate-800 text-slate-400"
                        }`}
                    >
                      {t.status.toUpperCase()}
                    </span>
                    <div className="text-slate-500 w-1/4">
                      Capability: <span className="text-slate-300 font-mono">{t.capability}</span>
                    </div>
                    <div className="flex-1 truncate">
                      {t.currentTask ? (
                        <span className="text-slate-500 font-mono">
                          Task: <span className="text-cyan-400">{t.currentTask}</span>
                        </span>
                      ) : (
                        t.waiting > 0 && <span className="text-slate-500">Queued: <span className="text-yellow-400">{t.waiting}</span></span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-slate-500 text-xs">
                {totalInFlight} task(s) in flight — agent details loading…
              </div>
            )}
          </div>
        )}

        {/* Capability queue breakdown */}
        {Object.keys(capQueues).length > 0 && (
          <div className="mt-3 pt-3 border-t border-white/5">
            <div className="text-xs text-slate-500 mb-2">Capability Queues:</div>
            <div className="flex flex-wrap gap-2">
              {Object.entries(capQueues).map(([cap, stats]) => (
                <div key={cap} className="flex items-center gap-1.5 bg-[#111a2d] border border-white/10 rounded px-2 py-1 text-xs">
                  <span className="text-slate-400 font-mono">{cap}</span>
                  {stats.waiting > 0 && (
                    <span className="text-yellow-400">↑{stats.waiting}</span>
                  )}
                  <span className="text-slate-600">·</span>
                  <span className="text-green-400">✓{stats.dequeued || 0}</span>
                  {stats.dropped > 0 && <span className="text-red-400">✗{stats.dropped}</span>}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Task execution blocks */}
        {taskBlocks.length > 0 && !(agentName || "").toUpperCase().includes("MISC") && (
          <div className="mt-3 pt-3 border-t border-white/5">
            <div className="text-xs text-slate-500 mb-2">Task Execution Log ({taskBlocks.length}):</div>
            <div className="border border-cyan-500/20 rounded overflow-hidden">
              {taskBlocks.map((block, i) => (
                <TaskExecutionCard key={i} block={block} isLatest={i === taskBlocks.length - 1} isLast={i === taskBlocks.length - 1} />
              ))}
            </div>
          </div>
        )}
      </div>}

      {/* Main Layout */}
      <div className="grid grid-cols-4 gap-6">
        {/* Terminal */}
        <div className="col-span-3 flex flex-col gap-0">
          {/* Raw log stream */}
          <div
            ref={terminalRef}
            onScroll={handleTerminalScroll}
            className="bg-[#0f1623] border border-white/10 rounded p-4 h-[510px] overflow-y-auto terminal-scroll font-mono text-xs leading-relaxed"
          >
            {logs.length === 0 ? (
              <div className="text-slate-500">
                Waiting for console output…{" "}
                <span className="text-slate-600">(start_system.py must be running)</span>
              </div>
            ) : (
              logs.map((line, i) => (
                <div key={i} className={`${getLineColor(line)} whitespace-pre-wrap break-all`}>
                  {line}
                </div>
              ))
            )}
          </div>
        </div>

        {/* Side Panel */}
        <div className="bg-[#0f1623] border border-white/10 rounded p-4 space-y-5 overflow-y-auto terminal-scroll h-[600px]">
          {/* Heartbeat */}
          <div className="border-b border-white/10 pb-4">
            <div className="text-xs text-slate-400 mb-2">[HEARTBEAT DATA]</div>
            <div className="text-xs space-y-1">
              <div className="text-red-400">❤ CPU: <span className="text-white font-bold">{heartbeat.cpu.toFixed(1)}%</span></div>
              <div className="text-cyan-400">💾 RAM: <span className="text-white font-bold">{heartbeat.ram.toFixed(1)}%</span></div>
              {heartbeat.timestamp && <div className="text-slate-600 mt-1">Last: {heartbeat.timestamp}</div>}
            </div>
          </div>

          {/* Task Queue */}
          <div className="border-b border-white/10 pb-4">
            <div className="text-xs text-slate-400 mb-2">[TASK QUEUE]</div>
            <div className="text-xs space-y-1">
              <div className="flex justify-between">
                <span className="text-slate-400">In-Flight</span>
                <span className="text-cyan-400 font-bold">{totalInFlight}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Waiting</span>
                <span className="text-yellow-400 font-bold">{totalQueued}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Master</span>
                <span className={connected ? "text-green-400" : "text-red-400"}>
                  {connected ? "8001 ✓" : "OFFLINE"}
                </span>
              </div>
            </div>
            {/* Per-agent current task */}
            {activeTasks.filter((t) => t.status === "busy").length > 0 && (
              <div className="mt-2 space-y-1">
                {activeTasks.filter((t) => t.status === "busy").map((t) => (
                  <div key={t.agentId} className="bg-cyan-900/10 border border-cyan-500/20 rounded px-2 py-1">
                    <div className="flex items-center gap-1">
                      <Loader2 size={8} className="text-cyan-400 animate-spin" />
                      <span className="text-cyan-300 text-xs truncate">{t.name}</span>
                    </div>
                    <div className="text-slate-500 text-xs ml-3">{t.capability}</div>
                    {t.currentTask && (
                      <div className="text-cyan-600 text-xs ml-3 font-mono truncate">{t.currentTask}</div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Agents */}
          <div className="border-b border-white/10 pb-4">
            <div className="text-xs text-slate-400 mb-2">[AGENTS]</div>
            <div className="space-y-2">
              {displayAgents.length === 0 && (
                <div className="text-slate-600 text-xs">No agents registered yet</div>
              )}
              {displayAgents.map((agent) => (
                <div key={agent.id || agent.name} className="text-xs">
                  <div className="flex items-center gap-1">
                    <span className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${statusDot(agent.status)}`} />
                    <span className="text-slate-200 truncate">{agent.name || agent.specialization}</span>
                  </div>
                  <div className={`ml-3 ${statusColor(agent.status)}`}>{(agent.status || "idle").toUpperCase()}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Log stats */}
          <div>
            <div className="text-xs text-slate-500 space-y-0.5">
              <div>{fetchInfo.logCount} lines received</div>
              <div className={sseStatus === "connected" ? "text-green-400" : sseStatus === "error" ? "text-red-400" : "text-yellow-400"}>
                SSE: {sseStatus.toUpperCase()}
              </div>
              {fetchInfo.last && <div>Last update: {fetchInfo.last}</div>}
              <div>Source: {fetchInfo.source}</div>
            </div>
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="mt-6 border-t border-white/10 pt-4 text-xs flex justify-between text-slate-400">
        <div className="flex items-center gap-4">
          <span>
            MASTER:{" "}
            <span className={connected ? "text-green-400" : "text-red-400"}>
              {connected ? "CONNECTED" : "OFFLINE"}
            </span>
          </span>
          <span>
            STREAM:{" "}
            <span className={sseStatus === "connected" ? "text-green-400" : sseStatus === "error" ? "text-red-400" : "text-yellow-400"}>
              {sseStatus.toUpperCase()}
            </span>
          </span>
          {heartbeat.timestamp && (
            <span className="text-pink-400 animate-pulse">● HEARTBEAT ACTIVE</span>
          )}
        </div>
        <div>SYS TIME: {new Date().toLocaleTimeString()}</div>
      </div>
    </div>
  );
};

export default AgentTerminal;
