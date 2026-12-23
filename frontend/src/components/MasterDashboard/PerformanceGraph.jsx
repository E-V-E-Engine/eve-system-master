import React from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import { METRICS } from "../../utils/dataGenerator";

const CustomTooltip = ({ active, payload, agents, metricConfig }) => {
  if (active && payload && payload.length) {
    return (
      <div className="bg-[#0b1220] border border-[#00f0ff] p-3 rounded-sm">
        <p className="text-xs text-slate-400 mb-2">
          {new Date(payload[0].payload.timestamp).toLocaleTimeString()}
        </p>
        {payload.map((entry) => (
          <p key={entry.name} className="text-xs font-mono" style={{ color: entry.color }}>
            {agents.find((a) => a.id === entry.name)?.name}: {entry.value.toFixed(1)}
            {metricConfig.unit}
          </p>
        ))}
      </div>
    );
  }
  return null;
};

const PerformanceGraph = ({ agents, selectedMetric, visibleAgents, onMetricChange, onToggleAgent }) => {
  const metricConfig = METRICS[selectedMetric];

  const chartData = agents[0].history.map((_, index) => {
    const dataPoint = { timestamp: agents[0].history[index].timestamp };
    agents.forEach((agent) => {
      dataPoint[agent.id] = agents.find((a) => a.id === agent.id).history[index][selectedMetric];
    });
    return dataPoint;
  });

  return (
    <div className="relative rounded-sm border border-white/5 bg-[#0f1623] p-4">
      <div className="flex flex-wrap items-center justify-between mb-4 gap-4">
        <div>
          <h2 className="text-lg font-semibold tracking-widest uppercase text-cyan-400 glow-text">
            Real-Time Performance
          </h2>
          <p className="text-xs text-slate-400 mt-1">Rolling 60-second window • 500ms refresh</p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs text-slate-400 uppercase tracking-wider">Metric:</span>
          <select
            value={selectedMetric}
            onChange={(e) => onMetricChange(e.target.value)}
            className="w-[220px] bg-[#111a2d] border border-white/10 text-slate-300 text-xs px-3 py-2 rounded-sm focus:outline-none focus:border-cyan-500 transition-colors cursor-pointer"
          >
            {Object.entries(METRICS).map(([key, config]) => (
              <option key={key} value={key} className="bg-[#111a2d] text-slate-300">
                {config.label} ({config.unit || "count"})
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="h-[400px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
            <XAxis
              dataKey="timestamp"
              tickFormatter={(ts) => new Date(ts).toLocaleTimeString()}
              stroke="#64748b"
              tick={{ fill: "#64748b", fontSize: 10 }}
              tickLine={false}
            />
            <YAxis
              stroke="#64748b"
              tick={{ fill: "#64748b", fontSize: 10 }}
              tickLine={false}
              label={{
                value: metricConfig.label + " (" + metricConfig.unit + ")",
                angle: -90,
                position: "insideLeft",
                style: { fill: "#64748b", fontSize: 11 },
              }}
            />
            <Tooltip content={<CustomTooltip agents={agents} metricConfig={metricConfig} />} />
            <Legend
              wrapperStyle={{ paddingTop: "20px", display: "flex", flexWrap: "wrap", gap: "16px", justifyContent: "flex-start" }}
              onClick={(e) => onToggleAgent(e.dataKey)}
              iconType="line"
              formatter={(value) => {
                const agent = agents.find((a) => a.id === value);
                return (
                  <span
                    className="text-xs cursor-pointer hover:opacity-80 transition-opacity"
                    style={{
                      opacity: visibleAgents[value] ? 1 : 0.4,
                      textDecoration: visibleAgents[value] ? "none" : "line-through",
                    }}
                  >
                    {agent ? agent.name : value}
                  </span>
                );
              }}
            />
            {agents.map((agent) => (
              <Line
                key={agent.id}
                type="monotone"
                dataKey={agent.id}
                stroke={agent.color}
                strokeWidth={2}
                dot={false}
                isAnimationActive={true}
                animationDuration={300}
                hide={!visibleAgents[agent.id]}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>

      <p className="text-xs text-slate-500 text-center mt-2">
        Click on agent names in the legend to toggle visibility
      </p>
    </div>
  );
};

export default PerformanceGraph;
