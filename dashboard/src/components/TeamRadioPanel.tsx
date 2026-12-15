"use client";

import { useEffect, useMemo, useState } from "react";
import { Radio } from "lucide-react";
import type { TeamRadioData } from "../utils/fileReader";

interface TeamRadioPanelProps {
  data: TeamRadioData;
}

const TRUSTED_RADIO_PREFIX = "https://livetiming.formula1.com/";

function isTrustedRadioUrl(url: string): boolean {
  return url.startsWith(TRUSTED_RADIO_PREFIX) && url.endsWith(".mp3");
}

function formatUtcClock(isoDate: string): string {
  const idx = isoDate.indexOf("T");
  if (idx === -1) return isoDate;
  return `${isoDate.slice(idx + 1, idx + 9)} UTC`;
}

export function TeamRadioPanel({ data }: TeamRadioPanelProps) {
  const safeClips = useMemo(
    () => (data.clips ?? []).filter((c) => isTrustedRadioUrl(c.recording_url)),
    [data.clips]
  );

  const drivers = useMemo(() => {
    const seen = new Map<string, string>();
    for (const clip of safeClips) {
      if (!seen.has(clip.driver)) seen.set(clip.driver, clip.color || "#888888");
    }
    return Array.from(seen.entries());
  }, [safeClips]);

  const [selectedDriver, setSelectedDriver] = useState<string>("ALL");

  useEffect(() => {
    setSelectedDriver("ALL");
  }, [data.round]);

  if (safeClips.length === 0) return null;

  const visibleClips =
    selectedDriver === "ALL"
      ? safeClips
      : safeClips.filter((c) => c.driver === selectedDriver);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs text-gray-400">
          <Radio size={14} className="text-f1red" />
          <span>
            {data.event} · {safeClips.length} official F1 pit-wall audio clip
            {safeClips.length === 1 ? "" : "s"}
          </span>
        </div>
        <span className="text-[11px] font-mono px-2.5 py-1 rounded bg-white/5 text-gray-300 border border-white/10">
          Source: OpenF1 /v1/team_radio
        </span>
      </div>

      {/* Driver Filter Pills */}
      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => setSelectedDriver("ALL")}
          className={`px-2.5 py-1 rounded-full text-xs font-mono transition-colors border ${
            selectedDriver === "ALL"
              ? "bg-f1red text-white border-f1red"
              : "bg-black/40 text-gray-400 border-white/10 hover:text-white"
          }`}
        >
          ALL ({safeClips.length})
        </button>
        {drivers.map(([abbr, color]) => (
          <button
            key={abbr}
            type="button"
            onClick={() => setSelectedDriver(abbr)}
            className={`px-2.5 py-1 rounded-full text-xs font-mono transition-colors border inline-flex items-center gap-1.5 ${
              selectedDriver === abbr
                ? "bg-white/15 text-white border-white/30"
                : "bg-black/40 text-gray-400 border-white/10 hover:text-white"
            }`}
          >
            <span
              className="w-2 h-2 rounded-full"
              style={{ backgroundColor: color }}
            />
            {abbr}
          </button>
        ))}
      </div>

      {/* Audio Feed */}
      <div className="space-y-2.5 max-h-[380px] overflow-y-auto pr-1">
        {visibleClips.map((clip, idx) => (
          <div
            key={`${clip.driver}-${clip.date}-${idx}`}
            className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-lg bg-black/35 border border-white/5 px-3.5 py-2.5"
          >
            <div className="flex items-center gap-3 min-w-0">
              <span
                className="w-1.5 h-8 rounded-full shrink-0"
                style={{ backgroundColor: clip.color || "#888888" }}
              />
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-extrabold text-white font-mono">
                    {clip.driver}
                  </span>
                  <span className="text-xs text-gray-400 truncate">
                    {clip.team}
                  </span>
                  {clip.lap !== null && (
                    <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-white/10 text-gray-200">
                      Lap {clip.lap}
                    </span>
                  )}
                </div>
                <div className="text-[11px] font-mono text-gray-500">
                  {formatUtcClock(clip.date)}
                </div>
              </div>
            </div>

            <audio
              controls
              preload="none"
              src={clip.recording_url}
              aria-label={`Team radio clip for ${clip.driver}${clip.lap ? ` on lap ${clip.lap}` : ""}`}
              className="h-8 w-full sm:w-64 opacity-90"
            />
          </div>
        ))}
      </div>
    </div>
  );
}
