"use client";

import {
  Flag,
  MapPin,
  ShieldAlert,
  Target,
  TrendingUp,
  Trophy,
  Users,
} from "lucide-react";
import type { ReactNode } from "react";
import type { CircuitDnaRow } from "../utils/fileReader";

interface CircuitDNAProps {
  data: CircuitDnaRow;
}

interface SignatureStyle {
  label: string;
  className: string;
  hint: string;
}

const SIGNATURES: Record<string, SignatureStyle> = {
  position_critical: {
    label: "Position Critical",
    className: "text-amber-400 border-amber-500/30 bg-amber-500/10",
    hint: "Track position dominates: the pole sitter converts often and classified finishers gain few places.",
  },
  overtaking_friendly: {
    label: "Overtaking Friendly",
    className: "text-emerald-400 border-emerald-500/30 bg-emerald-500/10",
    hint: "Classified finishers gain several places on average, so grid position matters less.",
  },
  attrition_heavy: {
    label: "Attrition Heavy",
    className: "text-red-400 border-red-500/30 bg-red-500/10",
    hint: "Retirements are historically frequent at this circuit, which widens the result variance.",
  },
  balanced: {
    label: "Balanced",
    className: "text-sky-400 border-sky-500/30 bg-sky-500/10",
    hint: "No single historical trait dominates this circuit.",
  },
};

const FALLBACK_SIGNATURE: SignatureStyle = {
  label: "Limited History",
  className: "text-gray-400 border-white/10 bg-white/5",
  hint: "Not enough modern-era races to classify this circuit.",
};

function signatureFor(value: string | null): SignatureStyle {
  if (!value) return FALLBACK_SIGNATURE;
  return SIGNATURES[value] ?? FALLBACK_SIGNATURE;
}

function pct(value: number | null): string {
  return value === null ? "—" : `${Math.round(value * 100)}%`;
}

function decimal(value: number | null, digits = 1): string {
  return value === null ? "—" : value.toFixed(digits);
}

function formatDriverName(
  displayName?: string | null,
  driverId?: string | null
): string {
  if (displayName && displayName.trim()) return displayName;
  if (!driverId) return "—";
  return driverId
    .replace(/_/g, " ")
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

function teamName(value: string | null): string {
  if (!value) return "—";
  return value
    .replace(/_/g, " ")
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

function StatCard({
  icon,
  label,
  value,
  detail,
}: {
  icon: ReactNode;
  label: string;
  value: string;
  detail?: string;
}) {
  return (
    <div className="rounded-lg bg-black/30 border border-white/5 p-4 flex items-start gap-3 shadow-inner">
      <div className="p-2 bg-white/5 rounded-lg border border-white/10">{icon}</div>
      <div className="min-w-0">
        <p className="text-xs md:text-sm uppercase tracking-widest text-gray-500">
          {label}
        </p>
        <p className="text-lg font-bold text-white leading-tight">{value}</p>
        {detail && <p className="text-xs text-gray-500 mt-0.5">{detail}</p>}
      </div>
    </div>
  );
}

export function CircuitDNA({ data }: CircuitDNAProps) {
  if (!data.has_history || data.modern_races_held === null) {
    return (
      <p className="text-gray-500 text-sm italic">
        No historical circuit data available for this round.
      </p>
    );
  }

  const signature = signatureFor(data.modern_dna_signature);
  const smallSample = (data.modern_races_held ?? 0) < 5;
  const location = [data.locality, data.country].filter(Boolean).join(", ");

  return (
    <div className="w-full space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <MapPin size={16} className="text-f1red" />
            <p className="text-base md:text-lg font-bold text-white">
              {data.circuit_name ?? "Unknown circuit"}
            </p>
          </div>
          <p className="text-xs md:text-sm text-gray-500 mt-1">
            {location || "Location unavailable"}
            {data.modern_first_season !== null && (
              <>
                {" · "}
                {data.modern_first_season}–{data.modern_last_season ?? "present"}
              </>
            )}
          </p>
        </div>
        <div
          className={`rounded-full border px-3 py-1 text-xs font-bold uppercase tracking-widest ${signature.className}`}
        >
          {signature.label}
        </div>
      </div>

      <p className="text-sm text-gray-400">{signature.hint}</p>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          icon={<Target size={18} className="text-amber-400" />}
          label="Pole → Win"
          value={pct(data.modern_pole_win_rate)}
          detail="Hybrid era conversion"
        />
        <StatCard
          icon={<TrendingUp size={18} className="text-emerald-400" />}
          label="Places Gained"
          value={decimal(data.modern_avg_positions_gained)}
          detail="Per classified finish"
        />
        <StatCard
          icon={<ShieldAlert size={18} className="text-red-400" />}
          label="DNF Rate"
          value={pct(data.modern_dnf_rate)}
          detail="Retirements per entrant"
        />
        <StatCard
          icon={<Flag size={18} className="text-sky-400" />}
          label="Races"
          value={String(data.modern_races_held)}
          detail={`${data.all_time_races_held ?? "—"} all-time`}
        />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="rounded-lg bg-black/30 border border-white/5 p-4 flex items-center gap-3">
          <Users size={18} className="text-f1red" />
          <div>
            <p className="text-xs uppercase tracking-widest text-gray-500">
              Different winners
            </p>
            <p className="text-sm font-bold text-white">
              {data.modern_distinct_winners ?? "—"}
            </p>
          </div>
        </div>
        <div className="rounded-lg bg-black/30 border border-white/5 p-4 flex items-center gap-3">
          <Trophy size={18} className="text-yellow-500" />
          <div>
            <p className="text-xs uppercase tracking-widest text-gray-500">
              Most wins here
            </p>
            <p className="text-sm font-bold text-white">
              {formatDriverName(
                data.modern_top_winner_driver_name,
                data.modern_top_winner_driver_id
              )}
              {data.modern_top_winner_driver_wins !== null && (
                <span className="text-gray-400 font-normal">
                  {" "}
                  · {data.modern_top_winner_driver_wins}
                </span>
              )}
            </p>
          </div>
        </div>
        <div className="rounded-lg bg-black/30 border border-white/5 p-4 flex items-center gap-3">
          <Trophy size={18} className="text-blue-400" />
          <div>
            <p className="text-xs uppercase tracking-widest text-gray-500">
              Top constructor
            </p>
            <p className="text-sm font-bold text-white">
              {teamName(data.modern_top_winner_constructor_id)}
              {data.modern_top_winner_constructor_wins !== null && (
                <span className="text-gray-400 font-normal">
                  {" "}
                  · {data.modern_top_winner_constructor_wins}
                </span>
              )}
            </p>
          </div>
        </div>
      </div>

      {smallSample && (
        <p className="text-xs text-amber-400/80">
          Small sample ({data.modern_races_held} races since 2014). Treat this
          signature as directional.
        </p>
      )}

      <p className="text-xs text-gray-600">
        Hybrid era (2014+) history from the curated Formula 1 catalog.
      </p>
    </div>
  );
}
