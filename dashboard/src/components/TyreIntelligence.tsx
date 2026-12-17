"use client";

import { useState } from "react";
import { Fuel, Timer, Lightbulb, Search, MousePointer2, Activity, ShieldCheck } from "lucide-react";
import type { TyreIntelligenceData } from "../utils/fileReader";

interface TyreIntelligenceProps {
  data: TyreIntelligenceData;
}

export function TyreIntelligence({ data }: TyreIntelligenceProps) {
  const [activeDriver, setActiveDriver] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const totalLaps = data.total_laps || 57; // Dynamic total laps or fallback

  // Flexible search: match driver code, full name, or team
  const filteredDrivers = data.drivers.filter(d => {
    const s = search.toLowerCase();
    return (
      d.driver.toLowerCase().includes(s) || 
      (d.fullName || '').toLowerCase().includes(s) ||
      d.team.toLowerCase().includes(s)
    );
  });

  return (
    <div className="w-full space-y-6">
      {/* Header Stats */}
      <div className="grid grid-cols-2 gap-4">
        <div className="rounded-lg bg-black/30 border border-white/5 p-4 flex items-center gap-3 shadow-inner">
          <div className="p-2 bg-yellow-500/10 rounded-lg border border-yellow-500/20">
            <Fuel size={18} className="text-yellow-500" />
          </div>
          <div>
            <p className="text-xs md:text-sm uppercase tracking-widest text-gray-500">Winning Strategy</p>
            <p className="text-sm font-bold text-white">{data.winning_strategy}</p>
          </div>
        </div>
        <div className="rounded-lg bg-black/30 border border-white/5 p-4 flex items-center gap-3 shadow-inner">
          <div className="p-2 bg-blue-500/10 rounded-lg border border-blue-500/20">
            <Timer size={18} className="text-blue-500" />
          </div>
          <div>
            <p className="text-xs md:text-sm uppercase tracking-widest text-gray-500">Avg Pit Stop</p>
            <p className="text-sm font-bold text-white">{data.avg_pit_stop}</p>
          </div>
        </div>
      </div>

      {/* Stochastic Monte Carlo Strategy Distribution (CRN + FIA Art. 30.5) */}
      {data.monte_carlo && data.monte_carlo.options.length > 0 && (
        <div className="rounded-xl bg-black/35 border border-white/10 p-4 space-y-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Activity size={15} className="text-f1red" aria-hidden="true" />
              <span className="text-xs font-bold uppercase tracking-wider text-white">
                Stochastic Strategy Distribution
              </span>
              <span className="text-[11px] font-mono text-gray-400">
                ({data.monte_carlo.n_simulations} paired CRN runs)
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono">
              <span className="px-2 py-0.5 rounded bg-amber-500/10 border border-amber-500/30 text-amber-300">
                SC pit save: −{data.monte_carlo.sc_pit_savings_s.toFixed(1)}s
              </span>
              <span className="px-2 py-0.5 rounded bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 inline-flex items-center gap-1">
                <ShieldCheck size={11} aria-hidden="true" />
                FIA Art. 30.5 enforced
              </span>
            </div>
          </div>

          <div className="space-y-2.5">
            {data.monte_carlo.options.slice(0, 4).map((opt, idx) => {
              const isBest = idx === 0;
              const barPct = Math.max(4, Math.min(100, opt.win_probability_pct));
              const [ciLo, ciHi] = opt.ci95_vs_best_s;
              return (
                <div key={opt.strategy_id} className="space-y-1">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="flex items-center gap-2">
                      <span
                        className={`font-semibold ${
                          isBest ? "text-white" : "text-gray-300"
                        }`}
                      >
                        {opt.label}
                      </span>
                      {isBest && (
                        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-f1red/20 text-red-300 border border-f1red/40">
                          Optimal
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-3 font-mono text-[11px]">
                      <span className="text-gray-400">
                        {isBest
                          ? "Baseline (0.0s)"
                          : `+${opt.delta_vs_best_s.toFixed(1)}s [${ciLo >= 0 ? "+" : ""}${ciLo.toFixed(1)}, ${ciHi >= 0 ? "+" : ""}${ciHi.toFixed(1)}]`}
                      </span>
                      <span
                        className={`font-bold w-12 text-right ${
                          isBest ? "text-emerald-400" : "text-gray-300"
                        }`}
                      >
                        {opt.win_probability_pct.toFixed(1)}%
                      </span>
                    </div>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-white/5 overflow-hidden">
                    <div
                      className={`h-full rounded-full ${
                        isBest ? "bg-emerald-500" : "bg-sky-500/60"
                      }`}
                      style={{ width: `${barPct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>

          <div className="pt-1 border-t border-white/5 flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-gray-400">
            <span>
              Pit loss: Green {data.monte_carlo.pit_loss_green_s.toFixed(1)}s · VSC{" "}
              {data.monte_carlo.pit_loss_vsc_s.toFixed(1)}s · SC{" "}
              {data.monte_carlo.pit_loss_sc_s.toFixed(1)}s
            </span>
            <span>
              Regimes: Dry {(data.monte_carlo.regime_distribution_pct.dry_green ?? 0).toFixed(0)}% · SC{" "}
              {(data.monte_carlo.regime_distribution_pct.safety_car ?? 0).toFixed(0)}% · Wet{" "}
              {(data.monte_carlo.regime_distribution_pct.wet_mixed ?? 0).toFixed(0)}%
            </span>
          </div>
        </div>
      )}

      {/* Driver List with Search */}
      <div className="space-y-4">
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center gap-2 text-xs md:text-sm text-gray-400">
            <MousePointer2 size={14} className="text-f1red" />
            <span>Click to highlight</span>
          </div>
          <div className="relative group">
            <Search size={12} className="absolute left-2 top-1/2 -translate-y-1/2 text-gray-500 group-focus-within:text-f1red transition-colors" />
            <input 
              type="text" 
              placeholder="Search Lando, Norris, etc..." 
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="bg-black/40 border border-white/10 rounded-md py-1.5 pl-7 pr-3 text-xs md:text-sm text-white placeholder:text-gray-600 focus:outline-none focus:border-f1red transition-all w-40 md:w-56"
            />
          </div>
        </div>

        <div className="max-h-[420px] overflow-y-auto pr-2 custom-scrollbar space-y-5">
          {filteredDrivers.map((driver) => {
            const isHighlighted = activeDriver === driver.driver;
            const isDimmed = activeDriver && activeDriver !== driver.driver;

            return (
              <div 
                key={driver.driver} 
                onClick={() => setActiveDriver(activeDriver === driver.driver ? null : driver.driver)}
                className={`space-y-2 cursor-pointer transition-all duration-300 ${
                  isHighlighted ? "scale-[1.01]" : ""
                } ${isDimmed ? "opacity-30 blur-[0.3px]" : "opacity-100"}`}
              >
                <div className="flex justify-between items-center px-1">
                  <div className="flex items-baseline gap-2">
                    <span className={`text-sm md:text-base font-black font-mono ${isHighlighted ? "text-f1red" : "text-gray-200"}`}>
                      {driver.driver}
                    </span>
                    <span className="text-[10px] md:text-xs text-gray-500 uppercase font-bold tracking-tighter">
                      {driver.team}
                    </span>
                  </div>
                  
                  <div className="flex gap-1.5">
                    {driver.stints.map((s, idx) => (
                      <div key={idx} className="flex items-center gap-1 bg-white/5 px-1.5 py-0.5 rounded border border-white/5">
                        <div className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: s.color }} />
                        <span className="text-[10px] md:text-xs font-bold text-gray-300">{s.compound[0]}</span>
                        <span className="text-[10px] md:text-xs font-medium text-gray-500">{s.laps}</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className={`h-3 w-full bg-white/5 rounded-sm overflow-hidden flex border border-white/5 transition-all ${
                  isHighlighted ? "ring-1 ring-white/20 shadow-lg" : ""
                }`}>
                  {driver.stints.map((stint, idx) => {
                    const width = (stint.laps / totalLaps) * 100;
                    return (
                      <div
                        key={idx}
                        style={{ 
                          width: `${width}%`, 
                          backgroundColor: stint.color,
                          backgroundImage: `linear-gradient(to bottom, rgba(255,255,255,0.1), transparent)`
                        }}
                        className="h-full border-r border-black/30 last:border-0 relative group/stint"
                      >
                        <div className="absolute inset-0 bg-white/0 group-hover/stint:bg-white/10 transition-colors" />
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })}
          {filteredDrivers.length === 0 && (
            <div className="py-8 text-center">
              <p className="text-xs text-gray-500 italic">No drivers matching "{search}"</p>
            </div>
          )}
        </div>
      </div>

      {/* Strategic Insight */}
      <div className="rounded-xl bg-blue-500/5 border border-blue-500/10 p-5 relative overflow-hidden transition-all hover:bg-blue-500/10 group">
        <div className="absolute top-0 right-0 p-4 opacity-5 group-hover:opacity-10 transition-opacity">
           <Lightbulb size={64} className="text-blue-400" />
        </div>
        <div className="flex items-start gap-3 relative z-10">
          <Lightbulb size={20} className="text-blue-400 flex-shrink-0 mt-0.5" />
          <div>
            <p className="text-xs font-bold uppercase tracking-widest text-blue-400 mb-2">Strategy Intelligence Report</p>
            <p className="text-sm text-gray-300 leading-relaxed italic">
              "{data.proven_strategy_insight}"
            </p>
          </div>
        </div>
      </div>

      <style jsx>{`
        .custom-scrollbar::-webkit-scrollbar {
          width: 4px;
        }
        .custom-scrollbar::-webkit-scrollbar-track {
          background: rgba(255, 255, 255, 0.02);
          border-radius: 10px;
        }
        .custom-scrollbar::-webkit-scrollbar-thumb {
          background: rgba(255, 255, 255, 0.1);
          border-radius: 10px;
        }
        .custom-scrollbar::-webkit-scrollbar-thumb:hover {
          background: rgba(225, 6, 0, 0.5);
        }
      `}</style>
    </div>
  );
}
