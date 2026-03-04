import React, { useEffect, useState } from "react";
import { Activity } from "lucide-react";

const MasterHeader = ({ systemStatus, masterNodeId, agents = [] }) => {
  const [throughput, setThroughput] = useState(0);
  const [latency, setLatency] = useState(0);
  const [heartbeat, setHeartbeat] = useState(new Date());

  useEffect(() => {
    // Fetch real metrics from agents
    const fetchMetrics = async () => {
      try {
        const response = await fetch("http://localhost:8000/api/logs/agents-metrics");
        if (response.ok) {
          const data = await response.json();
          
          if (data.agents && data.agents.length > 0) {
            // Calculate real throughput and latency from agents
            const totalTasks = data.agents.reduce((sum, agent) => sum + (agent.activeTasks || 0), 0);
            const avgLatency = data.agents.reduce((sum, agent) => sum + (agent.avgResponseTime || 0), 0) / data.agents.length;
            
            setThroughput(totalTasks);
            setLatency(Math.round(avgLatency));
          }
        }
      } catch (error) {
        console.error("Failed to fetch real metrics:", error);
      }
      
      setHeartbeat(new Date());
    };

    // Fetch initial metrics
    fetchMetrics();
    
    // Update every second
    const interval = setInterval(fetchMetrics, 1000);
    
    return () => clearInterval(interval);
  }, [agents]);

  const getStatusColor = () => {
    if (systemStatus === "Healthy") return "text-[#00ff9d]";
    if (systemStatus === "Degraded") return "text-[#f59e0b]";
    return "text-[#ff003c]";
  };

  return (
    <header className="flex flex-wrap items-center justify-between border-b border-white/10 bg-[#0b1220]/80 backdrop-blur-md p-4 sticky top-0 z-50">
      {/* Left: Title */}
      <div className="flex items-center gap-3">
        <Activity className="w-6 h-6 text-[#00f0ff] pulse-glow" />
        <h1 className="text-xl font-bold tracking-tighter text-transparent bg-clip-text bg-gradient-to-r from-cyan-400 to-blue-600">
          E.V.E. MASTER CONTROLLER
        </h1>
      </div>

      {/* Right: Stats */}
      <div className="flex flex-wrap items-center gap-6 mt-3 md:mt-0">
        {/* System Status */}
        <div className="flex flex-col items-end" data-testid="system-status">
          <div className="text-xs text-slate-400 uppercase tracking-wider">Status</div>
          <div className={`text-sm font-bold uppercase ${getStatusColor()} glow-text`}>
            {systemStatus}
          </div>
        </div>

        {/* Master Node */}
        <div className="flex flex-col items-end">
          <div className="text-xs text-slate-400 uppercase tracking-wider">Node</div>
          <div className="text-sm font-mono text-[#00f0ff]">{masterNodeId}</div>
        </div>

        {/* Throughput */}
        <div className="flex flex-col items-end">
          <div className="text-xs text-slate-400 uppercase tracking-wider">Throughput</div>
          <div className="text-sm font-bold text-white">{throughput} <span className="text-xs text-slate-400">tasks/min</span></div>
        </div>

        {/* Latency */}
        <div className="flex flex-col items-end">
          <div className="text-xs text-slate-400 uppercase tracking-wider">Latency</div>
          <div className="text-sm font-bold text-white">{latency} <span className="text-xs text-slate-400">ms</span></div>
        </div>

        {/* Heartbeat */}
        <div className="flex flex-col items-end">
          <div className="text-xs text-slate-400 uppercase tracking-wider">Heartbeat</div>
          <div className="text-xs font-mono text-slate-400">
            {heartbeat.toLocaleTimeString()}
          </div>
        </div>
      </div>
    </header>
  );
};

export default MasterHeader;
