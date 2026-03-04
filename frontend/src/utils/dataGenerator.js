// Generate realistic data points for agents
export const generateDataPoint = (agent, isFailure = false) => {
  const baseMetrics = {
    executionTime: 50,
    successRate: 98,
    cpuUtilization: 30,
    retryCount: 0,
    queueLength: 2,
  };

  if (isFailure) {
    // Failure mode: higher execution time, lower success rate, more retries
    return {
      executionTime: 200 + Math.random() * 300,
      successRate: 30 + Math.random() * 40,
      cpuUtilization: 70 + Math.random() * 25,
      retryCount: Math.floor(3 + Math.random() * 5),
      queueLength: Math.floor(8 + Math.random() * 7),
    };
  }

  // Normal operation with some variance and occasional spikes
  const spike = Math.random() < 0.05; // 5% chance of spike

  return {
    executionTime: spike
      ? baseMetrics.executionTime + 100 + Math.random() * 100
      : baseMetrics.executionTime + (Math.random() - 0.5) * 40,
    successRate: Math.min(100, baseMetrics.successRate + (Math.random() - 0.3) * 5),
    cpuUtilization: spike
      ? baseMetrics.cpuUtilization + 30 + Math.random() * 20
      : baseMetrics.cpuUtilization + (Math.random() - 0.5) * 30,
    retryCount: Math.random() < 0.1 ? Math.floor(Math.random() * 2) : 0,
    queueLength: spike
      ? Math.floor(5 + Math.random() * 5)
      : Math.floor(Math.random() * 4),
  };
};

// Metric configuration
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