"use client";

import Link from "next/link";
import { useState } from "react";
import { ChevronRight, Globe2, MapPin, ShieldAlert, Target, Trophy } from "lucide-react";
import type { CircuitDnaRow } from "../utils/fileReader";

interface WorldCalendarMapProps {
  circuits: CircuitDnaRow[];
}

interface DnaColorSpec {
  label: string;
  fill: string;
  ring: string;
  badgeClass: string;
}

const DNA_STYLES: Record<string, DnaColorSpec> = {
  position_critical: {
    label: "Position Critical",
    fill: "#f59e0b",
    ring: "rgba(245, 158, 11, 0.35)",
    badgeClass: "text-amber-400 border-amber-500/30 bg-amber-500/10",
  },
  overtaking_friendly: {
    label: "Overtaking Friendly",
    fill: "#10b981",
    ring: "rgba(16, 185, 129, 0.35)",
    badgeClass: "text-emerald-400 border-emerald-500/30 bg-emerald-500/10",
  },
  attrition_heavy: {
    label: "Attrition Heavy",
    fill: "#ef4444",
    ring: "rgba(239, 68, 68, 0.35)",
    badgeClass: "text-red-400 border-red-500/30 bg-red-500/10",
  },
  balanced: {
    label: "Balanced",
    fill: "#38bdf8",
    ring: "rgba(56, 189, 248, 0.35)",
    badgeClass: "text-sky-400 border-sky-500/30 bg-sky-500/10",
  },
};

const DEFAULT_STYLE: DnaColorSpec = {
  label: "Balanced",
  fill: "#9ca3af",
  ring: "rgba(156, 163, 175, 0.3)",
  badgeClass: "text-gray-300 border-white/15 bg-white/5",
};

/** Simplified equirectangular continent paths for dark telemetry backdrop. */
const CONTINENT_PATHS: string[] = [
  // North America
  "M 70 72 L 155 58 L 245 78 L 285 115 L 252 155 L 222 185 L 205 215 L 182 208 L 155 168 L 118 140 L 82 108 Z",
  // Greenland
  "M 315 36 L 372 30 L 385 68 L 348 88 L 320 72 Z",
  // South America
  "M 235 232 L 282 240 L 328 282 L 315 342 L 282 398 L 260 412 L 248 362 L 236 298 L 224 260 Z",
  // Europe
  "M 455 72 L 515 58 L 575 68 L 585 108 L 542 130 L 495 132 L 462 122 L 448 98 Z",
  // Africa
  "M 458 152 L 528 148 L 578 175 L 605 225 L 582 288 L 542 355 L 512 345 L 495 288 L 462 242 L 446 192 Z",
  // Asia + Middle East
  "M 578 68 L 710 56 L 845 78 L 875 128 L 835 178 L 785 215 L 725 222 L 672 205 L 625 215 L 592 178 L 575 130 Z",
  // Japan / Southeast Asia islands
  "M 848 138 L 866 146 L 858 174 L 842 166 Z",
  "M 758 238 L 825 245 L 818 262 L 752 254 Z",
  // Australia + NZ
  "M 795 292 L 882 292 L 902 338 L 868 372 L 810 362 L 788 332 Z",
  "M 922 365 L 942 355 L 948 382 L 928 392 Z",
];

function formatDriverName(name?: string | null, id?: string | null): string {
  if (name && name.trim()) return name;
  if (!id) return "—";
  return id
    .replace(/_/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function project(lat: number, lng: number): { x: number; y: number } {
  const x = ((lng + 180) / 360) * 1000;
  const y = ((90 - lat) / 180) * 480;
  return { x, y };
}

export function WorldCalendarMap({ circuits }: WorldCalendarMapProps) {
  const mappable = circuits.filter(
    (c) =>
      typeof c.latitude === "number" &&
      typeof c.longitude === "number" &&
      !Number.isNaN(c.latitude) &&
      !Number.isNaN(c.longitude)
  );

  const [selectedRound, setSelectedRound] = useState<number>(
    mappable[mappable.length - 1]?.round ?? mappable[0]?.round ?? 1
  );
  const [signatureFilter, setSignatureFilter] = useState<string | null>(null);

  if (mappable.length === 0) return null;

  const visible = signatureFilter
    ? mappable.filter((c) => (c.modern_dna_signature ?? "balanced") === signatureFilter)
    : mappable;

  const active =
    visible.find((c) => c.round === selectedRound) ??
    mappable.find((c) => c.round === selectedRound) ??
    visible[0] ??
    mappable[0];

  const activeStyle =
    DNA_STYLES[active?.modern_dna_signature ?? "balanced"] ?? DEFAULT_STYLE;

  return (
    <div className="rounded-2xl bg-f1dark border border-gray-800 p-6 shadow-2xl">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 mb-6">
        <div>
          <div className="inline-flex items-center gap-2 text-xs font-mono uppercase tracking-widest text-f1red mb-1">
            <Globe2 size={14} />
            Global Circuit DNA Map
          </div>
          <h2 className="text-2xl font-bold text-white">
            World Championship Circuit Intelligence
          </h2>
          <p className="text-sm text-gray-400">
            Click or hover any circuit pin to inspect hybrid-era overtaking, pole conversion, and attrition profiles.
          </p>
        </div>

        {/* Interactive DNA signature filter pills */}
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setSignatureFilter(null)}
            className={`px-3 py-1 rounded-full text-xs font-mono border transition-colors ${
              signatureFilter === null
                ? "bg-white/10 text-white border-white/30"
                : "bg-black/30 text-gray-400 border-gray-800 hover:border-gray-600"
            }`}
          >
            All ({mappable.length})
          </button>
          {Object.entries(DNA_STYLES).map(([key, spec]) => {
            const count = mappable.filter(
              (c) => (c.modern_dna_signature ?? "balanced") === key
            ).length;
            if (count === 0) return null;
            const isActive = signatureFilter === key;
            return (
              <button
                key={key}
                type="button"
                onClick={() => setSignatureFilter(isActive ? null : key)}
                className={`px-3 py-1 rounded-full text-xs font-mono border flex items-center gap-1.5 transition-colors ${
                  isActive
                    ? spec.badgeClass
                    : "bg-black/30 text-gray-400 border-gray-800 hover:border-gray-600"
                }`}
              >
                <span
                  className="w-2 h-2 rounded-full"
                  style={{ backgroundColor: spec.fill }}
                />
                {spec.label} ({count})
              </button>
            );
          })}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
        {/* SVG World Map */}
        <div className="lg:col-span-8 rounded-xl bg-black/40 border border-white/5 p-3 overflow-hidden">
          <svg
            viewBox="0 0 1000 480"
            className="w-full h-auto block"
            role="img"
            aria-label="Interactive 2026 F1 World Calendar Circuit DNA Map"
          >
            {/* Graticule grid */}
            {[120, 240, 360].map((y) => (
              <line
                key={`lat-${y}`}
                x1={0}
                y1={y}
                x2={1000}
                y2={y}
                stroke="rgba(255,255,255,0.05)"
                strokeDasharray="4 4"
              />
            ))}
            {[200, 400, 600, 800].map((x) => (
              <line
                key={`lng-${x}`}
                x1={x}
                y1={0}
                x2={x}
                y2={480}
                stroke="rgba(255,255,255,0.05)"
                strokeDasharray="4 4"
              />
            ))}

            {/* Continent backdrop */}
            {CONTINENT_PATHS.map((d, idx) => (
              <path
                key={idx}
                d={d}
                fill="rgba(255,255,255,0.055)"
                stroke="rgba(255,255,255,0.10)"
                strokeWidth="1"
              />
            ))}

            {/* Season flight path polyline */}
            <polyline
              fill="none"
              stroke="rgba(225, 6, 0, 0.25)"
              strokeWidth="1.2"
              strokeDasharray="3 4"
              points={mappable
                .map((c) => {
                  const pt = project(c.latitude!, c.longitude!);
                  return `${pt.x.toFixed(1)},${pt.y.toFixed(1)}`;
                })
                .join(" ")}
            />

            {/* Circuit pins */}
            {visible.map((c) => {
              const pt = project(c.latitude!, c.longitude!);
              const spec =
                DNA_STYLES[c.modern_dna_signature ?? "balanced"] ?? DEFAULT_STYLE;
              const isSelected = active?.round === c.round;
              return (
                <g
                  key={c.round}
                  className="cursor-pointer"
                  onMouseEnter={() => setSelectedRound(c.round)}
                  onClick={() => setSelectedRound(c.round)}
                >
                  <circle
                    cx={pt.x}
                    cy={pt.y}
                    r={isSelected ? 13 : 8}
                    fill={spec.ring}
                  />
                  <circle
                    cx={pt.x}
                    cy={pt.y}
                    r={isSelected ? 6 : 4.2}
                    fill={spec.fill}
                    stroke="#0b0c10"
                    strokeWidth="1.5"
                  />
                  {isSelected && (
                    <text
                      x={pt.x}
                      y={pt.y - 16}
                      textAnchor="middle"
                      fill="#ffffff"
                      fontSize="11"
                      fontWeight="700"
                    >
                      R{c.round} · {c.locality ?? c.country}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>
        </div>

        {/* Selected Circuit Intelligence Card */}
        {active && (
          <div className="lg:col-span-4 rounded-xl bg-black/40 border border-white/10 p-5 space-y-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <span className="text-xs font-mono uppercase tracking-widest text-gray-500">
                  Round {active.round.toString().padStart(2, "0")} · {active.race_date}
                </span>
                <h3 className="text-xl font-bold text-white mt-0.5">
                  {active.event_name}
                </h3>
                <p className="text-xs text-gray-400 flex items-center gap-1 mt-1">
                  <MapPin size={12} className="text-f1red" />
                  {active.circuit_name ?? active.circuit_id} ({active.locality},{" "}
                  {active.country})
                </p>
              </div>
            </div>

            <div
              className={`inline-flex items-center px-2.5 py-1 rounded-full text-[11px] font-bold uppercase tracking-wider border ${activeStyle.badgeClass}`}
            >
              {activeStyle.label}
            </div>

            <div className="grid grid-cols-3 gap-2.5 pt-1">
              <div className="rounded-lg bg-f1dark border border-white/5 p-3">
                <div className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-gray-500">
                  <Target size={11} className="text-amber-400" />
                  Pole→Win
                </div>
                <div className="text-base font-bold text-white font-mono mt-1">
                  {active.modern_pole_win_rate !== null
                    ? `${Math.round(active.modern_pole_win_rate * 100)}%`
                    : "—"}
                </div>
              </div>
              <div className="rounded-lg bg-f1dark border border-white/5 p-3">
                <div className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-gray-500">
                  <ShieldAlert size={11} className="text-red-400" />
                  DNF Rate
                </div>
                <div className="text-base font-bold text-white font-mono mt-1">
                  {active.modern_dnf_rate !== null
                    ? `${Math.round(active.modern_dnf_rate * 100)}%`
                    : "—"}
                </div>
              </div>
              <div className="rounded-lg bg-f1dark border border-white/5 p-3">
                <div className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-gray-500">
                  <Trophy size={11} className="text-yellow-400" />
                  Races
                </div>
                <div className="text-base font-bold text-white font-mono mt-1">
                  {active.modern_races_held ?? "—"}
                </div>
              </div>
            </div>

            <div className="rounded-lg bg-f1dark border border-white/5 px-3.5 py-2.5 text-xs flex items-center justify-between">
              <span className="text-gray-400">Hybrid-Era Top Winner</span>
              <span className="font-semibold text-white">
                {formatDriverName(
                  active.modern_top_winner_driver_name,
                  active.modern_top_winner_driver_id
                )}
                {active.modern_top_winner_driver_wins
                  ? ` (${active.modern_top_winner_driver_wins}W)`
                  : ""}
              </span>
            </div>

            <Link
              href={`/race/${active.round}`}
              className="w-full py-2.5 px-4 bg-f1red hover:bg-red-700 text-white font-bold text-sm rounded-lg flex items-center justify-center gap-1.5 transition-colors"
            >
              Open Race Intelligence <ChevronRight size={16} />
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
