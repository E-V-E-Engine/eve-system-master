// Metric configuration — used by PerformanceGraph for labels/units
export const METRICS = {
  executionTime: {
    label: "Execution Time",
    unit: "ms",
    key: "executionTime",
  },
  successRate: {
    label: "Success Rate",
    unit: "%",
    key: "successRate",
  },
  cpuUtilization: {
    label: "CPU Utilization",
    unit: "%",
    key: "cpuUtilization",
  },
  retryCount: {
    label: "Retry Count",
    unit: "",
    key: "retryCount",
  },
  queueLength: {
    label: "Queue Length",
    unit: "",
    key: "queueLength",
  },
};