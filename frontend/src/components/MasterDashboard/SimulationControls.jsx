import React from "react";
import { Zap } from "lucide-react";

const SimulationControls = ({ onSimulateFailure }) => {
  return (
    <div className="flex items-center justify-center gap-4 p-4 border-t border-white/5 bg-[#0b1220]/90 backdrop-blur-md fixed bottom-0 left-0 w-full z-40">
      <button
        data-testid="simulate-failure-button"
        onClick={onSimulateFailure}
        className="bg-red-500/10 text-red-500 border border-red-500/50 hover:bg-red-500/20 hover:text-red-400 transition-all uppercase text-xs font-bold tracking-wider px-6 py-3 rounded-sm flex items-center gap-2 hover:shadow-[0_0_15px_rgba(255,0,60,0.3)]"
      >
        <Zap className="w-4 h-4" />
        Simulate Failure
      </button>
      <div className="text-xs text-slate-500">
        Triggers random agent failure with 8-second recovery
      </div>
    </div>
  );
};

export default SimulationControls;
