"use client";

import { useState } from "react";
import { Flame, Zap } from "lucide-react";
import type { SprintVsRaceRow } from "../utils/fileReader";

interface SprintVsRacePanelProps {
  rows: SprintVsRaceRow[];
}

function formatEntityName(name: string): string {
  return name.replace(/\bMclaren\b/g, "McLaren");
}

export function SprintVsRacePanel({ rows }: SprintVsRacePanelProps) {
  const [entityType, setEntityType] = useState<"driver" | "constructor">("driver");

  const filtered = rows
    .filter((r) => r.entity_type === entityType && r.sprint_starts > 0)
    .sort((a, b) => b.sprint_points - a.sprint_points)
    .slice(0, 8);

  if (rows.length === 0) return null;

  const maxSprintPoints = Math.max(...filtered.map((r) => r.sprint_points), 1);

  return (
    <div className="rounded-2xl bg-f1dark border border-gray-800 p-6 shadow-2xl">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <div>
          <div className="inline-flex items-center gap-2 text-xs font-mono uppercase tracking-widest text-amber-400 mb-1">
            <Zap size={14} />
            Sprint Format Intelligence (2021+ Era)
          </div>
          <h2 className="text-2xl font-bold text-white">
            Sprint vs Grand Prix Efficiency
          </h2>
          <p className="text-sm text-gray-400">
            Official Grand Prix &amp; Sprint points breakdown across the Sprint era (2021–2026).
          </p>
        </div>

        <div className="inline-flex rounded-lg bg-black/40 border border-gray-800 p-1 self-start">
          {(["driver", "constructor"] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setEntityType(tab)}
              className={`px-3.5 py-1.5 rounded-md text-xs font-bold uppercase tracking-wider transition-colors ${
                entityType === tab
                  ? "bg-f1red text-white shadow"
                  : "text-gray-400 hover:text-white"
              }`}
            >
              {tab === "driver" ? "Drivers" : "Constructors"}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {filtered.map((row, idx) => {
          const barPct = Math.max((row.sprint_points / maxSprintPoints) * 100, 4);
          const posGain = row.sprint_avg_positions_gained;
          return (
            <div
              key={`${row.entity_type}-${row.entity_id}`}
              className="rounded-xl bg-black/35 border border-white/5 p-4 space-y-2.5"
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5 min-w-0">
                  <span className="text-xs font-mono text-gray-500 w-5">
                    #{idx + 1}
                  </span>
                  <span className="font-bold text-white truncate">
                    {formatEntityName(row.entity_name)}
                  </span>
                  {row.sprint_wins > 0 && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/15 text-amber-400 border border-amber-500/30">
                      <Flame size={10} />
                      {row.sprint_wins}W
                    </span>
                  )}
                </div>
                <span className="font-mono text-sm font-bold text-amber-400 shrink-0">
                  {row.sprint_points.toFixed(0)} sprint pts
                </span>
              </div>

              <div className="h-2 rounded-full bg-white/5 overflow-hidden">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-amber-500 to-f1red"
                  style={{ width: `${barPct.toFixed(1)}%` }}
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-gray-400 font-mono">
                <span>
                  GP: <strong className="text-gray-200">{row.race_points.toFixed(0)} pts</strong>{" "}
                  ({row.sprint_points_share_pct.toFixed(1)}% from Sprints)
                </span>
                <span>
                  Sprint Δ pos:{" "}
                  <strong
                    className={
                      posGain !== null && posGain > 0
                        ? "text-emerald-400"
                        : posGain !== null && posGain < 0
                          ? "text-rose-400"
                          : "text-gray-300"
                    }
                  >
                    {posGain === null
                      ? "—"
                      : `${posGain > 0 ? "+" : ""}${posGain.toFixed(2)}`}
                  </strong>
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
