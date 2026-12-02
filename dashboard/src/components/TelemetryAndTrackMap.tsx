"use client";

import { useState, useMemo } from "react";
import { Gauge, MapPin, Zap, Flame } from "lucide-react";
import type {
  TelemetryTrackData,
  DriverTelemetry,
  TelemetrySample,
} from "../utils/fileReader";

interface TelemetryAndTrackMapProps {
  data: TelemetryTrackData;
}

/** Map speed (80 -> 340 km/h) to an RGB heat color for the track map. */
function speedToColor(speed: number): string {
  const ratio = Math.max(0, Math.min(1, (speed - 80) / 260));
  const r = Math.round(59 + ratio * 196);
  const g = Math.round(130 - ratio * 65);
  const b = Math.round(246 - ratio * 196);
  return `rgb(${r},${g},${b})`;
}

function formatLapTime(seconds: number): string {
  if (!seconds || seconds <= 0) return "—";
  const mins = Math.floor(seconds / 60);
  const secs = (seconds % 60).toFixed(3).padStart(6, "0");
  return `${mins}:${secs}`;
}

/**
 * High-contrast fallbacks for the comparison driver. Team colours repeat
 * between team-mates (both Mercedes cars are #27F4D2), so the second line
 * needs a colour that is visibly different from the primary one.
 */
const COMPARE_PALETTE = [
  "#f472b6", // pink
  "#facc15", // yellow
  "#38bdf8", // sky
  "#a78bfa", // violet
  "#fb923c", // orange
  "#4ade80", // green
  "#f87171", // red
];

function hexToRgb(hex: string): [number, number, number] | null {
  const match = /^#?([0-9a-f]{6})$/i.exec(hex.trim());
  if (!match) return null;
  const value = parseInt(match[1] ?? "", 16);
  return [(value >> 16) & 255, (value >> 8) & 255, value & 255];
}

/** Perceptually weighted RGB distance (redmean approximation). */
function colorDistance(a: string, b: string): number {
  const rgbA = hexToRgb(a);
  const rgbB = hexToRgb(b);
  if (!rgbA || !rgbB) return 0;
  const rMean = (rgbA[0] + rgbB[0]) / 2;
  const dr = rgbA[0] - rgbB[0];
  const dg = rgbA[1] - rgbB[1];
  const db = rgbA[2] - rgbB[2];
  return Math.sqrt(
    (2 + rMean / 256) * dr * dr +
      4 * dg * dg +
      (2 + (255 - rMean) / 256) * db * db
  );
}

/**
 * Keep the team colour when it is distinguishable from the primary driver;
 * otherwise pick the palette entry that is furthest from both.
 */
function comparisonColor(teamColor: string, primaryColor: string): string {
  if (colorDistance(teamColor, primaryColor) >= 140) return teamColor;
  let best: string = COMPARE_PALETTE[0] ?? "#f472b6";
  let bestScore = -1;
  for (const candidate of COMPARE_PALETTE) {
    const score = Math.min(
      colorDistance(candidate, primaryColor),
      colorDistance(candidate, teamColor)
    );
    if (score > bestScore) {
      bestScore = score;
      best = candidate;
    }
  }
  return best;
}

interface TraceLegendItem {
  code: string;
  color: string;
  dashed?: boolean;
}

function TraceLegend({ items }: { items: TraceLegendItem[] }) {
  return (
    <div className="flex items-center gap-3">
      {items.map((item) => (
        <span
          key={item.code}
          className="inline-flex items-center gap-1.5 text-[10px] font-mono text-gray-400"
        >
          <svg width="16" height="4" aria-hidden="true">
            <line
              x1="0"
              y1="2"
              x2="16"
              y2="2"
              stroke={item.color}
              strokeWidth="2.5"
              strokeDasharray={item.dashed ? "4 2" : undefined}
              strokeLinecap="round"
            />
          </svg>
          {item.code}
        </span>
      ))}
    </div>
  );
}

export function TelemetryAndTrackMap({ data }: TelemetryAndTrackMapProps) {
  const drivers = data.drivers ?? [];
  const [driverAIdx, setDriverAIdx] = useState(0);
  const [driverBIdx, setDriverBIdx] = useState(drivers.length > 1 ? 1 : 0);
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  const driverA: DriverTelemetry | null = drivers[driverAIdx] ?? null;
  const driverB: DriverTelemetry | null =
    drivers.length > 1 && driverBIdx !== driverAIdx
      ? (drivers[driverBIdx] ?? null)
      : null;

  const colorA = driverA?.color ?? "#22d3ee";
  const colorB = driverB
    ? comparisonColor(driverB.color ?? colorA, colorA)
    : (COMPARE_PALETTE[0] ?? "#f472b6");
  const legendItems: TraceLegendItem[] = driverA
    ? [
        { code: driverA.driver, color: colorA },
        ...(driverB
          ? [{ code: driverB.driver, color: colorB, dashed: true }]
          : []),
      ]
    : [];

  const trackPathD = useMemo(() => {
    if (!data.track_points || data.track_points.length === 0) return "";
    return (
      data.track_points
        .map((pt, i) => `${i === 0 ? "M" : "L"}${(pt.x * 320).toFixed(1)},${(pt.y * 320).toFixed(1)}`)
        .join(" ") + " Z"
    );
  }, [data.track_points]);

  const maxDistance = useMemo(() => {
    if (driverA && driverA.samples.length > 0) {
      return driverA.samples[driverA.samples.length - 1]?.d || data.track_length_m || 5000;
    }
    return data.track_length_m || 5000;
  }, [driverA, data.track_length_m]);

  const maxSpeed = useMemo(() => {
    const speeds = [
      ...(driverA?.samples.map((s) => s.s) ?? []),
      ...(driverB?.samples.map((s) => s.s) ?? []),
    ];
    return Math.max(320, ...speeds);
  }, [driverA, driverB]);

  const CHART_W = 680;
  const xDist = (d: number) => (d / Math.max(maxDistance, 1)) * CHART_W;

  const buildPolyline = (
    samples: TelemetrySample[],
    yAccessor: (s: TelemetrySample) => number,
    height: number
  ): string => {
    return samples
      .map((s, idx) => `${idx === 0 ? "M" : "L"}${xDist(s.d).toFixed(1)},${(height - yAccessor(s) * height).toFixed(1)}`)
      .join(" ");
  };

  const activeSampleA =
    driverA && hoverIdx !== null ? (driverA.samples[hoverIdx] ?? null) : null;
  const activeSampleB =
    driverB && hoverIdx !== null ? (driverB.samples[hoverIdx] ?? null) : null;

  const handleChartMouseMove = (e: React.MouseEvent<SVGSVGElement>) => {
    if (!driverA || driverA.samples.length === 0) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const relX = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    const idx = Math.min(
      driverA.samples.length - 1,
      Math.round(relX * (driverA.samples.length - 1))
    );
    setHoverIdx(idx);
  };

  /**
   * Shared hover overlay for every trace. Before this, only the speed chart
   * drew the vertical guide, so moving the pointer over throttle or gear moved
   * the readout without any visible cursor. The overlay draws the same dashed
   * guide plus a marker on each driver's line so all three charts stay
   * synchronised and self-explanatory.
   */
  const renderHoverOverlay = (
    chartHeight: number,
    yForA: (sample: TelemetrySample) => number,
    yForB?: (sample: TelemetrySample) => number
  ) => {
    if (!activeSampleA) return null;
    const xA = xDist(activeSampleA.d);
    return (
      <g pointerEvents="none">
        <line
          x1={xA}
          x2={xA}
          y1={0}
          y2={chartHeight}
          stroke="rgba(255,255,255,0.35)"
          strokeWidth={1}
          strokeDasharray="3 3"
        />
        <circle
          cx={xA}
          cy={yForA(activeSampleA)}
          r={3}
          fill={colorA}
          stroke="#0a0a0f"
          strokeWidth={1.5}
        />
        {activeSampleB && yForB && (
          <circle
            cx={xDist(activeSampleB.d)}
            cy={yForB(activeSampleB)}
            r={2.5}
            fill={colorB}
            stroke="#0a0a0f"
            strokeWidth={1.5}
          />
        )}
      </g>
    );
  };

  return (
    <div className="w-full space-y-5">
      {/* Header & Source Badge */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <div className="p-2 bg-cyan-500/10 rounded-lg border border-cyan-500/20">
            <Gauge size={18} className="text-cyan-400" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-white tracking-wide">
              Circuit Geometry &amp; Fastest-Lap Telemetry
            </h3>
            <p className="text-xs text-gray-500">
              {data.event} · {data.track_name} ·{" "}
              {data.track_length_m > 0 ? `${(data.track_length_m / 1000).toFixed(3)} km` : "—"}
            </p>
          </div>
        </div>

        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-mono border border-white/10 bg-black/40 text-gray-300">
          <MapPin size={12} className="text-cyan-400" />
          {data.track_source === "tum_racetrack_db"
            ? "TUM Racetrack DB"
            : "FastF1 GPS"}
        </span>
      </div>

      {/* Driver Selector + KPIs */}
      {drivers.length > 0 && driverA && (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <div className="rounded-lg bg-black/30 border border-white/5 p-3 flex flex-col gap-1.5">
            <label className="text-[10px] uppercase tracking-widest text-gray-500">
              Driver A (Primary)
            </label>
            <select
              value={driverAIdx}
              onChange={(e) => setDriverAIdx(Number(e.target.value))}
              className="bg-black/60 border border-white/10 rounded px-2 py-1 text-xs font-mono text-white"
            >
              {drivers.map((d, i) => (
                <option key={d.driver} value={i}>
                  {d.driver} · {formatLapTime(d.lap_time_s)}
                </option>
              ))}
            </select>
          </div>

          <div className="rounded-lg bg-black/30 border border-white/5 p-3 flex flex-col gap-1.5">
            <label className="text-[10px] uppercase tracking-widest text-gray-500">
              Driver B (Compare)
            </label>
            <select
              value={driverBIdx}
              onChange={(e) => setDriverBIdx(Number(e.target.value))}
              className="bg-black/60 border border-white/10 rounded px-2 py-1 text-xs font-mono text-white"
              disabled={drivers.length < 2}
            >
              {drivers.map((d, i) => (
                <option key={d.driver} value={i}>
                  {d.driver} · {formatLapTime(d.lap_time_s)}
                </option>
              ))}
            </select>
          </div>

          <div className="rounded-lg bg-black/30 border border-white/5 p-3 flex items-center gap-3">
            <Zap size={16} className="text-yellow-400 flex-shrink-0" />
            <div>
              <p className="text-[10px] uppercase tracking-widest text-gray-500">
                Top Speed ({driverA.driver})
              </p>
              <p className="text-sm font-bold font-mono text-white">
                {driverA.max_speed_kmh.toFixed(1)} km/h
              </p>
            </div>
          </div>

          <div className="rounded-lg bg-black/30 border border-white/5 p-3 flex items-center gap-3">
            <Flame size={16} className="text-orange-400 flex-shrink-0" />
            <div>
              <p className="text-[10px] uppercase tracking-widest text-gray-500">
                Full Throttle / Brake
              </p>
              <p className="text-sm font-bold font-mono text-white">
                {driverA.full_throttle_pct}% / {driverA.heavy_braking_pct}%
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Main Grid: Track Map + Telemetry Traces */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Track Map SVG */}
        <div className="lg:col-span-4 rounded-xl border border-white/5 bg-black/30 p-4 flex flex-col items-center">
          <svg
            viewBox="0 0 320 320"
            className="w-full max-w-[300px]"
            aria-label={`Circuit layout for ${data.track_name}`}
          >
            {/* Base track outline */}
            {trackPathD && (
              <path
                d={trackPathD}
                fill="none"
                stroke="rgba(255,255,255,0.16)"
                strokeWidth={9}
                strokeLinejoin="round"
                strokeLinecap="round"
              />
            )}

            {/* Speed-colored telemetry segments for Driver A */}
            {driverA &&
              driverA.samples.length > 1 &&
              driverA.samples.slice(0, -1).map((s, idx) => {
                const next = driverA.samples[idx + 1];
                if (!next || (s.x === 0 && s.y === 0)) return null;
                return (
                  <line
                    key={idx}
                    x1={s.x * 320}
                    y1={s.y * 320}
                    x2={next.x * 320}
                    y2={next.y * 320}
                    stroke={speedToColor(s.s)}
                    strokeWidth={3.2}
                    strokeLinecap="round"
                  />
                );
              })}

            {/* Fallback centerline if no telemetry XY */}
            {(!driverA || driverA.samples[0]?.x === 0) && trackPathD && (
              <path
                d={trackPathD}
                fill="none"
                stroke="#22d3ee"
                strokeWidth={2.5}
                strokeLinejoin="round"
              />
            )}

            {/* Start/Finish marker */}
            {data.track_points[0] && (
              <circle
                cx={data.track_points[0].x * 320}
                cy={data.track_points[0].y * 320}
                r={5}
                fill="#ef4444"
                stroke="#ffffff"
                strokeWidth={1.5}
              />
            )}

            {/* Hover cursor position on track */}
            {activeSampleA && (activeSampleA.x !== 0 || activeSampleA.y !== 0) && (
              <circle
                cx={activeSampleA.x * 320}
                cy={activeSampleA.y * 320}
                r={6}
                fill={colorA}
                stroke="#ffffff"
                strokeWidth={2}
              />
            )}
          </svg>

          <div className="w-full flex items-center justify-between text-[10px] text-gray-500 mt-2 px-2">
            <span>Slow (80 km/h)</span>
            <span className="h-1.5 flex-1 mx-2 rounded-full bg-gradient-to-r from-blue-500 via-purple-500 to-red-500" />
            <span>Fast (340 km/h)</span>
          </div>
        </div>

        {/* Synchronized Telemetry Traces */}
        <div className="lg:col-span-8 rounded-xl border border-white/5 bg-black/30 p-4 space-y-3">
          {driverA && driverA.samples.length > 0 ? (
            <>
              {/* Live hover readout */}
              <div className="flex flex-wrap items-center justify-between text-xs font-mono text-gray-400 border-b border-white/5 pb-2">
                <span>
                  Dist:{" "}
                  <strong className="text-white">
                    {activeSampleA ? `${activeSampleA.d.toFixed(0)} m` : "Hover trace"}
                  </strong>
                </span>
                <div className="flex gap-4">
                  <span style={{ color: colorA }}>
                    {driverA.driver}:{" "}
                    {activeSampleA
                      ? `${activeSampleA.s.toFixed(0)} km/h · Thr ${activeSampleA.t}% · G${activeSampleA.g}`
                      : formatLapTime(driverA.lap_time_s)}
                  </span>
                  {driverB && (
                    <span style={{ color: colorB }}>
                      {driverB.driver}:{" "}
                      {activeSampleB
                        ? `${activeSampleB.s.toFixed(0)} km/h · Thr ${activeSampleB.t}% · G${activeSampleB.g}`
                        : formatLapTime(driverB.lap_time_s)}
                    </span>
                  )}
                </div>
              </div>

              {/* Speed Trace */}
              <div>
                <div className="flex items-center justify-between mb-1">
                  <p className="text-[10px] uppercase tracking-widest text-gray-500">
                    Speed Trace (km/h)
                  </p>
                  <TraceLegend items={legendItems} />
                </div>
                <svg
                  viewBox={`0 0 ${CHART_W} 130`}
                  className="w-full cursor-crosshair"
                  onMouseMove={handleChartMouseMove}
                  onMouseLeave={() => setHoverIdx(null)}
                >
                  <line x1={0} x2={CHART_W} y1={65} y2={65} stroke="rgba(255,255,255,0.05)" />
                  <path
                    d={buildPolyline(driverA.samples, (s) => s.s / maxSpeed, 120)}
                    fill="none"
                    stroke={colorA}
                    strokeWidth={2.2}
                  />
                  {driverB && (
                    <path
                      d={buildPolyline(driverB.samples, (s) => s.s / maxSpeed, 120)}
                      fill="none"
                      stroke={colorB}
                      strokeWidth={1.8}
                      strokeDasharray="5 3"
                    />
                  )}
                  {renderHoverOverlay(
                    130,
                    (sample) => 120 - (sample.s / maxSpeed) * 120,
                    (sample) => 120 - (sample.s / maxSpeed) * 120
                  )}
                </svg>
              </div>

              {/* Throttle & Brake Trace */}
              <div>
                <div className="flex items-center justify-between mb-1">
                  <p className="text-[10px] uppercase tracking-widest text-gray-500">
                    Throttle (%) &amp; Brake Zones ({driverA.driver})
                  </p>
                  <TraceLegend items={legendItems} />
                </div>
                <svg
                  viewBox={`0 0 ${CHART_W} 80`}
                  className="w-full cursor-crosshair"
                  onMouseMove={handleChartMouseMove}
                  onMouseLeave={() => setHoverIdx(null)}
                >
                  {driverA.samples.map((s, idx) =>
                    s.b === 1 ? (
                      <rect
                        key={idx}
                        x={xDist(s.d)}
                        y={0}
                        width={CHART_W / driverA.samples.length + 1}
                        height={75}
                        fill="rgba(239,68,68,0.18)"
                      />
                    ) : null
                  )}
                  <path
                    d={buildPolyline(driverA.samples, (s) => s.t / 100, 72)}
                    fill="none"
                    stroke={colorA}
                    strokeWidth={2}
                  />
                  {driverB && (
                    <path
                      d={buildPolyline(driverB.samples, (s) => s.t / 100, 72)}
                      fill="none"
                      stroke={colorB}
                      strokeWidth={1.6}
                      strokeDasharray="5 3"
                    />
                  )}
                  {renderHoverOverlay(
                    80,
                    (sample) => 72 - (sample.t / 100) * 72,
                    (sample) => 72 - (sample.t / 100) * 72
                  )}
                </svg>
              </div>

              {/* Gear Trace */}
              <div>
                <div className="flex items-center justify-between mb-1">
                  <p className="text-[10px] uppercase tracking-widest text-gray-500">
                    Gear Selection (1-8)
                  </p>
                  <TraceLegend items={legendItems} />
                </div>
                <svg
                  viewBox={`0 0 ${CHART_W} 60`}
                  className="w-full cursor-crosshair"
                  onMouseMove={handleChartMouseMove}
                  onMouseLeave={() => setHoverIdx(null)}
                >
                  <path
                    d={buildPolyline(driverA.samples, (s) => s.g / 8, 54)}
                    fill="none"
                    stroke={colorA}
                    strokeWidth={1.8}
                  />
                  {driverB && (
                    <path
                      d={buildPolyline(driverB.samples, (s) => s.g / 8, 54)}
                      fill="none"
                      stroke={colorB}
                      strokeWidth={1.5}
                      strokeDasharray="5 3"
                    />
                  )}
                  {renderHoverOverlay(
                    60,
                    (sample) => 54 - (sample.g / 8) * 54,
                    (sample) => 54 - (sample.g / 8) * 54
                  )}
                </svg>
              </div>
            </>
          ) : (
            <div className="h-48 flex items-center justify-center text-sm text-gray-500 italic">
              Circuit geometry loaded. Post-race telemetry traces populate after the Grand Prix.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
