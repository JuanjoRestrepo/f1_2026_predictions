"use client";

import { Target, TrendingUp } from "lucide-react";
import type { ModelAccuracyHistoryData } from "../utils/fileReader";

interface ModelAccuracyChartProps {
  data: ModelAccuracyHistoryData;
}

export function ModelAccuracyChart({ data }: ModelAccuracyChartProps) {
  const rounds = data.rounds ?? [];
  if (rounds.length === 0) return null;

  const SVG_W = 860;
  const SVG_H = 220;
  const M = { top: 18, right: 20, bottom: 32, left: 44 };
  const plotW = SVG_W - M.left - M.right;
  const plotH = SVG_H - M.top - M.bottom;

  const maxRound = Math.max(...rounds.map((r) => r.round), 1);
  const minRound = Math.min(...rounds.map((r) => r.round), 1);
  const span = Math.max(maxRound - minRound, 1);

  const xScale = (roundNum: number) =>
    rounds.length === 1 ? plotW / 2 : ((roundNum - minRound) / span) * plotW;
  const yPct = (pct: number) => plotH - (Math.max(0, Math.min(100, pct)) / 100) * plotH;

  const podiumPath = rounds
    .map((r, i) => `${i === 0 ? "M" : "L"}${xScale(r.round).toFixed(1)},${yPct(r.podium_accuracy_pct).toFixed(1)}`)
    .join(" ");

  const rhoPath = rounds
    .map((r, i) => {
      // Map Spearman rho [-1, 1] -> [0, 100]% for unified overlay.
      const rhoPct = ((r.spearman_rho + 1) / 2) * 100;
      return `${i === 0 ? "M" : "L"}${xScale(r.round).toFixed(1)},${yPct(rhoPct).toFixed(1)}`;
    })
    .join(" ");

  return (
    <div className="rounded-xl bg-f1dark border border-gray-800 p-6 shadow-xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-emerald-500/10 border border-emerald-500/20">
            <Target size={20} className="text-emerald-400" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-white tracking-tight">
              Model Calibration &amp; Accuracy Trend ({data.year})
            </h3>
            <p className="text-xs text-gray-500">
              Post-race evaluation across {data.summary.rounds_evaluated ?? rounds.length} completed rounds
            </p>
          </div>
        </div>

        <div className="flex flex-wrap gap-3 text-xs font-mono">
          <div className="px-3 py-1.5 rounded-lg bg-black/40 border border-white/5">
            <span className="text-gray-500 mr-2">Avg Spearman ρ:</span>
            <span className="text-cyan-400 font-bold">
              {(data.summary.avg_spearman_rho ?? 0).toFixed(2)}
            </span>
          </div>
          <div className="px-3 py-1.5 rounded-lg bg-black/40 border border-white/5">
            <span className="text-gray-500 mr-2">Avg Podium:</span>
            <span className="text-emerald-400 font-bold">
              {(data.summary.avg_podium_accuracy_pct ?? 0).toFixed(1)}%
            </span>
          </div>
          <div className="px-3 py-1.5 rounded-lg bg-black/40 border border-white/5">
            <span className="text-gray-500 mr-2">Winner Hit:</span>
            <span className="text-yellow-400 font-bold">
              {(data.summary.winner_hit_rate_pct ?? 0).toFixed(1)}%
            </span>
          </div>
        </div>
      </div>

      <div className="rounded-lg bg-black/40 border border-white/5 p-3 overflow-x-auto">
        <svg viewBox={`0 0 ${SVG_W} ${SVG_H}`} className="w-full" style={{ minWidth: 460 }}>
          <g transform={`translate(${M.left},${M.top})`}>
            {[0, 25, 50, 75, 100].map((v) => (
              <g key={v}>
                <line
                  x1={0}
                  x2={plotW}
                  y1={yPct(v)}
                  y2={yPct(v)}
                  stroke="rgba(255,255,255,0.06)"
                />
                <text
                  x={-8}
                  y={yPct(v)}
                  textAnchor="end"
                  dominantBaseline="middle"
                  fill="#6b7280"
                  fontSize={10}
                >
                  {v}%
                </text>
              </g>
            ))}

            <path d={podiumPath} fill="none" stroke="#10b981" strokeWidth={2} />
            <path
              d={rhoPath}
              fill="none"
              stroke="#22d3ee"
              strokeWidth={1.8}
              strokeDasharray="4 2"
            />

            {rounds.map((r) => (
              <g key={r.round}>
                <circle
                  cx={xScale(r.round)}
                  cy={yPct(r.podium_accuracy_pct)}
                  r={3.5}
                  fill={r.winner_correct ? "#facc15" : "#10b981"}
                />
                <text
                  x={xScale(r.round)}
                  y={plotH + 16}
                  textAnchor="middle"
                  fill="#6b7280"
                  fontSize={9}
                >
                  R{r.round}
                </text>
              </g>
            ))}
          </g>
        </svg>
      </div>

      <div className="flex flex-wrap items-center gap-5 text-[11px] text-gray-400">
        <span className="flex items-center gap-1.5">
          <TrendingUp size={12} className="text-emerald-400" />
          Podium Accuracy (%)
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-4 h-0.5 bg-cyan-400 inline-block" />
          Spearman Rank ρ (normalized)
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-yellow-400 inline-block" />
          Exact Winner Match
        </span>
      </div>
    </div>
  );
}
