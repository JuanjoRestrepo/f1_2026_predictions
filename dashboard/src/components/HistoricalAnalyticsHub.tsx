import React, { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Award, Crown, Flame, Trophy } from "lucide-react";
import type {
  ConstructorDominanceRow,
  DriverDominanceRow,
  HistoricalConstructorStandingRow,
  HistoricalDriverStandingRow,
} from "../utils/fileReader";

interface HistoricalAnalyticsHubProps {
  driverStandings: HistoricalDriverStandingRow[];
  constructorStandings: HistoricalConstructorStandingRow[];
  driverDominance: DriverDominanceRow[];
  constructorDominance: ConstructorDominanceRow[];
}

type HubTab = "standings" | "dominance" | "rivalries";
type EntityScope = "drivers" | "constructors";
type DominanceMetric = "greatness_score" | "era_adjusted_dominance_index";
type RivalryMetric = "standing" | "points_share_pct";

const RIVALRY_PRESETS: Array<{
  label: string;
  drivers: string[];
  fromSeason: number;
}> = [
  {
    label: "Verstappen vs Hamilton",
    drivers: ["max_verstappen", "hamilton"],
    fromSeason: 2015,
  },
  {
    label: "Senna vs Prost",
    drivers: ["senna", "prost"],
    fromSeason: 1984,
  },
  {
    label: "Schumacher vs Alonso",
    drivers: ["michael_schumacher", "alonso"],
    fromSeason: 2001,
  },
  {
    label: "Russell vs Norris vs Leclerc",
    drivers: ["russell", "norris", "leclerc"],
    fromSeason: 2019,
  },
];

const SERIES_COLORS = ["#E10600", "#27F4D2", "#FF8000", "#64C4FF"];

function normalizeTeamName(name: string | null | undefined): string {
  if (!name) return "—";
  return name.replace(/\bMclaren\b/gi, "McLaren");
}

export const HistoricalAnalyticsHub: React.FC<HistoricalAnalyticsHubProps> = ({
  driverStandings,
  constructorStandings,
  driverDominance,
  constructorDominance,
}) => {
  const seasons = useMemo(() => {
    const uniq = new Set<number>();
    for (const r of driverStandings) uniq.add(r.season);
    for (const r of constructorStandings) uniq.add(r.season);
    return Array.from(uniq).sort((a, b) => b - a);
  }, [driverStandings, constructorStandings]);

  const [activeTab, setActiveTab] = useState<HubTab>("standings");
  const [entityScope, setEntityScope] = useState<EntityScope>("drivers");
  const [selectedSeason, setSelectedSeason] = useState<number>(
    seasons[0] ?? 2026
  );
  const [dominanceMetric, setDominanceMetric] =
    useState<DominanceMetric>("greatness_score");
  const [rivalryDrivers, setRivalryDrivers] = useState<string[]>([
    "max_verstappen",
    "hamilton",
  ]);
  const [rivalryFromSeason, setRivalryFromSeason] = useState<number>(2015);
  const [rivalryMetric, setRivalryMetric] = useState<RivalryMetric>("standing");

  const seasonDrivers = useMemo(
    () =>
      driverStandings
        .filter((r) => r.season === selectedSeason)
        .sort((a, b) => a.standing - b.standing),
    [driverStandings, selectedSeason]
  );

  const seasonConstructors = useMemo(
    () =>
      constructorStandings
        .filter((r) => r.season === selectedSeason)
        .sort((a, b) => a.standing - b.standing),
    [constructorStandings, selectedSeason]
  );

  const rankedDrivers = useMemo(
    () =>
      [...driverDominance]
        .sort((a, b) => b[dominanceMetric] - a[dominanceMetric])
        .slice(0, 15),
    [driverDominance, dominanceMetric]
  );

  const rankedConstructors = useMemo(
    () =>
      [...constructorDominance]
        .sort((a, b) => b[dominanceMetric] - a[dominanceMetric])
        .slice(0, 15),
    [constructorDominance, dominanceMetric]
  );

  const rivalryChartData = useMemo(() => {
    const bySeason = new Map<number, Record<string, number | string>>();
    const nameMap = new Map<string, string>();
    for (const row of driverStandings) {
      if (
        !rivalryDrivers.includes(row.driver_id) ||
        row.season < rivalryFromSeason
      ) {
        continue;
      }
      nameMap.set(row.driver_id, row.full_name);
      const bucket = bySeason.get(row.season) ?? { season: row.season };
      bucket[row.driver_id] =
        rivalryMetric === "standing" ? row.standing : row.points_share_pct;
      bySeason.set(row.season, bucket);
    }
    const rows = Array.from(bySeason.values()).sort(
      (a, b) => Number(a.season) - Number(b.season)
    );
    return { rows, nameMap };
  }, [driverStandings, rivalryDrivers, rivalryFromSeason, rivalryMetric]);

  const hasData =
    driverStandings.length > 0 ||
    constructorStandings.length > 0 ||
    driverDominance.length > 0;

  return (
    <div className="space-y-8">
      {/* Primary View Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-gray-800 pb-4">
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setActiveTab("standings")}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition ${
              activeTab === "standings"
                ? "bg-f1red text-white shadow-lg shadow-f1red/20"
                : "bg-gray-900 text-gray-400 border border-gray-800 hover:text-white"
            }`}
          >
            <Trophy size={16} />
            Season Standings (1950–2026)
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("dominance")}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition ${
              activeTab === "dominance"
                ? "bg-f1red text-white shadow-lg shadow-f1red/20"
                : "bg-gray-900 text-gray-400 border border-gray-800 hover:text-white"
            }`}
          >
            <Crown size={16} />
            All-Time Hall of Fame
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("rivalries")}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition ${
              activeTab === "rivalries"
                ? "bg-f1red text-white shadow-lg shadow-f1red/20"
                : "bg-gray-900 text-gray-400 border border-gray-800 hover:text-white"
            }`}
          >
            <Flame size={16} />
            Head-to-Head Rivalries
          </button>
        </div>

        {activeTab !== "rivalries" && (
          <div className="inline-flex rounded-lg bg-gray-900 border border-gray-800 p-1">
            <button
              type="button"
              onClick={() => setEntityScope("drivers")}
              className={`px-3 py-1 rounded-md text-xs font-mono uppercase transition ${
                entityScope === "drivers"
                  ? "bg-white text-black font-bold"
                  : "text-gray-400 hover:text-white"
              }`}
            >
              Drivers (WDC)
            </button>
            <button
              type="button"
              onClick={() => setEntityScope("constructors")}
              className={`px-3 py-1 rounded-md text-xs font-mono uppercase transition ${
                entityScope === "constructors"
                  ? "bg-white text-black font-bold"
                  : "text-gray-400 hover:text-white"
              }`}
            >
              Constructors (WCC)
            </button>
          </div>
        )}
      </div>

      {!hasData && (
        <div className="rounded-xl border border-gray-800 bg-black/40 p-8 text-center">
          <Award className="mx-auto mb-3 text-f1red" size={28} />
          <h3 className="text-lg font-bold text-white mb-1">
            Historical Gold Marts Ready on Next Cloud Sync
          </h3>
          <p className="text-sm text-gray-400 max-w-xl mx-auto">
            Run the Databricks Star Schema enrichment export to publish{" "}
            <code className="text-gray-200">driver_standings_2026.json</code>,{" "}
            <code className="text-gray-200">
              constructor_standings_2026.json
            </code>
            , and all-time dominance tables from{" "}
            <code className="text-gray-200">main.f1_history</code>.
          </p>
        </div>
      )}

      {/* TAB 1: SEASON STANDINGS */}
      {hasData && activeTab === "standings" && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-2xl font-bold text-white">
                {selectedSeason}{" "}
                {entityScope === "drivers"
                  ? "World Drivers' Championship"
                  : "World Constructors' Championship"}
              </h2>
              <p className="text-xs font-mono text-gray-400">
                FIA-accurate GP wins &amp; podiums separated from Sprint
                sessions · Source: main.f1_history
              </p>
            </div>
            <label className="flex items-center gap-2 text-xs font-mono uppercase text-gray-400">
              Season
              <select
                aria-label="Select Championship Season"
                value={selectedSeason}
                onChange={(e) => setSelectedSeason(Number(e.target.value))}
                className="bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-white font-semibold"
              >
                {seasons.map((yr) => (
                  <option key={yr} value={yr}>
                    {yr}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Table */}
            <div className="lg:col-span-7 overflow-x-auto rounded-xl border border-gray-800 bg-black/40">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-gray-800 bg-gray-900/60 text-xs font-mono uppercase text-gray-400">
                  <tr>
                    <th className="px-4 py-3">Pos</th>
                    <th className="px-4 py-3">
                      {entityScope === "drivers" ? "Driver" : "Constructor"}
                    </th>
                    <th className="px-4 py-3">
                      {entityScope === "drivers" ? "Team" : "Reliability"}
                    </th>
                    <th className="px-4 py-3 text-right">GP Wins</th>
                    <th className="px-4 py-3 text-right">Podiums</th>
                    <th className="px-4 py-3 text-right">Points</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-800/70">
                  {entityScope === "drivers"
                    ? seasonDrivers.slice(0, 22).map((row) => (
                        <tr
                          key={row.driver_id}
                          className="hover:bg-gray-900/40 transition"
                        >
                          <td className="px-4 py-2.5 font-mono text-gray-300">
                            {row.is_champion ? (
                              <span className="text-yellow-400 font-bold">
                                P1 ★
                              </span>
                            ) : (
                              `P${row.standing}`
                            )}
                          </td>
                          <td className="px-4 py-2.5 font-semibold text-white">
                            {row.full_name}
                            <span className="ml-2 text-xs text-gray-500">
                              {row.nationality}
                            </span>
                          </td>
                          <td className="px-4 py-2.5 text-gray-300">
                            {normalizeTeamName(row.primary_constructor_name)}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono text-white">
                            {row.gp_wins}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono text-gray-300">
                            {row.gp_podiums}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono font-bold text-f1red">
                            {row.total_points}
                          </td>
                        </tr>
                      ))
                    : seasonConstructors.slice(0, 15).map((row) => (
                        <tr
                          key={row.constructor_id}
                          className="hover:bg-gray-900/40 transition"
                        >
                          <td className="px-4 py-2.5 font-mono text-gray-300">
                            {row.is_champion ? (
                              <span className="text-yellow-400 font-bold">
                                P1 ★
                              </span>
                            ) : (
                              `P${row.standing}`
                            )}
                          </td>
                          <td className="px-4 py-2.5 font-semibold text-white">
                            {normalizeTeamName(row.constructor_name)}
                            <span className="ml-2 text-xs text-gray-500">
                              {row.nationality}
                            </span>
                          </td>
                          <td className="px-4 py-2.5 font-mono text-gray-300">
                            {row.reliability_finish_rate_pct.toFixed(1)}%
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono text-white">
                            {row.gp_wins}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono text-gray-300">
                            {row.gp_podiums}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono font-bold text-f1red">
                            {row.total_points}
                          </td>
                        </tr>
                      ))}
                </tbody>
              </table>
            </div>

            {/* Points Bar Chart */}
            <div className="lg:col-span-5 rounded-xl border border-gray-800 bg-black/40 p-5">
              <h3 className="text-sm font-mono uppercase tracking-wider text-gray-400 mb-4">
                Top 10 Points Distribution ({selectedSeason})
              </h3>
              <div className="h-[420px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    layout="vertical"
                    data={
                      entityScope === "drivers"
                        ? seasonDrivers.slice(0, 10).map((r) => ({
                            name: r.full_name,
                            points: r.total_points,
                          }))
                        : seasonConstructors.slice(0, 10).map((r) => ({
                            name: normalizeTeamName(r.constructor_name),
                            points: r.total_points,
                          }))
                    }
                    margin={{ top: 5, right: 20, left: 20, bottom: 5 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                    <XAxis type="number" stroke="#9ca3af" fontSize={11} />
                    <YAxis
                      type="category"
                      dataKey="name"
                      stroke="#e5e7eb"
                      fontSize={11}
                      width={110}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0b0f17",
                        borderColor: "#374151",
                        color: "#fff",
                      }}
                    />
                    <Bar dataKey="points" fill="#E10600" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: ALL-TIME DOMINANCE & HALL OF FAME */}
      {hasData && activeTab === "dominance" && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-2xl font-bold text-white">
                All-Time{" "}
                {entityScope === "drivers" ? "Driver" : "Constructor"} Dominance
              </h2>
              <p className="text-xs font-mono text-gray-400">
                Greatness Score = (Titles×100) + (GP Wins×10) + (GP Podiums×3) ·
                Toggle Era-Adjusted Index to normalize 1950s vs 24-race calendars
              </p>
            </div>
            <div className="inline-flex rounded-lg bg-gray-900 border border-gray-800 p-1">
              <button
                type="button"
                onClick={() => setDominanceMetric("greatness_score")}
                className={`px-3 py-1 rounded-md text-xs font-mono transition ${
                  dominanceMetric === "greatness_score"
                    ? "bg-f1red text-white font-bold"
                    : "text-gray-400 hover:text-white"
                }`}
              >
                Greatness Score
              </button>
              <button
                type="button"
                onClick={() =>
                  setDominanceMetric("era_adjusted_dominance_index")
                }
                className={`px-3 py-1 rounded-md text-xs font-mono transition ${
                  dominanceMetric === "era_adjusted_dominance_index"
                    ? "bg-f1red text-white font-bold"
                    : "text-gray-400 hover:text-white"
                }`}
              >
                Era-Adjusted Index
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-7 overflow-x-auto rounded-xl border border-gray-800 bg-black/40">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-gray-800 bg-gray-900/60 text-xs font-mono uppercase text-gray-400">
                  <tr>
                    <th className="px-4 py-3">#</th>
                    <th className="px-4 py-3">
                      {entityScope === "drivers" ? "Driver" : "Constructor"}
                    </th>
                    <th className="px-4 py-3">Span</th>
                    <th className="px-4 py-3 text-right">Titles</th>
                    <th className="px-4 py-3 text-right">Wins</th>
                    <th className="px-4 py-3 text-right">Win %</th>
                    <th className="px-4 py-3 text-right">Score</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-800/70">
                  {(entityScope === "drivers"
                    ? rankedDrivers.map((d) => ({
                        id: d.driver_id,
                        name: d.full_name,
                        span: `${d.first_season}–${d.last_season}`,
                        titles: d.total_championships,
                        wins: d.gp_wins,
                        winRate: d.win_rate_pct,
                        score: d[dominanceMetric],
                      }))
                    : rankedConstructors.map((c) => ({
                        id: c.constructor_id,
                        name: normalizeTeamName(c.constructor_name),
                        span: `${c.first_season}–${c.last_season}`,
                        titles: c.total_championships,
                        wins: c.gp_wins,
                        winRate: c.win_rate_pct,
                        score: c[dominanceMetric],
                      }))
                  ).map((item, idx) => (
                    <tr
                      key={item.id}
                      className="hover:bg-gray-900/40 transition"
                    >
                      <td className="px-4 py-2.5 font-mono text-gray-400">
                        {idx + 1}
                      </td>
                      <td className="px-4 py-2.5 font-semibold text-white">
                        {item.name}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-xs text-gray-400">
                        {item.span}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono text-yellow-400 font-bold">
                        {item.titles}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono text-white">
                        {item.wins}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono text-gray-300">
                        {item.winRate.toFixed(1)}%
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono font-bold text-f1red">
                        {typeof item.score === "number"
                          ? item.score.toFixed(
                              dominanceMetric === "greatness_score" ? 0 : 1
                            )
                          : item.score}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="lg:col-span-5 rounded-xl border border-gray-800 bg-black/40 p-5">
              <h3 className="text-sm font-mono uppercase tracking-wider text-gray-400 mb-4">
                Top 12{" "}
                {dominanceMetric === "greatness_score"
                  ? "Greatness Score"
                  : "Era-Adjusted Index"}
              </h3>
              <div className="h-[440px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    layout="vertical"
                    data={(entityScope === "drivers"
                      ? rankedDrivers.slice(0, 12).map((d) => ({
                          name: d.full_name,
                          value: d[dominanceMetric],
                        }))
                      : rankedConstructors.slice(0, 12).map((c) => ({
                          name: normalizeTeamName(c.constructor_name),
                          value: c[dominanceMetric],
                        })))}
                    margin={{ top: 5, right: 20, left: 20, bottom: 5 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                    <XAxis type="number" stroke="#9ca3af" fontSize={11} />
                    <YAxis
                      type="category"
                      dataKey="name"
                      stroke="#e5e7eb"
                      fontSize={11}
                      width={120}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0b0f17",
                        borderColor: "#374151",
                        color: "#fff",
                      }}
                    />
                    <Bar dataKey="value" fill="#27F4D2" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: HEAD-TO-HEAD RIVALRY TRAJECTORY */}
      {hasData && activeTab === "rivalries" && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-2xl font-bold text-white">
                Head-to-Head Championship Rivalry Explorer
              </h2>
              <p className="text-xs font-mono text-gray-400">
                Compare season-by-season WDC standing (P1 at top) or seasonal
                points share across eras
              </p>
            </div>
            <div className="inline-flex rounded-lg bg-gray-900 border border-gray-800 p-1">
              <button
                type="button"
                onClick={() => setRivalryMetric("standing")}
                className={`px-3 py-1 rounded-md text-xs font-mono transition ${
                  rivalryMetric === "standing"
                    ? "bg-f1red text-white font-bold"
                    : "text-gray-400 hover:text-white"
                }`}
              >
                WDC Standing
              </button>
              <button
                type="button"
                onClick={() => setRivalryMetric("points_share_pct")}
                className={`px-3 py-1 rounded-md text-xs font-mono transition ${
                  rivalryMetric === "points_share_pct"
                    ? "bg-f1red text-white font-bold"
                    : "text-gray-400 hover:text-white"
                }`}
              >
                Season Points Share %
              </button>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            {RIVALRY_PRESETS.map((preset) => (
              <button
                key={preset.label}
                type="button"
                onClick={() => {
                  setRivalryDrivers(preset.drivers);
                  setRivalryFromSeason(preset.fromSeason);
                }}
                className={`px-3 py-1.5 rounded-full text-xs font-mono border transition ${
                  rivalryDrivers.join(",") === preset.drivers.join(",")
                    ? "bg-f1red/20 border-f1red text-white"
                    : "bg-gray-900 border-gray-800 text-gray-400 hover:text-white"
                }`}
              >
                {preset.label}
              </button>
            ))}
          </div>

          <div className="rounded-xl border border-gray-800 bg-black/40 p-6">
            <div className="h-[420px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={rivalryChartData.rows}
                  margin={{ top: 10, right: 24, left: 10, bottom: 10 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                  <XAxis dataKey="season" stroke="#9ca3af" fontSize={12} />
                  <YAxis
                    stroke="#9ca3af"
                    fontSize={12}
                    reversed={rivalryMetric === "standing"}
                    domain={
                      rivalryMetric === "standing" ? [1, "auto"] : [0, "auto"]
                    }
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0b0f17",
                      borderColor: "#374151",
                      color: "#fff",
                    }}
                  />
                  <Legend />
                  {rivalryDrivers.map((did, idx) => (
                    <Line
                      key={did}
                      type="monotone"
                      dataKey={did}
                      name={rivalryChartData.nameMap.get(did) ?? did}
                      stroke={SERIES_COLORS[idx % SERIES_COLORS.length]}
                      strokeWidth={2.5}
                      dot={{ r: 4 }}
                      connectNulls
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
