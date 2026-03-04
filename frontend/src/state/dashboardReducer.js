const AGENTS_CONFIG = [
  {
    id: "doc",
    name: "Documentation Agent",
    color: "#9d4edd",
    description: "Handles document generation, summaries, PDFs",
  },
  {
    id: "code",
    name: "Coding Agent",
    color: "#ff1493",
    description: "Handles code generation and debugging",
  },
  {
    id: "analysis",
    name: "Analysis Agent",
    color: "#00ffff",
    description: "Handles deep analytical tasks",
  },
];

// Zero-filled initial data point
const ZERO_POINT = {
  executionTime: 0,
  successRate: 0,
  cpuUtilization: 0,
  retryCount: 0,
  queueLength: 0,
};

const createInitialAgent = (config) => ({
  ...config,
  state: "Idle",
  activeTasks: 0,
  avgResponseTime: 0,
  lastError: null,
  health: "healthy",
  history: Array(120).fill(null).map((_, i) => ({
    timestamp: Date.now() - (120 - i) * 2000,
    ...ZERO_POINT,
  })),
  failureState: null,
});

export const initialState = {
  systemStatus: "Healthy",
  masterNodeId: "MASTER-CTRL-001",
  agents: AGENTS_CONFIG.map(createInitialAgent),
  selectedMetric: "executionTime",
  visibleAgents: { doc: true, code: true, analysis: true },
};

export const dashboardReducer = (state, action) => {
  switch (action.type) {
    case "UPDATE_DATA": {
      // Fallback tick — push a zeroed data point to keep the graph scrolling
      // when real backend data is not available yet.
      const now = Date.now();
      const updatedAgents = state.agents.map((agent) => {
        // Handle failure simulation state
        if (agent.failureState) {
          const elapsed = now - agent.failureState.startTime;
          const recoveryTime = 8000;

          if (elapsed < recoveryTime) {
            const newHistory = [...agent.history.slice(1), { timestamp: now, ...ZERO_POINT }];
            return {
              ...agent,
              history: newHistory,
              state: "Failed",
              health: "critical",
              lastError: "Task execution timeout",
            };
          } else {
            const newHistory = [...agent.history.slice(1), { timestamp: now, ...ZERO_POINT }];
            return {
              ...agent,
              history: newHistory,
              state: "Recovering",
              health: "warning",
              lastError: "Recovering from failure...",
              failureState: null,
            };
          }
        }

        // Normal — just append a zeroed point (no fake data)
        const lastPoint = agent.history[agent.history.length - 1] || ZERO_POINT;
        const newHistory = [...agent.history.slice(1), { timestamp: now, ...lastPoint, timestamp: now }];

        return {
          ...agent,
          history: newHistory,
        };
      });

      const hasFailures = updatedAgents.some((a) => a.health === "critical");
      const hasWarnings = updatedAgents.some((a) => a.health === "warning");
      let systemStatus = "Healthy";
      if (hasFailures) systemStatus = "Failover Active";
      else if (hasWarnings) systemStatus = "Degraded";

      return {
        ...state,
        agents: updatedAgents,
        systemStatus,
      };
    }

    case "UPDATE_DATA_FROM_REAL": {
      // Update agents with real metrics from backend
      const realAgents = action.payload || [];
      const now = Date.now();

      const updatedAgents = state.agents.map((agent) => {
        // Match by id — backend returns "code"/"doc"/"analysis"
        const realData = realAgents.find(
          (a) =>
            a.id === agent.id ||
            (a.specialization || "").toLowerCase().includes(agent.id.toLowerCase()) ||
            (agent.id === "doc" && (a.specialization || "").toLowerCase().includes("doc")) ||
            (agent.id === "code" && (a.specialization || "").toLowerCase().includes("cod"))
        );

        if (!realData) return agent;

        // Create data point from real metrics
        // executionTime = 0 when idle (graph shows real-time activity only)
        const isActive = (realData.activeTasks || 0) > 0;
        const dataPoint = {
          timestamp: now,
          executionTime: isActive ? (realData.avgResponseTime || 0) : 0,
          successRate: realData.successRate || 0,
          cpuUtilization: realData.cpuUtilization || 0,
          retryCount: 0,
          queueLength: realData.activeTasks || 0,
        };

        const newHistory = [...agent.history.slice(1), dataPoint];

        return {
          ...agent,
          history: newHistory,
          state: realData.state || "Idle",
          activeTasks: realData.activeTasks ?? 0,
          avgResponseTime: realData.avgResponseTime || 0,
          health: realData.health || "healthy",
          lastError: null,
          description: realData.description || agent.description,
        };
      });

      const hasFailures = updatedAgents.some((a) => a.health === "critical");
      const hasWarnings = updatedAgents.some((a) => a.health === "warning");
      let systemStatus = "Healthy";
      if (hasFailures) systemStatus = "Failover Active";
      else if (hasWarnings) systemStatus = "Degraded";

      return {
        ...state,
        agents: updatedAgents,
        systemStatus,
      };
    }

    case "SIMULATE_FAILURE": {
      // Pick a random agent to fail
      const healthyAgents = state.agents.filter((a) => !a.failureState);
      if (healthyAgents.length === 0) return state;

      const targetAgent = healthyAgents[Math.floor(Math.random() * healthyAgents.length)];
      const updatedAgents = state.agents.map((agent) =>
        agent.id === targetAgent.id
          ? {
            ...agent,
            failureState: { startTime: Date.now() },
            state: "Failed",
            health: "critical",
            lastError: "Simulated failure initiated",
          }
          : agent
      );

      return {
        ...state,
        agents: updatedAgents,
        systemStatus: "Failover Active",
      };
    }

    case "SET_METRIC":
      return {
        ...state,
        selectedMetric: action.payload,
      };

    case "TOGGLE_AGENT": {
      return {
        ...state,
        visibleAgents: {
          ...state.visibleAgents,
          [action.payload]: !state.visibleAgents[action.payload],
        },
      };
    }

    default:
      return state;
  }
};