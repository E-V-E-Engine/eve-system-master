import { generateDataPoint } from "../utils/dataGenerator";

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

const createInitialAgent = (config) => ({
  ...config,
  state: "Idle",
  activeTasks: 0,
  avgResponseTime: 0,
  lastError: null,
  health: "healthy",
  history: Array(120).fill(null).map((_, i) => ({
    timestamp: Date.now() - (120 - i) * 500,
    executionTime: 50 + Math.random() * 50,
    successRate: 95 + Math.random() * 5,
    cpuUtilization: 20 + Math.random() * 30,
    retryCount: 0,
    queueLength: Math.floor(Math.random() * 3),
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
      const now = Date.now();
      const updatedAgents = state.agents.map((agent) => {
        // Handle failure state
        if (agent.failureState) {
          const elapsed = now - agent.failureState.startTime;
          const recoveryTime = 8000; // 8 seconds recovery

          if (elapsed < recoveryTime) {
            // Still in failure mode
            const dataPoint = generateDataPoint(agent, true);
            const newHistory = [...agent.history.slice(1), { timestamp: now, ...dataPoint }];
            return {
              ...agent,
              history: newHistory,
              state: "Failed",
              health: "critical",
              lastError: "Task execution timeout",
            };
          } else {
            // Recovery phase
            const dataPoint = generateDataPoint(agent, false);
            const newHistory = [...agent.history.slice(1), { timestamp: now, ...dataPoint }];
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

        // Normal operation
        const dataPoint = generateDataPoint(agent, false);
        const newHistory = [...agent.history.slice(1), { timestamp: now, ...dataPoint }];

        // Calculate metrics from recent history
        const recentData = newHistory.slice(-20);
        const avgResponseTime = Math.round(
          recentData.reduce((sum, d) => sum + d.executionTime, 0) / recentData.length
        );
        const activeTasks = recentData[recentData.length - 1].queueLength;

        // Determine state based on activity
        let agentState = "Idle";
        if (dataPoint.queueLength > 3) {
          agentState = "Executing";
        } else if (dataPoint.queueLength > 0) {
          agentState = "Idle";
        }

        return {
          ...agent,
          history: newHistory,
          state: agentState,
          activeTasks,
          avgResponseTime,
          health: "healthy",
          lastError: null,
        };
      });

      // Determine system status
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
        // Match by id (backend now returns "code"/"doc"/"analysis" to match state ids)
        // Fall back to specialization/name substring matching
        const realData = realAgents.find(
          (a) =>
            a.id === agent.id ||
            (a.specialization || "").toLowerCase().includes(agent.id.toLowerCase()) ||
            (agent.id === "doc" && (a.specialization || "").toLowerCase().includes("doc")) ||
            (agent.id === "code" && (a.specialization || "").toLowerCase().includes("cod"))
        );
        
        if (!realData) return agent;
        
        // Create data point from real metrics
        const dataPoint = {
          timestamp: now,
          executionTime: realData.avgResponseTime > 0 ? realData.avgResponseTime : (agent.history.slice(-1)[0]?.executionTime || 50),
          successRate: realData.successRate || 95,
          cpuUtilization: realData.cpuUtilization || 20,
          retryCount: 0,
          queueLength: realData.activeTasks || 0,
        };
        
        const newHistory = [...agent.history.slice(1), dataPoint];

        // Use real avgResponseTime when available; otherwise derive from recent history
        const computedAvgRt = realData.avgResponseTime > 0
          ? realData.avgResponseTime
          : Math.round(newHistory.slice(-20).reduce((s, d) => s + d.executionTime, 0) / Math.min(newHistory.length, 20));
        
        return {
          ...agent,
          history: newHistory,
          state: realData.state || "Idle",
          activeTasks: realData.activeTasks ?? 0,
          avgResponseTime: computedAvgRt,
          health: realData.health || "healthy",
          lastError: null,
          description: realData.description || agent.description,
        };
      });

      // Determine system status from real data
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