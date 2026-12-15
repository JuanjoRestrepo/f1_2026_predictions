import Head from "next/head";
import Link from "next/link";
import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { Trophy, Medal, Timer, ArrowLeft } from "lucide-react";
import { RaceReport } from "../../components/RaceReport";
import { PredictionsTable } from "../../components/PredictionsTable";
import { ViewToggle } from "../../components/ViewToggle";
import { TyreIntelligence } from "../../components/TyreIntelligence";
import { GapToLeaderChart } from "../../components/GapToLeaderChart";
import { PitStopEfficiency } from "../../components/PitStopEfficiency";
import { ChampionshipProgression } from "../../components/ChampionshipProgression";
import { TelemetryAndTrackMap } from "../../components/TelemetryAndTrackMap";
import { CircuitDNA } from "../../components/CircuitDNA";
import { ConstructorsBattle } from "../../components/ConstructorsBattle";
import { OvertakesRacecraft } from "../../components/OvertakesRacecraft";
import { TeamRadioPanel } from "../../components/TeamRadioPanel";
import { RaceSelector } from "../../components/RaceSelector";
import {
  getRaceSummary,
  getPredictedRaceSummary,
  getRacePredictions,
  getLapPositions,
  getPredictedLapPositions,
  getActualResults,
  getTyreIntelligence,
  getPredictedTyreIntelligence,
  getGapToLeader,
  getPitStopEfficiency,
  getChampionshipStandings,
  getTelemetryTrack,
  getOvertakes,
  getTeamRadio,
  getCircuitDna,
  getDriverCircuitHistory,
  getAvailableRaces,
  getFullCalendar,
  type PredictionRow,
  type LapPositionData,
  type ActualResult,
  type TyreIntelligenceData,
  type GapToLeaderData,
  type PitStopEfficiencyData,
  type ChampionshipStandingsData,
  type TelemetryTrackData,
  type OvertakesData,
  type TeamRadioData,
  type CircuitDnaRow,
  type DriverCircuitHistoryRow,
  type RaceInfo
} from "../../utils/fileReader";

const RaceTimeline = dynamic(
  () => import("../../components/RaceTimeline").then((m) => m.RaceTimeline),
  { ssr: false }
);

interface RacePageProps {
  race: RaceInfo;
  availableRaces: RaceInfo[];
  fullCalendar: RaceInfo[];
  markdownReport: string | null;
  predictedMarkdownReport: string | null;
  predictions: PredictionRow[];
  actualResults: ActualResult[];
  predictedFastest: { driver: string; time_s: number } | null;
  actualFastest: { driver: string; time: string; time_s?: number } | null;
  lapPositions: LapPositionData | null;
  predictedLapPositions: LapPositionData | null;
  tyreData: TyreIntelligenceData | null;
  predictedTyreData: TyreIntelligenceData | null;
  gapToLeader: GapToLeaderData | null;
  pitStopEfficiency: PitStopEfficiencyData | null;
  championshipStandings: ChampionshipStandingsData | null;
  telemetryTrack: TelemetryTrackData | null;
  overtakes: OvertakesData | null;
  teamRadio: TeamRadioData | null;
  circuitDna: CircuitDnaRow | null;
  driverCircuitHistory: Record<string, DriverCircuitHistoryRow>;
}

export async function getStaticPaths() {
  const races = getAvailableRaces(2026);
  const paths = races.map((r) => ({
    params: { round: r.round.toString() },
  }));

  return { paths, fallback: "blocking" };
}

export async function getStaticProps({ params }: { params: { round: string } }) {
  const year = 2026;
  const roundNum = parseInt(params.round);
  const availableRaces = getAvailableRaces(year);
  const fullCalendar = getFullCalendar(year);
  const race = availableRaces.find((r) => r.round === roundNum);

  if (!race) return { notFound: true };

  const markdownReport = getRaceSummary(year, race.dirName, roundNum);
  const predictedMarkdownReport = getPredictedRaceSummary(year, roundNum);
  
  const predsPayload = getRacePredictions(year, race.dirName);
  const predictions = predsPayload?.predictions ?? [];
  const predictedFastest = predsPayload?.fastest_lap ?? null;

  const actualPayload = getActualResults(year, roundNum);
  const actualResults = actualPayload?.results ?? [];
  const actualFastest = actualPayload?.fastest_lap ?? null;

  const lapPositions = getLapPositions(year, roundNum);
  const predictedLapPositions = getPredictedLapPositions(year, roundNum);
  const tyreData = getTyreIntelligence(year, roundNum);
  const predictedTyreData = getPredictedTyreIntelligence(year, roundNum);
  const gapToLeader = getGapToLeader(year, roundNum);
  const pitStopEfficiency = getPitStopEfficiency(year, roundNum);
  const championshipStandings = getChampionshipStandings(year, roundNum);
  const telemetryTrack = getTelemetryTrack(year, roundNum);
  const overtakes = getOvertakes(year, roundNum);
  const teamRadio = getTeamRadio(year, roundNum);
  const circuitDna =
    getCircuitDna(year)?.find((row) => row.round === roundNum) ?? null;
  const allDriverHistory = getDriverCircuitHistory(year) ?? [];
  const driverCircuitHistory: Record<string, DriverCircuitHistoryRow> = {};
  if (circuitDna?.circuit_id) {
    const cid = circuitDna.circuit_id.toLowerCase();
    for (const entry of allDriverHistory) {
      if (entry.circuit_id.toLowerCase() === cid) {
        const code = entry.driver_code.toUpperCase();
        const prev = driverCircuitHistory[code];
        // When an older driver shares a 3-letter prefix (e.g., 2014 Vergne vs
        // 2025 Verstappen both mapping to VER), keep the most recent season.
        if (
          !prev ||
          (entry.last_season ?? 0) > (prev.last_season ?? 0) ||
          ((entry.last_season ?? 0) === (prev.last_season ?? 0) &&
            entry.starts > prev.starts)
        ) {
          driverCircuitHistory[code] = entry;
        }
      }
    }
  }

  return {
    props: { race, availableRaces, fullCalendar, markdownReport, predictedMarkdownReport, predictions, actualResults, predictedFastest, actualFastest, lapPositions, predictedLapPositions, tyreData, predictedTyreData, gapToLeader, pitStopEfficiency, championshipStandings, telemetryTrack, overtakes, teamRadio, circuitDna, driverCircuitHistory },
    revalidate: 3600,
  };
}

export default function RacePage({ 
  race,
  availableRaces,
  fullCalendar,
  markdownReport,
  predictedMarkdownReport,
  predictions, 
  actualResults, 
  predictedFastest,
  actualFastest,
  lapPositions, 
  predictedLapPositions,
  tyreData,
  predictedTyreData,
  gapToLeader,
  pitStopEfficiency,
  championshipStandings,
  telemetryTrack,
  overtakes,
  teamRadio,
  circuitDna,
  driverCircuitHistory
}: RacePageProps) {
  const hasActualData = actualResults && actualResults.length > 0;
  const defaultView = hasActualData ? "actual" : "predicted";

  const [headerView, setHeaderView] = useState<"predicted" | "actual">(defaultView);
  const [tableView, setTableView] = useState<"predicted" | "actual">(defaultView);
  const [chartView, setChartView] = useState<"predicted" | "actual">(defaultView);
  const [tyreView, setTyreView] = useState<"predicted" | "actual">(defaultView);
  const [reportView, setReportView] = useState<"predicted" | "actual">(defaultView);

  // Reset all section toggles when navigating between rounds in Next.js SPA
  // transitions, otherwise a round without actual data inherits "actual" from
  // the previous round and renders empty placeholders.
  useEffect(() => {
    setHeaderView(defaultView);
    setTableView(defaultView);
    setChartView(defaultView);
    setTyreView(defaultView);
    setReportView(defaultView);
  }, [race.round, defaultView]);

  const currentTableData = tableView === "predicted" ? (predictions ?? []) : (actualResults ?? []);
  const currentTyreData = tyreView === "predicted" ? (predictedTyreData ?? null) : (tyreData ?? null);
  const currentReport = reportView === "predicted" ? (predictedMarkdownReport ?? null) : (markdownReport ?? null);
  const totalLaps = lapPositions?.total_laps ?? predictedLapPositions?.total_laps ?? null;
  
  // Logic for Metric Cards
  const winner = headerView === "actual" 
    ? (actualResults && actualResults.length > 0 ? actualResults[0] : null)
    : (predictions && predictions.length > 0 ? predictions[0] : null);

  const secondPlace = headerView === "actual"
    ? (actualResults && actualResults.length > 1 ? actualResults[1] : null)
    : (predictions && predictions.length > 1 ? predictions[1] : null);

  // Helper to format raw seconds (e.g. 75.287s) to standard F1 style (e.g. 1:15.287)
  const formatLapTime = (seconds: number): string => {
    if (isNaN(seconds) || seconds <= 0) return "--";
    const mins = Math.floor(seconds / 60);
    const secs = (seconds % 60).toFixed(3);
    if (mins > 0) {
      const paddedSecs = parseFloat(secs) < 10 ? `0${secs}` : secs;
      return `${mins}:${paddedSecs}`;
    }
    return `${secs}s`;
  };

  const predictedFL = predictedFastest
    ? { driver: predictedFastest.driver, time: formatLapTime(predictedFastest.time_s) }
    : { driver: "--", time: "--" };

  const actualFL = actualFastest
    ? { driver: actualFastest.driver, time: actualFastest.time }
    : { driver: "--", time: "--" };

  const fastestLap = headerView === "actual" ? actualFL : predictedFL;

  return (
    <>
      <Head>
        <title>{`${race.name} 2026 AI Dashboard`}</title>
        <meta name="description" content={`AI-Powered F1 Analysis for the ${race.name}`} />
      </Head>

      <main className="min-h-screen bg-f1darker text-gray-100 pb-16 font-sans">
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">

          {/* ─── Header with Back Button & Selector ─── */}
          <div className="flex flex-col md:flex-row md:items-center justify-between mb-8 gap-4">
             <div className="flex flex-wrap items-center gap-4">
                <Link
                  href="/"
                  className="inline-flex items-center gap-2 px-4 py-2 bg-f1dark hover:bg-gray-800 text-white font-semibold text-sm rounded-lg border border-gray-700/80 transition-all shadow-md group hover:border-f1red/50"
                  id="back-to-main-page-button"
                >
                  <ArrowLeft size={16} className="text-f1red group-hover:-translate-x-1 transition-transform" />
                  <span>Back to Main Page</span>
                </Link>
                <div className="h-6 w-px bg-gray-800 hidden sm:block" />
                <div className="flex items-center gap-2">
                   <span className="text-2xl">🏁</span>
                   <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
                     F1 2026 Predictive Platform
                   </h1>
                </div>
             </div>
             <RaceSelector currentRound={race.round} availableRaces={availableRaces} fullCalendar={fullCalendar} />
          </div>

          {/* ─── Red Banner & Global Toggle ─── */}
          <div className="mb-8 overflow-hidden rounded-xl bg-gradient-to-r from-f1red to-[#a00000] shadow-2xl">
            <div className="px-6 py-8 sm:px-8 sm:py-10 flex flex-col sm:flex-row sm:justify-between sm:items-start gap-5">
              <div>
                <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-white mb-2 drop-shadow-md">
                  {race.name}
                </h2>
                <p className="text-red-100 text-sm sm:text-base font-medium tracking-wide">
                  Season 2026 · Round {race.round}{totalLaps ? ` · ${totalLaps} laps` : ""}
                </p>
                <p className="text-red-200/80 text-[11px] sm:text-xs uppercase tracking-[0.2em] font-bold mt-1">
                  {race.date}
                </p>
              </div>
              <div className="self-start">
                 <ViewToggle activeView={headerView} onToggle={setHeaderView} />
              </div>
            </div>
          </div>

          {/* ─── Metric Cards ─── */}
          <div className="grid grid-cols-1 gap-6 md:grid-cols-3 mb-10">
            <div className="rounded-xl bg-f1dark p-6 border border-white/5 flex flex-col items-center justify-center text-center shadow-lg hover:border-f1red/30 transition-colors">
              <div className="flex items-center gap-2 text-yellow-500 mb-2">
                <Trophy size={16} />
                <span className="text-xs md:text-sm font-bold uppercase tracking-widest">{headerView === 'predicted' ? 'Predicted Winner' : 'Race Winner'}</span>
              </div>
              <h2 className="text-3xl font-bold text-white mb-1">
                {winner ? ("Driver" in winner ? winner.Driver : winner.driver) : "--"}
              </h2>
              <p className="text-sm text-gray-400">{winner ? ("Team" in winner ? winner.Team : winner.team) : ""}</p>
            </div>

            <div className="rounded-xl bg-f1dark p-6 border border-white/5 flex flex-col items-center justify-center text-center shadow-lg hover:border-f1red/30 transition-colors">
              <div className="flex items-center gap-2 text-gray-400 mb-2">
                <Medal size={16} />
                <span className="text-xs md:text-sm font-bold uppercase tracking-widest">{headerView === 'predicted' ? 'Predicted P2' : '2nd Place'}</span>
              </div>
              <h2 className="text-3xl font-bold text-white mb-1">
                {secondPlace ? ("Driver" in secondPlace ? secondPlace.Driver : secondPlace.driver) : "--"}
              </h2>
              <p className="text-sm text-gray-400">{secondPlace ? ("Team" in secondPlace ? secondPlace.Team : secondPlace.team) : ""}</p>
            </div>

            <div className="rounded-xl bg-f1dark p-6 border border-white/5 flex flex-col items-center justify-center text-center shadow-lg hover:border-f1red/30 transition-colors">
              <div className="flex items-center gap-2 text-purple-400 mb-2">
                <Timer size={16} />
                <span className="text-xs md:text-sm font-bold uppercase tracking-widest">{headerView === 'predicted' ? 'Predicted FL' : 'Fastest Lap'}</span>
              </div>
              <h2 className="text-3xl font-bold text-white mb-1">{fastestLap.driver}</h2>
              <p className="text-sm text-gray-400">{fastestLap.time}</p>
            </div>
          </div>

          {/* ─── Main Content ─── */}
          <div className="grid grid-cols-1 gap-8 lg:grid-cols-12 mb-10">
            <div className="lg:col-span-7 flex flex-col">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="text-sm md:text-base font-bold uppercase tracking-widest text-f1red mb-1">Race Timeline</h3>
                  <p className="text-xs md:text-sm text-gray-500">Coloured lines show lap-by-lap positions.</p>
                </div>
                <ViewToggle activeView={chartView} onToggle={setChartView} />
              </div>
              <div className="flex-1 rounded-xl bg-f1dark border border-white/5 p-6 shadow-inner mb-8">
                {chartView === "actual" ? (
                  lapPositions ? <RaceTimeline data={lapPositions} /> : <div className="h-64 flex items-center justify-center italic text-gray-500">No lap data.</div>
                ) : (
                  predictedLapPositions ? <RaceTimeline data={predictedLapPositions} /> : <div className="h-64 flex items-center justify-center italic text-gray-500">Simulation pending.</div>
                )}
              </div>

              <div className="mt-auto">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h3 className="text-sm md:text-base font-bold uppercase tracking-widest text-f1red mb-1">Tyre Intelligence</h3>
                    <p className="text-xs md:text-sm text-gray-500">Strategy analysis. Click to highlight.</p>
                  </div>
                  <ViewToggle activeView={tyreView} onToggle={setTyreView} />
                </div>
                <div className="rounded-xl bg-f1dark border border-white/5 p-6 shadow-xl">
                  {currentTyreData ? <TyreIntelligence data={currentTyreData} /> : <p className="text-gray-500 text-sm italic">No strategy data.</p>}
                </div>
              </div>
            </div>

            <div className="lg:col-span-5">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-sm md:text-base font-bold uppercase tracking-widest text-f1red">Finishing Order</h3>
                <ViewToggle activeView={tableView} onToggle={setTableView} />
              </div>
              <div className="rounded-xl bg-f1dark border border-white/5 overflow-hidden shadow-xl">
                {currentTableData.length > 0 ? (
                  <PredictionsTable
                    data={currentTableData}
                    view={tableView}
                    circuitHistory={driverCircuitHistory}
                  />
                ) : (
                  <div className="h-64 flex items-center justify-center text-gray-500">No data.</div>
                )}
              </div>
            </div>
          </div>

          {/* ── Championship Standings (Jolpica · pre- and post-race) ───────── */}
          {championshipStandings && (
            <div>
              <h3 className="text-sm md:text-base font-bold uppercase tracking-widest text-f1red mb-4">
                Championship Standings
              </h3>
              <div className="rounded-xl bg-f1dark border border-white/5 p-6 shadow-xl">
                <ChampionshipProgression data={championshipStandings} />
              </div>
            </div>
          )}

          {/* ── The Battle for the Constructors (Lap-by-Lap Points Gap) ───────── */}
          {(lapPositions || predictedLapPositions) && (
            <div>
              <h3 className="text-sm md:text-base font-bold uppercase tracking-widest text-f1red mb-4">
                Constructors&apos; Battle
              </h3>
              <div className="rounded-xl bg-f1dark border border-white/5 p-6 shadow-xl">
                <ConstructorsBattle
                  eventName={race.name}
                  year={race.year}
                  lapPositions={lapPositions}
                  predictedLapPositions={predictedLapPositions}
                  actualResults={actualResults}
                  predictions={predictions}
                  championshipStandings={championshipStandings}
                  safetyCarWindows={gapToLeader?.safety_car_laps ?? []}
                />
              </div>
            </div>
          )}

          {/* ── Gap to Leader (OpenF1 · post-race only) ──────────────────────── */}
          {gapToLeader && (
            <div>
              <h3 className="text-sm md:text-base font-bold uppercase tracking-widest text-f1red mb-4">
                Gap to Leader
              </h3>
              <div className="rounded-xl bg-f1dark border border-white/5 p-6 shadow-xl">
                <GapToLeaderChart data={gapToLeader} />
              </div>
            </div>
          )}

          {/* ── Pit Stop Efficiency (OpenF1 · post-race only) ─────────────────── */}
          {pitStopEfficiency && (
            <div>
              <h3 className="text-sm md:text-base font-bold uppercase tracking-widest text-f1red mb-4">
                Pit Stop Efficiency
              </h3>
              <div className="rounded-xl bg-f1dark border border-white/5 p-6 shadow-xl">
                <PitStopEfficiency data={pitStopEfficiency} />
              </div>
            </div>
          )}

          {/* ── Overtakes & Racecraft (OpenF1 · post-race only) ───────────────── */}
          {overtakes && overtakes.drivers.length > 0 && (
            <div>
              <h3 className="text-sm md:text-base font-bold uppercase tracking-widest text-f1red mb-4">
                Overtakes &amp; Racecraft
              </h3>
              <div className="rounded-xl bg-f1dark border border-white/5 p-6 shadow-xl">
                <OvertakesRacecraft data={overtakes} />
              </div>
            </div>
          )}

          {/* ── Pit-Wall Team Radio (OpenF1 · post-race only) ─────────────────── */}
          {teamRadio && teamRadio.clips.length > 0 && (
            <div>
              <h3 className="text-sm md:text-base font-bold uppercase tracking-widest text-f1red mb-4">
                Pit-Wall Team Radio
              </h3>
              <div className="rounded-xl bg-f1dark border border-white/5 p-6 shadow-xl">
                <TeamRadioPanel data={teamRadio} />
              </div>
            </div>
          )}

          {/* ── Circuit Geometry & Telemetry (TUM DB + FastF1) ────────────────── */}
          {telemetryTrack && (
            <div>
              <h3 className="text-sm md:text-base font-bold uppercase tracking-widest text-f1red mb-4">
                Telemetry &amp; Track Map
              </h3>
              <div className="rounded-xl bg-f1dark border border-white/5 p-6 shadow-xl">
                <TelemetryAndTrackMap data={telemetryTrack} />
              </div>
            </div>
          )}

          {/* ── Circuit DNA (curated formula1 catalog, hybrid era) ───────────── */}
          {circuitDna && circuitDna.has_history && (
            <div>
              <h3 className="text-sm md:text-base font-bold uppercase tracking-widest text-f1red mb-4">
                Circuit DNA
              </h3>
              <div className="rounded-xl bg-f1dark border border-white/5 p-6 shadow-xl">
                <CircuitDNA data={circuitDna} />
              </div>
            </div>
          )}

          <div>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm md:text-base font-bold uppercase tracking-widest text-f1red">AI Race Analysis</h3>
              <ViewToggle activeView={reportView} onToggle={setReportView} />
            </div>
            <div className="rounded-xl bg-f1dark border border-white/5 p-6 shadow-2xl">
              {currentReport ? <RaceReport markdownContent={currentReport} /> : <p className="text-gray-500 text-sm italic">Analysis pending.</p>}
            </div>
          </div>

        </div>
      </main>
    </>
  );
}
