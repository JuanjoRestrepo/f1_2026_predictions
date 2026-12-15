"use client";

import { ArrowLeftRight, Flame, Shield, Swords } from "lucide-react";
import type { OvertakesData } from "../utils/fileReader";

interface OvertakesRacecraftProps {
  data: OvertakesData;
}

export function OvertakesRacecraft({ data }: OvertakesRacecraftProps) {
  const drivers = data.drivers ?? [];
  if (drivers.length === 0) return null;

  const mostAggressive = [...drivers].sort(
    (a, b) => b.overtakes_made - a.overtakes_made || a.driver.localeCompare(b.driver)
  )[0];
  const topNet = [...drivers].sort(
    (a, b) => b.net_overtakes - a.net_overtakes || b.overtakes_made - a.overtakes_made
  )[0];
  const topDuel = data.top_duels?.[0] ?? null;
  const maxAbsNet = Math.max(...drivers.map((d) => Math.abs(d.net_overtakes)), 1);
  const maxMade = Math.max(...drivers.map((d) => d.overtakes_made), 1);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-gray-500">
          {data.event} · {data.year} · OpenF1 on-track overtaking events &amp; racecraft balance
        </p>
        <span className="text-[11px] font-mono px-2.5 py-1 rounded bg-white/5 text-gray-300 border border-white/10">
          Source: OpenF1 /v1/overtakes
        </span>
      </div>

      {/* KPI Summary Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="rounded-lg bg-black/40 border border-white/5 p-3.5">
          <div className="flex items-center gap-2 text-[11px] uppercase tracking-wider text-gray-400">
            <ArrowLeftRight size={13} className="text-f1red" />
            Total Overtakes
          </div>
          <div className="mt-1.5 text-2xl font-extrabold font-mono text-white">
            {data.total_overtakes}
          </div>
        </div>

        {mostAggressive && (
          <div className="rounded-lg bg-black/40 border border-white/5 p-3.5">
            <div className="flex items-center gap-2 text-[11px] uppercase tracking-wider text-gray-400">
              <Flame size={13} className="text-amber-400" />
              Most Aggressive
            </div>
            <div className="mt-1.5 flex items-baseline gap-2">
              <span className="text-xl font-extrabold text-white">
                {mostAggressive.driver}
              </span>
              <span className="text-xs font-mono text-emerald-400">
                +{mostAggressive.overtakes_made} passes
              </span>
            </div>
          </div>
        )}

        {topNet && (
          <div className="rounded-lg bg-black/40 border border-white/5 p-3.5">
            <div className="flex items-center gap-2 text-[11px] uppercase tracking-wider text-gray-400">
              <Shield size={13} className="text-cyan-400" />
              Best Net Racecraft
            </div>
            <div className="mt-1.5 flex items-baseline gap-2">
              <span className="text-xl font-extrabold text-white">{topNet.driver}</span>
              <span className="text-xs font-mono text-cyan-400">
                {topNet.net_overtakes >= 0 ? `+${topNet.net_overtakes}` : topNet.net_overtakes} net
              </span>
            </div>
          </div>
        )}

        {topDuel && (
          <div className="rounded-lg bg-black/40 border border-white/5 p-3.5">
            <div className="flex items-center gap-2 text-[11px] uppercase tracking-wider text-gray-400">
              <Swords size={13} className="text-rose-400" />
              Hottest Duel
            </div>
            <div className="mt-1.5 flex items-baseline gap-2">
              <span className="text-lg font-extrabold text-white">
                {topDuel.attacker} → {topDuel.defender}
              </span>
              <span className="text-xs font-mono text-gray-400">
                {topDuel.passes}x
              </span>
            </div>
          </div>
        )}
      </div>

      {/* Diverging Net Overtakes Leaderboard */}
      <div className="space-y-2">
        <div className="grid grid-cols-12 text-[10px] uppercase tracking-widest text-gray-500 px-2 pb-1 border-b border-white/5">
          <div className="col-span-3 sm:col-span-2">Driver</div>
          <div className="col-span-4 sm:col-span-5 text-center">Net Balance (Made vs Lost)</div>
          <div className="col-span-5 sm:col-span-5 text-right">Made / Lost / Net</div>
        </div>

        <div className="space-y-1.5 max-h-[380px] overflow-y-auto pr-1">
          {drivers.map((row) => {
            const pct = Math.min(100, (Math.abs(row.net_overtakes) / maxAbsNet) * 100);
            const madePct = Math.min(100, (row.overtakes_made / maxMade) * 100);
            const isPos = row.net_overtakes >= 0;
            return (
              <div
                key={row.driver}
                className="grid grid-cols-12 items-center gap-2 rounded-lg bg-black/30 hover:bg-white/5 px-2.5 py-2 transition-colors"
              >
                <div className="col-span-3 sm:col-span-2 flex items-center gap-2">
                  <span
                    className="w-1.5 h-5 rounded-full shrink-0"
                    style={{ backgroundColor: row.color || "#888888" }}
                  />
                  <div>
                    <div className="text-xs font-bold text-white">{row.driver}</div>
                    <div className="text-[10px] text-gray-500 truncate max-w-[90px]">
                      {row.team}
                    </div>
                  </div>
                </div>

                {/* Center-zero diverging bar */}
                <div className="col-span-4 sm:col-span-5 flex items-center gap-1">
                  <div className="w-1/2 flex justify-end">
                    {!isPos && (
                      <div
                        className="h-2.5 rounded-l bg-rose-500/80"
                        style={{ width: `${pct}%` }}
                      />
                    )}
                  </div>
                  <div className="w-px h-4 bg-white/20 shrink-0" />
                  <div className="w-1/2 flex justify-start">
                    {isPos && (
                      <div
                        className="h-2.5 rounded-r"
                        style={{
                          width: `${row.net_overtakes === 0 ? Math.max(6, madePct * 0.15) : pct}%`,
                          backgroundColor: row.color || "#22c55e",
                        }}
                      />
                    )}
                  </div>
                </div>

                <div className="col-span-5 sm:col-span-5 flex items-center justify-end gap-2 font-mono text-xs">
                  <span className="text-emerald-400">+{row.overtakes_made}</span>
                  <span className="text-gray-600">/</span>
                  <span className="text-rose-400">-{row.times_overtaken}</span>
                  <span
                    className={`min-w-[38px] text-right font-bold ${
                      row.net_overtakes > 0
                        ? "text-emerald-300"
                        : row.net_overtakes < 0
                          ? "text-rose-300"
                          : "text-gray-400"
                    }`}
                  >
                    {row.net_overtakes > 0 ? `+${row.net_overtakes}` : row.net_overtakes}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Top Duels */}
      {data.top_duels && data.top_duels.length > 0 && (
        <div className="pt-2 border-t border-white/5">
          <div className="text-[10px] uppercase tracking-widest text-gray-500 mb-2">
            Top Head-to-Head Passes
          </div>
          <div className="flex flex-wrap gap-2">
            {data.top_duels.slice(0, 8).map((duel) => (
              <span
                key={`${duel.attacker}-${duel.defender}`}
                className="inline-flex items-center gap-1.5 text-xs font-mono px-2.5 py-1 rounded-full bg-black/40 border border-white/10 text-gray-200"
              >
                <span className="font-bold text-white">{duel.attacker}</span>
                <span className="text-f1red">→</span>
                <span className="text-gray-300">{duel.defender}</span>
                <span className="text-[10px] text-gray-400">({duel.passes})</span>
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
