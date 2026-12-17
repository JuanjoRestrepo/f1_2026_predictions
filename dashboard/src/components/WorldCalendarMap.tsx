"use client";

import Link from "next/link";
import { useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { geoGraticule10, geoNaturalEarth1, geoPath } from "d3-geo";
import type { Feature, FeatureCollection, Geometry, LineString } from "geojson";
import { feature, mesh } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";
import worldAtlas from "world-atlas/countries-110m.json";
import {
  ChevronLeft,
  ChevronRight,
  Compass,
  Globe2,
  MapPin,
  Minus,
  Plus,
  RotateCcw,
  Route,
  ShieldAlert,
  Target,
  Trophy,
} from "lucide-react";
import type { CircuitDnaRow } from "../utils/fileReader";

interface WorldCalendarMapProps {
  circuits: CircuitDnaRow[];
}

interface DnaColorSpec {
  label: string;
  fill: string;
  ring: string;
  countryFill: string;
  countryStroke: string;
  badgeClass: string;
}

interface CameraPreset {
  id: "world" | "europe" | "americas" | "middle_east" | "asia_pacific";
  label: string;
  cx: number;
  cy: number;
  zoom: number;
}

interface CountryProps {
  name?: string;
}

interface ProjectedCircuit {
  circuit: CircuitDnaRow;
  x: number;
  y: number;
  baseX: number;
  baseY: number;
  labelAlign: "start" | "end";
  atlasCountryName: string;
}

const MAP_WIDTH = 960;
const MAP_HEIGHT = 460;
const MIN_ZOOM = 1;
const MAX_ZOOM = 7;
const ANTARCTICA_ISO_NUMERIC = "010";

const DNA_STYLES: Record<string, DnaColorSpec> = {
  position_critical: {
    label: "Position Critical",
    fill: "#f59e0b",
    ring: "rgba(245, 158, 11, 0.32)",
    countryFill: "rgba(245, 158, 11, 0.22)",
    countryStroke: "rgba(245, 158, 11, 0.65)",
    badgeClass: "text-amber-300 border-amber-500/40 bg-amber-500/15",
  },
  overtaking_friendly: {
    label: "Overtaking Friendly",
    fill: "#10b981",
    ring: "rgba(16, 185, 129, 0.32)",
    countryFill: "rgba(16, 185, 129, 0.22)",
    countryStroke: "rgba(16, 185, 129, 0.65)",
    badgeClass: "text-emerald-300 border-emerald-500/40 bg-emerald-500/15",
  },
  attrition_heavy: {
    label: "Attrition Heavy",
    fill: "#ef4444",
    ring: "rgba(239, 68, 68, 0.34)",
    countryFill: "rgba(239, 68, 68, 0.22)",
    countryStroke: "rgba(239, 68, 68, 0.65)",
    badgeClass: "text-red-300 border-red-500/40 bg-red-500/15",
  },
  balanced: {
    label: "Balanced",
    fill: "#38bdf8",
    ring: "rgba(56, 189, 248, 0.32)",
    countryFill: "rgba(56, 189, 248, 0.22)",
    countryStroke: "rgba(56, 189, 248, 0.65)",
    badgeClass: "text-sky-300 border-sky-500/40 bg-sky-500/15",
  },
};

const DEFAULT_STYLE: DnaColorSpec = {
  label: "Balanced",
  fill: "#94a3b8",
  ring: "rgba(148, 163, 184, 0.30)",
  countryFill: "rgba(148, 163, 184, 0.20)",
  countryStroke: "rgba(148, 163, 184, 0.55)",
  badgeClass: "text-gray-300 border-white/15 bg-white/5",
};

/** Maps F1 calendar country labels to Natural Earth `world-atlas` polygon names. */
const COUNTRY_NAME_ALIASES: Record<string, string> = {
  "United States": "United States of America",
  USA: "United States of America",
  UK: "United Kingdom",
  "Great Britain": "United Kingdom",
  UAE: "United Arab Emirates",
};

const CAMERA_PRESETS: CameraPreset[] = [
  { id: "world", label: "World", cx: MAP_WIDTH / 2, cy: MAP_HEIGHT / 2, zoom: 1 },
  { id: "europe", label: "Europe", cx: 500, cy: 132, zoom: 5.2 },
  { id: "americas", label: "Americas", cx: 280, cy: 235, zoom: 1.9 },
  { id: "middle_east", label: "Middle East", cx: 608, cy: 178, zoom: 5.0 },
  { id: "asia_pacific", label: "Asia-Pacific", cx: 790, cy: 268, zoom: 1.85 },
];

// Precompute Natural Earth 110m cartography once at module load so React re-renders stay O(23).
const ATLAS_TOPOLOGY = worldAtlas as unknown as Topology<{
  countries: GeometryCollection<CountryProps>;
  land: GeometryCollection;
}>;

const ALL_COUNTRIES = feature(
  ATLAS_TOPOLOGY,
  ATLAS_TOPOLOGY.objects.countries
) as FeatureCollection<Geometry, CountryProps>;

const VISIBLE_COUNTRIES: FeatureCollection<Geometry, CountryProps> = {
  type: "FeatureCollection",
  features: ALL_COUNTRIES.features.filter(
    (item) => String(item.id ?? "") !== ANTARCTICA_ISO_NUMERIC
  ),
};

const PROJECTION = geoNaturalEarth1().fitExtent(
  [
    [16, 16],
    [MAP_WIDTH - 16, MAP_HEIGHT - 16],
  ],
  VISIBLE_COUNTRIES
);

const PATH_GENERATOR = geoPath(PROJECTION);
const GRATICULE_PATH = PATH_GENERATOR(geoGraticule10()) ?? "";
const SPHERE_OUTLINE_PATH = PATH_GENERATOR({ type: "Sphere" }) ?? "";

const COUNTRY_PATHS: Array<{ id: string; name: string; d: string }> =
  VISIBLE_COUNTRIES.features
    .map((country: Feature<Geometry, CountryProps>, idx: number) => ({
      id: String(country.id ?? idx),
      name: country.properties?.name ?? "",
      d: PATH_GENERATOR(country) ?? "",
    }))
    .filter((entry) => entry.d.length > 0);

const COASTLINE_MESH_PATH =
  PATH_GENERATOR(
    mesh(
      ATLAS_TOPOLOGY,
      ATLAS_TOPOLOGY.objects.countries,
      (a, b) => a === b && String(a.id ?? "") !== ANTARCTICA_ISO_NUMERIC
    )
  ) ?? "";

function normalizeAtlasCountry(country: string | null | undefined): string {
  if (!country) return "";
  return COUNTRY_NAME_ALIASES[country] ?? country;
}

function formatDriverName(name?: string | null, id?: string | null): string {
  if (name && name.trim()) return name;
  if (!id) return "—";
  return id
    .replace(/_/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function clampCamera(cx: number, cy: number, zoom: number): { cx: number; cy: number } {
  if (zoom <= 1) {
    return { cx: MAP_WIDTH / 2, cy: MAP_HEIGHT / 2 };
  }
  const halfW = MAP_WIDTH / (2 * zoom);
  const halfH = MAP_HEIGHT / (2 * zoom);
  return {
    cx: Math.min(MAP_WIDTH - halfW, Math.max(halfW, cx)),
    cy: Math.min(MAP_HEIGHT - halfH, Math.max(halfH, cy)),
  };
}

function buildGeodesicLegPath(from: CircuitDnaRow, to: CircuitDnaRow): string {
  if (
    typeof from.longitude !== "number" ||
    typeof from.latitude !== "number" ||
    typeof to.longitude !== "number" ||
    typeof to.latitude !== "number"
  ) {
    return "";
  }
  const line: LineString = {
    type: "LineString",
    coordinates: [
      [from.longitude, from.latitude],
      [to.longitude, to.latitude],
    ],
  };
  return PATH_GENERATOR(line) ?? "";
}

export function WorldCalendarMap({ circuits }: WorldCalendarMapProps) {
  // Always sort chronologically by round so season route legs follow R01 -> R23.
  const mappable = useMemo(
    () =>
      circuits
        .filter(
          (c) =>
            typeof c.latitude === "number" &&
            typeof c.longitude === "number" &&
            !Number.isNaN(c.latitude) &&
            !Number.isNaN(c.longitude)
        )
        .sort((a, b) => a.round - b.round),
    [circuits]
  );

  const [selectedRound, setSelectedRound] = useState<number>(
    () => mappable[mappable.length - 1]?.round ?? mappable[0]?.round ?? 1
  );
  const [signatureFilter, setSignatureFilter] = useState<string | null>(null);
  const [showRoute, setShowRoute] = useState<boolean>(true);
  const [activePreset, setActivePreset] = useState<CameraPreset["id"] | "custom">("world");
  const [camera, setCamera] = useState<{ cx: number; cy: number; zoom: number }>({
    cx: MAP_WIDTH / 2,
    cy: MAP_HEIGHT / 2,
    zoom: 1,
  });
  const [isDragging, setIsDragging] = useState<boolean>(false);

  const svgRef = useRef<SVGSVGElement | null>(null);
  const dragOriginRef = useRef<{
    pointerId: number;
    clientX: number;
    clientY: number;
    startCx: number;
    startCy: number;
  } | null>(null);

  const hostCountrySet = useMemo(() => {
    const hosts = new Set<string>();
    for (const c of mappable) {
      const normalized = normalizeAtlasCountry(c.country);
      if (normalized) hosts.add(normalized);
    }
    return hosts;
  }, [mappable]);

  const projectedAll = useMemo<ProjectedCircuit[]>(() => {
    const coordCount = new Map<string, number>();
    const coordSeen = new Map<string, number>();

    for (const c of mappable) {
      const key = `${c.latitude?.toFixed(2)},${c.longitude?.toFixed(2)}`;
      coordCount.set(key, (coordCount.get(key) ?? 0) + 1);
    }

    const items: ProjectedCircuit[] = [];
    for (const c of mappable) {
      const pt = PROJECTION([c.longitude!, c.latitude!]);
      if (!pt) continue;
      const [baseX, baseY] = pt;
      const key = `${c.latitude?.toFixed(2)},${c.longitude?.toFixed(2)}`;
      const totalAtSpot = coordCount.get(key) ?? 1;
      const indexAtSpot = coordSeen.get(key) ?? 0;
      coordSeen.set(key, indexAtSpot + 1);

      // Slightly separate co-located rounds (e.g., dual Spanish venues) so both stay clickable.
      const offsetX =
        totalAtSpot > 1 ? (indexAtSpot - (totalAtSpot - 1) / 2) * (9.5 / camera.zoom) : 0;

      items.push({
        circuit: c,
        x: baseX + offsetX,
        y: baseY,
        baseX,
        baseY,
        labelAlign: totalAtSpot > 1 && indexAtSpot === 0 ? "end" : "start",
        atlasCountryName: normalizeAtlasCountry(c.country),
      });
    }
    return items;
  }, [mappable, camera.zoom]);

  const routeLegs = useMemo(() => {
    const legs: Array<{ fromRound: number; toRound: number; d: string }> = [];
    for (let i = 1; i < mappable.length; i += 1) {
      const prev = mappable[i - 1];
      const curr = mappable[i];
      if (!prev || !curr) continue;
      const d = buildGeodesicLegPath(prev, curr);
      if (d) {
        legs.push({ fromRound: prev.round, toRound: curr.round, d });
      }
    }
    return legs;
  }, [mappable]);

  if (mappable.length === 0) return null;

  const visible = signatureFilter
    ? projectedAll.filter(
        (item) => (item.circuit.modern_dna_signature ?? "balanced") === signatureFilter
      )
    : projectedAll;

  const activeProjected =
    visible.find((item) => item.circuit.round === selectedRound) ??
    projectedAll.find((item) => item.circuit.round === selectedRound) ??
    visible[0] ??
    projectedAll[0];

  const active = activeProjected?.circuit;
  const activeStyle =
    DNA_STYLES[active?.modern_dna_signature ?? "balanced"] ?? DEFAULT_STYLE;
  const activeCountryName = activeProjected?.atlasCountryName ?? "";

  const activeIndex = mappable.findIndex((c) => c.round === active?.round);
  const prevCircuit = activeIndex > 0 ? mappable[activeIndex - 1] : null;
  const nextCircuit =
    activeIndex >= 0 && activeIndex < mappable.length - 1
      ? mappable[activeIndex + 1]
      : null;

  const invScale = 1 / camera.zoom;
  const mapTransform = `translate(${MAP_WIDTH / 2}, ${MAP_HEIGHT / 2}) scale(${camera.zoom}) translate(${-camera.cx}, ${-camera.cy})`;

  // Compute screen-space SVG coordinates for the active callout pill so it never clips or distorts.
  const activeScreenPt = activeProjected
    ? {
        x: MAP_WIDTH / 2 + (activeProjected.x - camera.cx) * camera.zoom,
        y: MAP_HEIGHT / 2 + (activeProjected.y - camera.cy) * camera.zoom,
      }
    : null;

  const calloutLabel = active
    ? `R${active.round.toString().padStart(2, "0")} · ${active.locality ?? active.country ?? active.event_name}`
    : "";
  const calloutWidth = Math.max(96, calloutLabel.length * 6.9 + 22);
  const calloutHeight = 26;
  const calloutVisible =
    activeScreenPt !== null &&
    activeScreenPt.x >= -12 &&
    activeScreenPt.x <= MAP_WIDTH + 12 &&
    activeScreenPt.y >= -12 &&
    activeScreenPt.y <= MAP_HEIGHT + 12;

  const calloutAnchor = activeScreenPt
    ? (() => {
        const placeBelow = activeScreenPt.y < 52;
        const clampedX = Math.min(
          MAP_WIDTH - calloutWidth / 2 - 10,
          Math.max(calloutWidth / 2 + 10, activeScreenPt.x)
        );
        const boxY = placeBelow
          ? activeScreenPt.y + 16
          : activeScreenPt.y - calloutHeight - 16;
        return {
          boxX: clampedX - calloutWidth / 2,
          boxY: Math.min(MAP_HEIGHT - calloutHeight - 10, Math.max(10, boxY)),
          labelX: clampedX,
          labelY:
            Math.min(MAP_HEIGHT - calloutHeight - 10, Math.max(10, boxY)) + 16.5,
          stemEndY: placeBelow
            ? Math.min(MAP_HEIGHT - calloutHeight - 10, Math.max(10, boxY))
            : Math.min(MAP_HEIGHT - calloutHeight - 10, Math.max(10, boxY)) + calloutHeight,
        };
      })()
    : null;

  const applyPreset = (preset: CameraPreset) => {
    setActivePreset(preset.id);
    setCamera({ cx: preset.cx, cy: preset.cy, zoom: preset.zoom });
  };

  const adjustZoom = (factor: number) => {
    setActivePreset("custom");
    setCamera((prev) => {
      const nextZoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, Number((prev.zoom * factor).toFixed(2))));
      const clamped = clampCamera(prev.cx, prev.cy, nextZoom);
      return { cx: clamped.cx, cy: clamped.cy, zoom: nextZoom };
    });
  };

  const resetCamera = () => {
    const worldPreset = CAMERA_PRESETS[0]!;
    applyPreset(worldPreset);
  };

  const handlePointerDown = (event: PointerEvent<SVGSVGElement>) => {
    if (camera.zoom <= 1 || event.button !== 0) return;
    // Allow pin clicks without hijacking pointer events.
    if ((event.target as Element | null)?.closest("[data-circuit-pin='true']")) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    dragOriginRef.current = {
      pointerId: event.pointerId,
      clientX: event.clientX,
      clientY: event.clientY,
      startCx: camera.cx,
      startCy: camera.cy,
    };
    setIsDragging(true);
    setActivePreset("custom");
  };

  const handlePointerMove = (event: PointerEvent<SVGSVGElement>) => {
    const origin = dragOriginRef.current;
    const svg = svgRef.current;
    if (!origin || !svg) return;
    const rect = svg.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;

    const dxSvg = ((event.clientX - origin.clientX) / rect.width) * MAP_WIDTH;
    const dySvg = ((event.clientY - origin.clientY) / rect.height) * MAP_HEIGHT;
    const next = clampCamera(
      origin.startCx - dxSvg / camera.zoom,
      origin.startCy - dySvg / camera.zoom,
      camera.zoom
    );
    setCamera((prev) => ({ ...prev, cx: next.cx, cy: next.cy }));
  };

  const handlePointerEnd = (event: PointerEvent<SVGSVGElement>) => {
    const origin = dragOriginRef.current;
    if (!origin || origin.pointerId !== event.pointerId) return;
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
    dragOriginRef.current = null;
    setIsDragging(false);
  };

  const handlePinKeyDown = (event: KeyboardEvent<SVGGElement>, round: number) => {
    if (event.key === "Enter") {
      setSelectedRound(round);
    } else if (event.key === " ") {
      event.preventDefault();
    }
  };

  const handlePinKeyUp = (event: KeyboardEvent<SVGGElement>, round: number) => {
    if (event.key === " ") {
      setSelectedRound(round);
    }
  };

  return (
    <div className="rounded-2xl bg-f1dark border border-gray-800 p-5 sm:p-6 shadow-2xl">
      {/* Header + DNA Signature Filter Controls */}
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 mb-5">
        <div>
          <div className="inline-flex items-center gap-2 text-xs font-mono tracking-wider text-f1red mb-1">
            <Globe2 size={14} aria-hidden="true" />
            Global Circuit DNA
          </div>
          <h2 className="text-2xl font-bold text-white tracking-tight">
            World Championship Circuit Intelligence
          </h2>
          <p className="text-sm text-gray-400 mt-0.5 max-w-2xl">
            Inspect all {mappable.length} championship venues by regional view or circuit profile. Select any pin to review hybrid-era pole conversion, attrition, and dominant winners.
          </p>
        </div>

        <div className="flex flex-wrap gap-2" role="group" aria-label="Filter circuits by DNA profile">
          <button
            type="button"
            aria-pressed={signatureFilter === null}
            onClick={() => setSignatureFilter(null)}
            className={`px-3 py-1.5 min-h-8 rounded-full text-xs font-mono border transition-colors focus-visible:outline-2 focus-visible:outline-white focus-visible:outline-offset-2 ${
              signatureFilter === null
                ? "bg-white/15 text-white border-white/35"
                : "bg-black/30 text-gray-400 border-gray-800 hover:border-gray-600 hover:text-gray-200"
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
                aria-pressed={isActive}
                onClick={() => setSignatureFilter(isActive ? null : key)}
                className={`px-3 py-1.5 min-h-8 rounded-full text-xs font-mono border flex items-center gap-1.5 transition-colors focus-visible:outline-2 focus-visible:outline-white focus-visible:outline-offset-2 ${
                  isActive
                    ? spec.badgeClass
                    : "bg-black/30 text-gray-400 border-gray-800 hover:border-gray-600 hover:text-gray-200"
                }`}
              >
                <span
                  className="w-2 h-2 rounded-full shrink-0"
                  style={{ backgroundColor: spec.fill }}
                  aria-hidden="true"
                />
                {spec.label} ({count})
              </button>
            );
          })}
        </div>
      </div>

      {/* Regional Camera Toolbar + Zoom & Route Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div
          className="flex flex-wrap items-center gap-1.5"
          role="group"
          aria-label="Map region focus"
        >
          <span className="inline-flex items-center gap-1 text-xs text-gray-400 mr-1">
            <Compass size={13} className="text-gray-500" aria-hidden="true" />
            Region:
          </span>
          {CAMERA_PRESETS.map((preset) => {
            const isSelected = activePreset === preset.id;
            return (
              <button
                key={preset.id}
                type="button"
                aria-pressed={isSelected}
                onClick={() => applyPreset(preset)}
                className={`px-2.5 py-1 min-h-7 rounded-md text-xs font-medium border transition-colors focus-visible:outline-2 focus-visible:outline-white focus-visible:outline-offset-2 ${
                  isSelected
                    ? "bg-f1red/20 text-white border-f1red/60"
                    : "bg-black/30 text-gray-400 border-white/10 hover:border-white/25 hover:text-gray-200"
                }`}
              >
                {preset.label}
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            aria-pressed={showRoute}
            onClick={() => setShowRoute((prev) => !prev)}
            className={`px-2.5 py-1 min-h-7 rounded-md text-xs font-medium border inline-flex items-center gap-1.5 transition-colors focus-visible:outline-2 focus-visible:outline-white focus-visible:outline-offset-2 ${
              showRoute
                ? "bg-white/10 text-white border-white/25"
                : "bg-black/30 text-gray-400 border-white/10 hover:border-white/25 hover:text-gray-200"
            }`}
          >
            <Route size={13} aria-hidden="true" />
            Season route
          </button>

          <div
            className="inline-flex items-center rounded-md border border-white/10 bg-black/40 overflow-hidden"
            role="group"
            aria-label="Map zoom controls"
          >
            <button
              type="button"
              onClick={() => adjustZoom(1.4)}
              disabled={camera.zoom >= MAX_ZOOM}
              aria-label="Zoom in map"
              className="px-2 py-1 min-w-7 min-h-7 text-gray-300 hover:bg-white/10 hover:text-white disabled:opacity-35 disabled:hover:bg-transparent transition-colors focus-visible:outline-2 focus-visible:outline-white focus-visible:outline-offset-[-2px]"
            >
              <Plus size={14} aria-hidden="true" />
            </button>
            <span className="px-2 text-[11px] font-mono text-gray-400 border-x border-white/10 select-none">
              {camera.zoom.toFixed(1)}×
            </span>
            <button
              type="button"
              onClick={() => adjustZoom(1 / 1.4)}
              disabled={camera.zoom <= MIN_ZOOM}
              aria-label="Zoom out map"
              className="px-2 py-1 min-w-7 min-h-7 text-gray-300 hover:bg-white/10 hover:text-white disabled:opacity-35 disabled:hover:bg-transparent transition-colors focus-visible:outline-2 focus-visible:outline-white focus-visible:outline-offset-[-2px]"
            >
              <Minus size={14} aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={resetCamera}
              disabled={camera.zoom === 1 && activePreset === "world"}
              aria-label="Reset map view"
              className="px-2 py-1 min-w-7 min-h-7 text-gray-300 border-l border-white/10 hover:bg-white/10 hover:text-white disabled:opacity-35 disabled:hover:bg-transparent transition-colors focus-visible:outline-2 focus-visible:outline-white focus-visible:outline-offset-[-2px]"
            >
              <RotateCcw size={13} aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        {/* Natural Earth Vector Cartography Canvas */}
        <figure className="lg:col-span-8 relative rounded-xl bg-[#070a12] border border-white/10 overflow-hidden shadow-inner flex flex-col justify-between">
          <svg
            ref={svgRef}
            viewBox={`0 0 ${MAP_WIDTH} ${MAP_HEIGHT}`}
            className={`w-full h-auto block select-none ${
              camera.zoom > 1
                ? isDragging
                  ? "cursor-grabbing touch-none"
                  : "cursor-grab touch-pan-y"
                : "touch-pan-y"
            }`}
            role="img"
            aria-label="Interactive 2026 Formula 1 World Calendar Circuit DNA Map"
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerEnd}
            onPointerCancel={handlePointerEnd}
          >
            <defs>
              <radialGradient id="f1-ocean-gradient" cx="50%" cy="46%" r="65%">
                <stop offset="0%" stopColor="#101827" />
                <stop offset="65%" stopColor="#090e18" />
                <stop offset="100%" stopColor="#05070d" />
              </radialGradient>
              <filter id="f1-pin-glow" x="-60%" y="-60%" width="220%" height="220%">
                <feGaussianBlur stdDeviation="2.5" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
              <clipPath id="f1-map-frame-clip">
                <rect x={0} y={0} width={MAP_WIDTH} height={MAP_HEIGHT} />
              </clipPath>
            </defs>

            {/* Ocean canvas */}
            <rect
              x={0}
              y={0}
              width={MAP_WIDTH}
              height={MAP_HEIGHT}
              fill="url(#f1-ocean-gradient)"
            />

            {/* Zoomable & pannable Natural Earth map layer */}
            <g clipPath="url(#f1-map-frame-clip)">
              <g
                transform={mapTransform}
                className={
                  isDragging
                    ? ""
                    : "transition-transform duration-500 ease-out motion-reduce:transition-none"
                }
              >
                {/* Spherical projection boundary + geodesic graticule */}
                {SPHERE_OUTLINE_PATH && (
                  <path
                    d={SPHERE_OUTLINE_PATH}
                    fill="rgba(15, 23, 42, 0.35)"
                    stroke="rgba(148, 163, 184, 0.14)"
                    strokeWidth={0.9 * invScale}
                  />
                )}
                {GRATICULE_PATH && (
                  <path
                    d={GRATICULE_PATH}
                    fill="none"
                    stroke="rgba(148, 163, 184, 0.08)"
                    strokeWidth={0.6 * invScale}
                    strokeDasharray={`${3 * invScale} ${4 * invScale}`}
                  />
                )}

                {/* Natural Earth 110m Country Polygons */}
                <g aria-hidden="true">
                  {COUNTRY_PATHS.map((country) => {
                    const isSelectedHost =
                      activeCountryName.length > 0 && country.name === activeCountryName;
                    const isSeasonHost = hostCountrySet.has(country.name);
                    return (
                      <path
                        key={country.id}
                        d={country.d}
                        fill={
                          isSelectedHost
                            ? activeStyle.countryFill
                            : isSeasonHost
                              ? "#222b3e"
                              : "#171d2a"
                        }
                        stroke={
                          isSelectedHost
                            ? activeStyle.countryStroke
                            : isSeasonHost
                              ? "rgba(148, 163, 184, 0.32)"
                              : "rgba(148, 163, 184, 0.18)"
                        }
                        strokeWidth={(isSelectedHost ? 1.15 : 0.6) * invScale}
                        className="transition-colors duration-200 motion-reduce:transition-none"
                      />
                    );
                  })}

                  {/* Crisp outer coastline definition */}
                  {COASTLINE_MESH_PATH && (
                    <path
                      d={COASTLINE_MESH_PATH}
                      fill="none"
                      stroke="rgba(203, 213, 225, 0.24)"
                      strokeWidth={0.75 * invScale}
                      strokeLinejoin="round"
                    />
                  )}
                </g>

                {/* True geodesic great-circle season flight arcs (sorted R01 -> R23) */}
                {showRoute && (
                  <g aria-hidden="true">
                    {routeLegs.map((leg) => {
                      const isActiveArrival = active?.round === leg.toRound;
                      return (
                        <path
                          key={`${leg.fromRound}-${leg.toRound}`}
                          d={leg.d}
                          fill="none"
                          stroke={
                            isActiveArrival
                              ? "#e10600"
                              : "rgba(226, 232, 240, 0.16)"
                          }
                          strokeWidth={(isActiveArrival ? 2.1 : 1.0) * invScale}
                          strokeDasharray={
                            isActiveArrival
                              ? undefined
                              : `${3.5 * invScale} ${4 * invScale}`
                          }
                          strokeLinecap="round"
                        />
                      );
                    })}
                  </g>
                )}

                {/* Interactive Circuit Pins */}
                {visible.map(({ circuit, x, y, labelAlign }) => {
                  const spec =
                    DNA_STYLES[circuit.modern_dna_signature ?? "balanced"] ??
                    DEFAULT_STYLE;
                  const isSelected = active?.round === circuit.round;
                  const showMicroBadge = camera.zoom >= 3 && !isSelected;

                  return (
                    <g
                      key={circuit.round}
                      data-circuit-pin="true"
                      role="button"
                      tabIndex={0}
                      aria-pressed={isSelected}
                      aria-label={`Round ${circuit.round}, ${circuit.event_name}, ${circuit.locality ?? circuit.country ?? ""} — ${spec.label}`}
                      className="cursor-pointer outline-none focus-visible:[&_.pin-focus-ring]:opacity-100"
                      onMouseEnter={() => setSelectedRound(circuit.round)}
                      onClick={() => setSelectedRound(circuit.round)}
                      onKeyDown={(e) => handlePinKeyDown(e, circuit.round)}
                      onKeyUp={(e) => handlePinKeyUp(e, circuit.round)}
                    >
                      {/* Accessible hit target (>= 24px equivalent in SVG viewport) */}
                      <circle
                        cx={x}
                        cy={y}
                        r={12 * invScale}
                        fill="transparent"
                      />

                      {/* Keyboard focus ring */}
                      <circle
                        className="pin-focus-ring opacity-0"
                        cx={x}
                        cy={y}
                        r={11.5 * invScale}
                        fill="none"
                        stroke="#ffffff"
                        strokeWidth={1.8 * invScale}
                      />

                      {/* Ambient radar halo */}
                      <circle
                        cx={x}
                        cy={y}
                        r={(isSelected ? 12.5 : 7.5) * invScale}
                        fill={spec.ring}
                      />

                      {/* Crisp outer targeting ring for active circuit */}
                      {isSelected && (
                        <circle
                          cx={x}
                          cy={y}
                          r={8.5 * invScale}
                          fill="none"
                          stroke={spec.fill}
                          strokeWidth={1.4 * invScale}
                          strokeOpacity={0.9}
                        />
                      )}

                      {/* Core circuit marker */}
                      <circle
                        cx={x}
                        cy={y}
                        r={(isSelected ? 5.2 : 3.8) * invScale}
                        fill={spec.fill}
                        stroke="#070a12"
                        strokeWidth={1.5 * invScale}
                        filter={isSelected ? "url(#f1-pin-glow)" : undefined}
                      />

                      {/* Compact round badge when zoomed into dense regions (Europe / Middle East) */}
                      {showMicroBadge && (
                        <text
                          x={x + (labelAlign === "end" ? -7 : 7) * invScale}
                          y={y + 3.2 * invScale}
                          textAnchor={labelAlign}
                          fill="#cbd5e1"
                          fontSize={9.5 * invScale}
                          fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                          fontWeight="600"
                          paintOrder="stroke"
                          stroke="#070a12"
                          strokeWidth={2.5 * invScale}
                          className="pointer-events-none"
                        >
                          R{circuit.round.toString().padStart(2, "0")}
                        </text>
                      )}
                    </g>
                  );
                })}
              </g>
            </g>

            {/* Fixed-scale viewport-clamped active circuit callout pill */}
            {active && activeScreenPt && calloutAnchor && calloutVisible && (
              <g className="pointer-events-none" aria-hidden="true">
                <line
                  x1={activeScreenPt.x}
                  y1={activeScreenPt.y}
                  x2={calloutAnchor.labelX}
                  y2={calloutAnchor.stemEndY}
                  stroke={activeStyle.fill}
                  strokeWidth={1.2}
                  strokeOpacity={0.75}
                />
                <rect
                  x={calloutAnchor.boxX}
                  y={calloutAnchor.boxY}
                  width={calloutWidth}
                  height={calloutHeight}
                  rx={6}
                  fill="rgba(7, 10, 18, 0.94)"
                  stroke={activeStyle.fill}
                  strokeWidth={1.1}
                />
                <text
                  x={calloutAnchor.labelX}
                  y={calloutAnchor.labelY}
                  textAnchor="middle"
                  fill="#f8fafc"
                  fontSize="11.5"
                  fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                  fontWeight="700"
                >
                  {calloutLabel}
                </text>
              </g>
            )}
          </svg>

          <figcaption className="px-4 py-2 border-t border-white/5 bg-black/40 flex flex-wrap items-center justify-between gap-2 text-[11px] text-gray-400">
            <span>
              Natural Earth projection · Host countries highlighted ·{" "}
              {camera.zoom > 1
                ? "Drag map to pan or reset zoom"
                : "Select a region preset to separate European or Middle East venues"}
            </span>
            {showRoute && active && prevCircuit && (
              <span className="font-mono text-gray-300">
                Active leg: R{prevCircuit.round.toString().padStart(2, "0")} {prevCircuit.locality} → R
                {active.round.toString().padStart(2, "0")} {active.locality}
              </span>
            )}
          </figcaption>
        </figure>

        {/* Selected Circuit Intelligence Card */}
        {active && (
          <div className="lg:col-span-4 rounded-xl bg-black/40 border border-white/10 p-5 flex flex-col justify-between gap-4">
            <div className="space-y-4">
              {/* Round Stepper Header */}
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-mono tracking-wider text-gray-400">
                  Round {active.round.toString().padStart(2, "0")} of {mappable.length} ·{" "}
                  {active.race_date}
                </span>
                <div className="inline-flex items-center gap-1">
                  <button
                    type="button"
                    disabled={!prevCircuit}
                    onClick={() => prevCircuit && setSelectedRound(prevCircuit.round)}
                    aria-label={
                      prevCircuit
                        ? `Previous round: ${prevCircuit.event_name}`
                        : "No previous round"
                    }
                    className="p-1.5 min-w-7 min-h-7 rounded-md border border-white/10 bg-f1dark text-gray-300 hover:border-white/30 hover:text-white disabled:opacity-30 transition-colors focus-visible:outline-2 focus-visible:outline-white focus-visible:outline-offset-2"
                  >
                    <ChevronLeft size={14} aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    disabled={!nextCircuit}
                    onClick={() => nextCircuit && setSelectedRound(nextCircuit.round)}
                    aria-label={
                      nextCircuit
                        ? `Next round: ${nextCircuit.event_name}`
                        : "No next round"
                    }
                    className="p-1.5 min-w-7 min-h-7 rounded-md border border-white/10 bg-f1dark text-gray-300 hover:border-white/30 hover:text-white disabled:opacity-30 transition-colors focus-visible:outline-2 focus-visible:outline-white focus-visible:outline-offset-2"
                  >
                    <ChevronRight size={14} aria-hidden="true" />
                  </button>
                </div>
              </div>

              <div>
                <h3 className="text-xl font-bold text-white leading-snug">
                  {active.event_name}
                </h3>
                <p className="text-xs text-gray-400 flex items-center gap-1.5 mt-1">
                  <MapPin size={12} className="text-f1red shrink-0" aria-hidden="true" />
                  <span>
                    {active.circuit_name ?? active.circuit_id} ({active.locality},{" "}
                    {active.country})
                  </span>
                </p>
              </div>

              <div
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold tracking-wide border ${activeStyle.badgeClass}`}
              >
                <span
                  className="w-1.5 h-1.5 rounded-full"
                  style={{ backgroundColor: activeStyle.fill }}
                  aria-hidden="true"
                />
                {activeStyle.label}
              </div>

              <div className="grid grid-cols-3 gap-2.5 pt-1">
                <div className="rounded-lg bg-f1dark border border-white/5 p-3">
                  <div className="flex items-center gap-1 text-[10px] tracking-wide text-gray-400">
                    <Target size={11} className="text-amber-400" aria-hidden="true" />
                    Pole→Win
                  </div>
                  <div className="text-base font-bold text-white font-mono mt-1">
                    {active.modern_pole_win_rate !== null
                      ? `${Math.round(active.modern_pole_win_rate * 100)}%`
                      : "—"}
                  </div>
                </div>
                <div className="rounded-lg bg-f1dark border border-white/5 p-3">
                  <div className="flex items-center gap-1 text-[10px] tracking-wide text-gray-400">
                    <ShieldAlert size={11} className="text-red-400" aria-hidden="true" />
                    DNF Rate
                  </div>
                  <div className="text-base font-bold text-white font-mono mt-1">
                    {active.modern_dnf_rate !== null
                      ? `${Math.round(active.modern_dnf_rate * 100)}%`
                      : "—"}
                  </div>
                </div>
                <div className="rounded-lg bg-f1dark border border-white/5 p-3">
                  <div className="flex items-center gap-1 text-[10px] tracking-wide text-gray-400">
                    <Trophy size={11} className="text-yellow-400" aria-hidden="true" />
                    Races
                  </div>
                  <div className="text-base font-bold text-white font-mono mt-1">
                    {active.modern_races_held ?? "—"}
                  </div>
                </div>
              </div>

              <div className="rounded-lg bg-f1dark border border-white/5 px-3.5 py-2.5 text-xs flex items-center justify-between gap-2">
                <span className="text-gray-400">Hybrid-Era Top Winner</span>
                <span className="font-semibold text-white text-right">
                  {formatDriverName(
                    active.modern_top_winner_driver_name,
                    active.modern_top_winner_driver_id
                  )}
                  {active.modern_top_winner_driver_wins
                    ? ` (${active.modern_top_winner_driver_wins}W)`
                    : ""}
                </span>
              </div>
            </div>

            <Link
              href={`/race/${active.round}`}
              className="w-full py-2.5 px-4 bg-f1red hover:bg-red-700 text-white font-bold text-sm rounded-lg flex items-center justify-center gap-1.5 transition-colors focus-visible:outline-2 focus-visible:outline-white focus-visible:outline-offset-2"
            >
              Open Race Intelligence <ChevronRight size={16} aria-hidden="true" />
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
