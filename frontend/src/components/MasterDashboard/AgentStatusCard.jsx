import React from "react";
import { Server, CheckCircle, AlertTriangle } from "lucide-react";

const AgentStatusCard = ({ agent }) => {
  const getHealthColor = () => {
    if (agent.health === "healthy") return "#00ff9d";
    if (agent.health === "warning") return "#f59e0b";
    if (agent.health === "offline") return "#64748b";
    return "#ff003c";
  };

  const getStateIcon = () => {
    if (agent.state === "Failed") {
      return <AlertTriangle className="w-4 h-4" />;
    }
    if (agent.state === "Executing") {
      return <CheckCircle className="w-4 h-4" />;
    }
    return <CheckCircle className="w-4 h-4" />;
  };

  const getStateColor = () => {
    if (agent.state === "Failed") {
      return "text-red-500";
    }
    if (agent.state === "Executing") {
      return "text-cyan-400";
    }
    if (agent.state === "Recovering") {
      return "text-yellow-500";
    }
    return "text-slate-400";
  };

  const stateColorClass = getStateColor();
  const healthColor = getHealthColor();
  const stateIcon = getStateIcon();

  return (
    <div
      className="relative overflow-hidden rounded-sm border border-white/5 bg-[#111a2d] hover:border-cyan-500/50 transition-colors duration-300"
      data-testid={`agent-card-${agent.id}`}
    >
      <div
        className="absolute top-0 left-0 w-full h-1"
        style={{ backgroundColor: healthColor }}
      />

      <div className="p-4 pt-5">
        <div className="flex items-start justify-between mb-4">
          <div className="flex items-center gap-2">
            <Server className="w-5 h-5" style={{ color: agent.color }} />
            <h3 className="text-sm font-medium tracking-wider uppercase" style={{ color: agent.color }}>
              {agent.name}
            </h3>
          </div>
          <div className={`flex items-center gap-1 ${stateColorClass}`}>
            {stateIcon}
            <span className="text-xs font-bold uppercase">{agent.state}</span>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-y-4 gap-x-2 mb-4">
          <div>
            <div className="text-[10px] text-slate-400 uppercase tracking-wider mb-1">Active Tasks</div>
            <div className="text-xl font-bold text-white">{agent.activeTasks || 0}</div>
          </div>
          <div>
            <div className="text-[10px] text-slate-400 uppercase tracking-wider mb-1">Avg Response</div>
            <div className="text-xl font-bold text-white">
              {agent.avgResponseTime && agent.avgResponseTime > 0 ? `${agent.avgResponseTime.toFixed(0)}ms` : "—"}
            </div>
          </div>
        </div>

        <p className="text-xs text-slate-400 mb-3 border-t border-white/5 pt-3">
          {agent.description}
        </p>

        {agent.lastError && (
          <div className="bg-red-500/10 border border-red-500/30 rounded-sm p-2">
            <div className="flex items-start gap-2">
              <AlertTriangle className="w-3 h-3 text-red-500 mt-0.5 flex-shrink-0" />
              <div>
                <div className="text-xs font-bold text-red-400 uppercase mb-1">Error</div>
                <div className="text-xs text-red-300 font-mono">{agent.lastError}</div>
              </div>
            </div>
          </div>
        )}

        {!agent.lastError && (
          <div className="flex items-center justify-between text-xs">
            <span className="text-slate-500 uppercase tracking-wider">Health</span>
            <span className="font-bold uppercase" style={{ color: healthColor }}>
              {agent.health}
            </span>
          </div>
        )}
      </div>
    </div>
  );
};

export default AgentStatusCard;