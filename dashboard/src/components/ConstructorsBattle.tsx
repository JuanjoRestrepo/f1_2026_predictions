"use client";

import { useEffect, useState, useMemo } from "react";
import { Swords } from "lucide-react";
import { ViewToggle } from "./ViewToggle";
import type {
  LapPositionData,
  ActualResult,
  PredictionRow,
  ChampionshipStandingsData,
  SafetyCarWindow,
} from "../utils/fileReader";

const F1_POINTS = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1] as const;

const TEAM_COLORS: Record<string, string> = {
  Mercedes: "#27F4D2",
  "Red Bull Racing": "#3671C6",
  "Red Bull": "#3671C6",
  Ferrari: "#E8002D",
  McLaren: "#FF8000",
  "Aston Martin": "#229971",
  Alpine: "#0093CC",
  Williams: "#64C4FF",
  "Racing Bulls": "#6692FF",
  RB: "#6692FF",
  Sauber: "#52E252",
  "Kick Sauber": "#52E252",
  Haas: "#B6BABD",
  "Haas F1 Team": "#B6BABD",
  Audi: "#f50531",
  Cadillac: "#FFD700",
};

function pointsForPos(pos: number | null | undefined): number {
  if (!pos || pos < 1 || pos > 10) return 0;
  return F1_POINTS[pos - 1] ?? 0;
}

function teamColor(team: string, fallback = "#888888"): string {
  return TEAM_COLORS[team] ?? fallback;
}

interface ConstructorsBattleProps {
  eventName: string;
  year: number;
  lapPositions: LapPositionData | null;
  predictedLapPositions: LapPositionData | null;
  actualResults: ActualResult[];
  predictions: PredictionRow[];
  championshipStandings: ChampionshipStandingsData | null;
  safetyCarWindows?: SafetyCarWindow[];
}

interface LapFrame {
  lap: number;
  ptsA: number;
  ptsB: number;
  gap: number; // ptsA - ptsB (>0 Team A ahead, <0 Team B ahead)
}

interface ScorerRow {
  position: number;
  driver: string;
  team: string;
  color: string;
  points: number;
}

export function ConstructorsBattle({
  eventName,
  year,
  lapPositions,
  predictedLapPositions,
  actualResults,
  predictions,
  championshipStandings,
  safetyCarWindows = [],
}: ConstructorsBattleProps) {
  const hasActual = Boolean(lapPositions && lapPositions.drivers.length > 0);
  const [view, setView] = useState<"actual" | "predicted">(
    hasActual ? "actual" : "predicted"
  );
  const [hoverLap, setHoverLap] = useState<number | null>(null);

  useEffect(() => {
    setView(hasActual ? "actual" : "predicted");
    setHoverLap(null);
  }, [eventName, hasActual]);

  const activeLapData =
    view === "actual" ? lapPositions : predictedLapPositions;

  // Collect all teams present in the selected lap dataset.
  const availableTeams = useMemo(() => {
    if (!activeLapData) return [];
    const seen = new Set<string>();
    for (const d of activeLapData.drivers) {
      if (d.team && d.team !== "Unknown") seen.add(d.team);
    }
    // Sort by championship order if available, otherwise alphabetically.
    if (championshipStandings?.constructors?.length) {
      const rank = new Map(
        championshipStandings.constructors.map((c) => [c.team, c.position])
      );
      return Array.from(seen).sort(
        (a, b) => (rank.get(a) ?? 99) - (rank.get(b) ?? 99)
      );
    }
    return Array.from(seen).sort();
  }, [activeLapData, championshipStandings]);

  // Default pair: the two closest teams in championship standings (min point diff among top 5),
  // or top 2 available teams.
  const defaultPair = useMemo<[string, string]>(() => {
    if (availableTeams.length < 2) {
      return [availableTeams[0] ?? "", availableTeams[1] ?? ""];
    }
    if (championshipStandings?.constructors?.length) {
      const top = championshipStandings.constructors
        .filter((c) => availableTeams.includes(c.team))
        .slice(0, 6);
      let bestPair: [string, string] = [
        availableTeams[0] ?? "",
        availableTeams[1] ?? "",
      ];
      let minDiff = Infinity;
      for (let i = 0; i < top.length - 1; i++) {
        const c1 = top[i];
        const c2 = top[i + 1];
        if (!c1 || !c2) continue;
        const diff = Math.abs(c1.points - c2.points);
        if (diff < minDiff) {
          minDiff = diff;
          bestPair = [c1.team, c2.team];
        }
      }
      return bestPair;
    }
    return [availableTeams[0] ?? "", availableTeams[1] ?? ""];
  }, [availableTeams, championshipStandings]);

  const [teamA, setTeamA] = useState<string>(defaultPair[0]);
  const [teamB, setTeamB] = useState<string>(defaultPair[1]);

  const resolvedTeamA = availableTeams.includes(teamA) ? teamA : defaultPair[0];
  const resolvedTeamB =
    availableTeams.includes(teamB) && teamB !== resolvedTeamA
      ? teamB
      : (availableTeams.find((t) => t !== resolvedTeamA) ?? defaultPair[1]);

  const colorA = teamColor(resolvedTeamA, "#3671C6");
  const colorB = teamColor(resolvedTeamB, "#FF8000");

  // Compute lap-by-lap points & gap. Final frame uses official/predicted classification.
  const { frames, finalScorers, totalLaps } = useMemo(() => {
    if (!activeLapData || !resolvedTeamA || !resolvedTeamB) {
      return { frames: [] as LapFrame[], finalScorers: [] as ScorerRow[], totalLaps: 0 };
    }

    const driverTeamMap = new Map<string, string>();
    let maxLap = activeLapData.total_laps ?? 0;
    for (const d of activeLapData.drivers) {
      driverTeamMap.set(d.driver, d.team);
      for (const lKey of Object.keys(d.positions)) {
        const lNum = Number(lKey);
        if (lNum > maxLap) maxLap = lNum;
      }
    }

    const computed: LapFrame[] = [];
    for (let lap = 1; lap <= maxLap; lap++) {
      let ptsA = 0;
      let ptsB = 0;
      for (const d of activeLapData.drivers) {
        const pos = d.positions[lap.toString()];
        if (pos === undefined || pos === null) continue;
        const pts = pointsForPos(pos);
        if (d.team === resolvedTeamA) ptsA += pts;
        else if (d.team === resolvedTeamB) ptsB += pts;
      }
      computed.push({ lap, ptsA, ptsB, gap: ptsA - ptsB });
    }

    // Override final frame with official/predicted classification when available.
    const scorers: ScorerRow[] = [];
    if (view === "actual" && actualResults.length > 0) {
      let finalA = 0;
      let finalB = 0;
      for (const r of actualResults) {
        if (typeof r.position !== "number") continue;
        const t = driverTeamMap.get(r.driver) ?? r.team;
        const pts = pointsForPos(r.position);
        if (t === resolvedTeamA) {
          finalA += pts;
          if (pts > 0) {
            scorers.push({
              position: r.position,
              driver: r.driver,
              team: resolvedTeamA,
              color: colorA,
              points: pts,
            });
          }
        } else if (t === resolvedTeamB) {
          finalB += pts;
          if (pts > 0) {
            scorers.push({
              position: r.position,
              driver: r.driver,
              team: resolvedTeamB,
              color: colorB,
              points: pts,
            });
          }
        }
      }
      const last = computed[computed.length - 1];
      if (last) {
        last.ptsA = finalA;
        last.ptsB = finalB;
        last.gap = finalA - finalB;
      }
    } else if (view === "predicted" && predictions.length > 0) {
      let finalA = 0;
      let finalB = 0;
      predictions.forEach((p, idx) => {
        const pos = p.predicted_position ?? idx + 1;
        const t = driverTeamMap.get(p.Driver) ?? p.Team;
        const pts = pointsForPos(pos);
        if (t === resolvedTeamA) {
          finalA += pts;
          if (pts > 0) {
            scorers.push({
              position: pos,
              driver: p.Driver,
              team: resolvedTeamA,
              color: colorA,
              points: pts,
            });
          }
        } else if (t === resolvedTeamB) {
          finalB += pts;
          if (pts > 0) {
            scorers.push({
              position: pos,
              driver: p.Driver,
              team: resolvedTeamB,
              color: colorB,
              points: pts,
            });
          }
        }
      });
      const last = computed[computed.length - 1];
      if (last) {
        last.ptsA = finalA;
        last.ptsB = finalB;
        last.gap = finalA - finalB;
      }
    }

    scorers.sort((a, b) => a.position - b.position);
    return { frames: computed, finalScorers: scorers, totalLaps: maxLap };
  }, [
    activeLapData,
    resolvedTeamA,
    resolvedTeamB,
    view,
    actualResults,
    predictions,
    colorA,
    colorB,
  ]);

  if (!lapPositions && !predictedLapPositions) return null;

  const activeFrame =
    hoverLap !== null
      ? (frames.find((f) => f.lap === hoverLap) ?? frames[frames.length - 1])
      : frames[frames.length - 1];

  const displayPtsA = activeFrame?.ptsA ?? 0;
  const displayPtsB = activeFrame?.ptsB ?? 0;
  const displayGap = activeFrame?.gap ?? 0;
  const leaderName =
    displayGap > 0 ? resolvedTeamA : displayGap < 0 ? resolvedTeamB : "Level";
  const leaderColor =
    displayGap > 0 ? colorA : displayGap < 0 ? colorB : "#9ca3af";

  // SVG layout
  const SVG_W = 860;
  const SVG_H = 340;
  const M = { top: 28, right: 20, bottom: 36, left: 48 };
  const plotW = SVG_W - M.left - M.right;
  const plotH = SVG_H - M.top - M.bottom;
  const midY = plotH / 2;

  const maxAbsGap = Math.max(
    30,
    ...frames.map((f) => Math.abs(f.gap))
  );
  const yScale = (gap: number) => midY - (gap / maxAbsGap) * (plotH / 2);
  const xScale = (lap: number) =>
    totalLaps > 0 ? (lap / totalLaps) * plotW : 0;

  const yTicks = [-30, -20, -10, 0, 10, 20, 30].filter(
    (v) => Math.abs(v) <= maxAbsGap
  );
  const xTicks: number[] = [];
  for (let l = 0; l <= totalLaps; l += 10) xTicks.push(l);

  const handleMouseMove = (e: React.MouseEvent<SVGSVGElement>) => {
    if (frames.length === 0 || totalLaps === 0) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const relX = (e.clientX - rect.left - (M.left / SVG_W) * rect.width) /
      ((plotW / SVG_W) * rect.width);
    const lap = Math.max(
      1,
      Math.min(totalLaps, Math.round(relX * totalLaps))
    );
    setHoverLap(lap);
  };

  return (
    <div className="w-full space-y-5">
      {/* Top title & toggle */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Swords size={18} className="text-f1red" />
            <h3 className="text-xl md:text-2xl font-bold text-white tracking-tight">
              The Battle for the Constructors at {eventName}
            </h3>
          </div>
          <p className="text-xs md:text-sm text-gray-400">
            Constructors&apos; points gap if the {year} {eventName} ended on each lap
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={resolvedTeamA}
            onChange={(e) => setTeamA(e.target.value)}
            className="bg-black/60 border border-white/10 rounded px-2.5 py-1.5 text-xs font-mono text-white"
            aria-label="Team A"
          >
            {availableTeams.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
          <span className="text-xs text-gray-500 font-mono">vs</span>
          <select
            value={resolvedTeamB}
            onChange={(e) => setTeamB(e.target.value)}
            className="bg-black/60 border border-white/10 rounded px-2.5 py-1.5 text-xs font-mono text-white"
            aria-label="Team B"
          >
            {availableTeams.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
          <ViewToggle activeView={view} onToggle={setView} />
        </div>
      </div>

      {/* Headline score banner (mirrors reference image) */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div className="flex items-stretch gap-3">
          <div
            className="w-2 rounded-sm"
            style={{ background: leaderColor }}
          />
          <div>
            <div className="text-3xl md:text-4xl font-black text-white tracking-tight">
              {leaderName}{" "}
              <span style={{ color: leaderColor }}>
                {displayGap === 0 ? "0" : `+${Math.abs(displayGap)}`}
              </span>
            </div>
            <div className="flex items-center gap-4 text-sm font-mono text-gray-400 mt-1">
              <span>
                <span className="text-gray-200">{resolvedTeamA}</span> {displayPtsA}
              </span>
              <span>
                <span className="text-gray-200">{resolvedTeamB}</span> {displayPtsB}
              </span>
            </div>
          </div>
        </div>

        <div className="text-xs font-mono text-gray-400">
          {hoverLap !== null ? `Lap ${hoverLap} / ${totalLaps}` : `Final · ${totalLaps} Laps`}
        </div>
      </div>

      {/* Diverging Zero-Centered SVG Chart */}
      <div className="rounded-xl border border-white/5 bg-black/40 p-3 overflow-x-auto">
        <svg
          viewBox={`0 0 ${SVG_W} ${SVG_H}`}
          className="w-full cursor-crosshair"
          style={{ minWidth: 480 }}
          onMouseMove={handleMouseMove}
          onMouseLeave={() => setHoverLap(null)}
          aria-label="Constructors points gap chart"
        >
          <g transform={`translate(${M.left},${M.top})`}>
            {/* Safety Car / VSC shaded bands */}
            {view === "actual" &&
              safetyCarWindows.map((sc, idx) => (
                <rect
                  key={idx}
                  x={xScale(Math.max(0, sc.start_lap - 1))}
                  y={0}
                  width={Math.max(2, xScale(sc.end_lap) - xScale(Math.max(0, sc.start_lap - 1)))}
                  height={plotH}
                  fill={
                    sc.type === "RED"
                      ? "rgba(239,68,68,0.16)"
                      : "rgba(234,179,8,0.12)"
                  }
                />
              ))}

            {/* Horizontal grid lines */}
            {yTicks.map((v) => (
              <line
                key={v}
                x1={0}
                x2={plotW}
                y1={yScale(v)}
                y2={yScale(v)}
                stroke={v === 0 ? "rgba(255,255,255,0.45)" : "rgba(255,255,255,0.07)"}
                strokeWidth={v === 0 ? 1.5 : 1}
              />
            ))}

            {/* Direction labels */}
            <text x={8} y={12} fill="#9ca3af" fontSize={11}>
              ▲ {resolvedTeamA} ahead
            </text>
            <text x={8} y={plotH - 6} fill="#9ca3af" fontSize={11}>
              ▼ {resolvedTeamB} ahead
            </text>

            {/* Colored lap-by-lap segments */}
            {frames.length > 1 &&
              frames.slice(0, -1).map((f, idx) => {
                const next = frames[idx + 1];
                if (!next) return null;
                const segColor =
                  (f.gap + next.gap) / 2 >= 0 ? colorA : colorB;
                return (
                  <line
                    key={f.lap}
                    x1={xScale(f.lap)}
                    y1={yScale(f.gap)}
                    x2={xScale(next.lap)}
                    y2={yScale(next.gap)}
                    stroke={segColor}
                    strokeWidth={2.5}
                    strokeLinecap="round"
                  />
                );
              })}

            {/* Active lap dot */}
            {activeFrame && (
              <circle
                cx={xScale(activeFrame.lap)}
                cy={yScale(activeFrame.gap)}
                r={5}
                fill={activeFrame.gap >= 0 ? colorA : colorB}
                stroke="#ffffff"
                strokeWidth={1.8}
              />
            )}

            {/* Y axis ticks */}
            {yTicks.map((v) => (
              <text
                key={v}
                x={-8}
                y={yScale(v)}
                textAnchor="end"
                dominantBaseline="middle"
                fill="#6b7280"
                fontSize={10}
              >
                {v === 0 ? "0" : `+${Math.abs(v)}`}
              </text>
            ))}

            {/* X axis */}
            <line
              x1={0}
              x2={plotW}
              y1={plotH}
              y2={plotH}
              stroke="rgba(255,255,255,0.15)"
            />
            {xTicks.map((l) => (
              <text
                key={l}
                x={xScale(l)}
                y={plotH + 16}
                textAnchor="middle"
                fill="#6b7280"
                fontSize={10}
              >
                {l}
              </text>
            ))}
            <text
              x={plotW / 2}
              y={plotH + 31}
              textAnchor="middle"
              fill="#6b7280"
              fontSize={10}
            >
              Lap
            </text>
          </g>
        </svg>
      </div>

      {/* Driver Points Breakdown (mirrors bottom of reference image) */}
      {finalScorers.length > 0 && (
        <div className="space-y-2 pt-1">
          {finalScorers.map((row) => (
            <div
              key={`${row.driver}-${row.position}`}
              className="flex items-center justify-between px-4 py-2.5 rounded-lg bg-black/30 border border-white/5"
            >
              <div className="flex items-center gap-4">
                <span
                  className="w-1.5 h-6 rounded-sm flex-shrink-0"
                  style={{ background: row.color }}
                />
                <span className="text-sm font-bold text-white w-8">
                  P{row.position}
                </span>
                <span className="text-sm font-mono font-bold text-white w-12">
                  {row.driver}
                </span>
                <span className="text-sm text-gray-400">{row.team}</span>
              </div>
              <span className="text-sm font-mono text-white">
                {row.points} points
              </span>
            </div>
          ))}
        </div>
      )}

      <p className="text-[11px] text-gray-500">
        Data: FastF1 ({view === "actual" ? "Official" : "Predicted"}). Points are provisional each lap (25-18-15-12-10-8-6-4-2-1) and official at the checkered flag.
      </p>
    </div>
  );
}
