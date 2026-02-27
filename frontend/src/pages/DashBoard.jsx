import React, { useEffect, useReducer, useRef, useState } from "react";
import MasterHeader from "../components/MasterDashboard/MasterHeader.jsx";
import PerformanceGraph from "../components/MasterDashboard/PerformanceGraph";
import AgentStatusCard from "../components/MasterDashboard/AgentStatusCard";
import SimulationControls from "../components/MasterDashboard/SimulationControls";
import { dashboardReducer, initialState } from "../state/dashboardReducer";

const Dashboard = () => {
  const [state, dispatch] = useReducer(dashboardReducer, initialState);
  const [realAgents, setRealAgents] = useState([]);
  const intervalRef = useRef(null);

  // Fetch real agent metrics from backend
  const fetchRealMetrics = async () => {
    try {
      const response = await fetch("http://localhost:8000/api/logs/agents-metrics");
      if (response.ok) {
        const data = await response.json();
        if (data.agents && data.agents.length > 0) {
          setRealAgents(data.agents);
        }
      }
    } catch (error) {
      console.error("Failed to fetch real agent metrics:", error);
    }
  };

  useEffect(() => {
    // Fetch real metrics immediately
    fetchRealMetrics();
    
    // Fetch every 2 seconds
    const metricsInterval = setInterval(fetchRealMetrics, 2000);
    
    return () => clearInterval(metricsInterval);
  }, []);

  // Main simulation loop - runs every 500ms
  useEffect(() => {
    intervalRef.current = setInterval(() => {
      // Use real metrics if available, otherwise use simulated
      if (realAgents.length > 0) {
        dispatch({ type: "UPDATE_DATA_FROM_REAL", payload: realAgents });
      } else {
        dispatch({ type: "UPDATE_DATA" });
      }
    }, 500);

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
      }
    };
  }, [realAgents]);

  const handleSimulateFailure = () => {
    dispatch({ type: "SIMULATE_FAILURE" });
  };

  return (
    <div className="relative min-h-screen pb-20 bg-[#0b1220] text-white pt-40">
      
      {/* Scanline overlay */}
      <div className="scanlines" />

      {/* Master Header */}
      <MasterHeader
        systemStatus={state.systemStatus}
        masterNodeId={state.masterNodeId}
        agents={state.agents}
      />

      {/* Main Content */}
      <div className="max-w-[1600px] mx-auto p-4 md:p-6 space-y-6">

        {/* Performance Graph */}
        <div className="fade-in">
          <PerformanceGraph
            agents={state.agents}
            selectedMetric={state.selectedMetric}
            visibleAgents={state.visibleAgents}
            onMetricChange={(metric) =>
              dispatch({ type: "SET_METRIC", payload: metric })
            }
            onToggleAgent={(agentId) =>
              dispatch({ type: "TOGGLE_AGENT", payload: agentId })
            }
          />
        </div>

        {/* Agent Status Cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 md:gap-6 fade-in">
          {state.agents.map((agent) => (
            <AgentStatusCard key={agent.id} agent={agent} />
          ))}
        </div>
      </div>

      {/* Simulation Controls */}
      <SimulationControls onSimulateFailure={handleSimulateFailure} />
    </div>
  );
};

export default Dashboard;