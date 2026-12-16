import Head from "next/head";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Calendar, ChevronRight, Activity, MapPin, Clock, Trophy, History } from "lucide-react";
import { ModelAccuracyChart } from "../components/ModelAccuracyChart";
import { WorldCalendarMap } from "../components/WorldCalendarMap";
import { SprintVsRacePanel } from "../components/SprintVsRacePanel";
import {
  getAvailableRaces,
  getFullCalendar,
  getChampionshipStandings,
  getModelAccuracyHistory,
  getCircuitDna,
  getSprintVsRaceSummary,
  type RaceInfo,
  type ChampionshipStandingsData,
  type ModelAccuracyHistoryData,
  type CircuitDnaRow,
  type SprintVsRaceRow,
} from "../utils/fileReader";

interface HomeProps {
  availableRaces: RaceInfo[];
  fullCalendar: RaceInfo[];
  latestStandings: ChampionshipStandingsData | null;
  accuracyHistory: ModelAccuracyHistoryData | null;
  circuitDna: CircuitDnaRow[];
  sprintVsRace: SprintVsRaceRow[];
}

export async function getStaticProps() {
  const year = 2026;
  const availableRaces = getAvailableRaces(year);
  const fullCalendar = getFullCalendar(year);
  const accuracyHistory = getModelAccuracyHistory(year);
  const circuitDna = getCircuitDna(year) ?? [];
  const sprintVsRace = getSprintVsRaceSummary(year) ?? [];

  let latestStandings: ChampionshipStandingsData | null = null;
  for (let i = availableRaces.length - 1; i >= 0; i--) {
    const r = availableRaces[i];
    if (!r) continue;
    const s = getChampionshipStandings(year, r.round);
    if (s && s.constructors.length > 0) {
      latestStandings = s;
      break;
    }
  }

  return {
    props: {
      availableRaces,
      fullCalendar,
      latestStandings,
      accuracyHistory,
      circuitDna,
      sprintVsRace,
    },
    revalidate: 3600, // revalidate every hour
  };
}

function CountdownTimer({ targetDate }: { targetDate: string }) {
  const [timeLeft, setTimeLeft] = useState({ days: 0, hours: 0, minutes: 0, seconds: 0 });

  useEffect(() => {
    const target = new Date(targetDate).getTime();

    const interval = setInterval(() => {
      const now = new Date().getTime();
      const distance = target - now;

      if (distance < 0) {
        clearInterval(interval);
        return;
      }

      setTimeLeft({
        days: Math.floor(distance / (1000 * 60 * 60 * 24)),
        hours: Math.floor((distance % (1000 * 60 * 60 * 24)) / (1000 * 60 * 60)),
        minutes: Math.floor((distance % (1000 * 60 * 60)) / (1000 * 60)),
        seconds: Math.floor((distance % (1000 * 60)) / 1000),
      });
    }, 1000);

    return () => clearInterval(interval);
  }, [targetDate]);

  return (
    <div className="flex gap-4 items-center">
      <div className="flex flex-col items-center bg-f1dark p-3 rounded-lg border border-gray-800 w-20">
        <span className="text-2xl font-bold text-white">{timeLeft.days}</span>
        <span className="text-xs text-gray-500 font-mono uppercase">Days</span>
      </div>
      <div className="flex flex-col items-center bg-f1dark p-3 rounded-lg border border-gray-800 w-20">
        <span className="text-2xl font-bold text-white">{timeLeft.hours}</span>
        <span className="text-xs text-gray-500 font-mono uppercase">Hrs</span>
      </div>
      <div className="flex flex-col items-center bg-f1dark p-3 rounded-lg border border-gray-800 w-20">
        <span className="text-2xl font-bold text-white">{timeLeft.minutes}</span>
        <span className="text-xs text-gray-500 font-mono uppercase">Min</span>
      </div>
      <div className="flex flex-col items-center bg-f1dark p-3 rounded-lg border border-gray-800 w-20">
        <span className="text-2xl font-bold text-f1red">{timeLeft.seconds}</span>
        <span className="text-xs text-f1red/80 font-mono uppercase">Sec</span>
      </div>
    </div>
  );
}

export default function Home({
  availableRaces,
  fullCalendar,
  latestStandings,
  accuracyHistory,
  circuitDna,
  sprintVsRace,
}: HomeProps) {
  // Find current or next upcoming race dynamically: compare race day end to start of today.
  const startOfToday = new Date();
  startOfToday.setHours(0, 0, 0, 0);

  const nextRace = fullCalendar.find((r) => {
    const raceDate = new Date(r.date);
    raceDate.setHours(23, 59, 59, 999);
    return raceDate >= startOfToday;
  }) ?? null;

  const targetDate = nextRace?.date
    ? `${nextRace.date} 15:00:00 UTC`
    : (fullCalendar[fullCalendar.length - 1]?.date ?? "December 06, 2026 15:00:00 UTC");

  // Check if nextRace already has prediction data available in availableRaces
  const isNextRaceAvailable = nextRace
    ? availableRaces.some((r) => r.round === nextRace.round)
    : false;

  // Latest race for which we actually have processed data
  const latestAvailableRace =
    availableRaces.length > 0
      ? availableRaces.reduce((prev, cur) => (cur.round > prev.round ? cur : prev))
      : null;

  // Latest *completed* race that has data. The fallback label must never name a
  // race older than the most recent Grand Prix that already happened (e.g. say
  // "Qatar" rather than "Las Vegas" once Qatar is in the past and published).
  const latestCompletedAvailable =
    fullCalendar
      .filter((r) => {
        const raceEnd = r.isoDate
          ? new Date(r.isoDate + "T23:59:59Z").getTime()
          : new Date(r.date).setHours(23, 59, 59, 999);
        return raceEnd < startOfToday.getTime();
      })
      .filter((r) => availableRaces.some((a) => a.round === r.round))
      .reduce<RaceInfo | null>(
        (prev, cur) => (prev === null || cur.round > prev.round ? cur : prev),
        null
      );

  const fallbackRace = latestCompletedAvailable ?? latestAvailableRace;

  // Target race for the Hero card CTA: prioritize nextRace if available; fallback to the latest completed round
  const heroTargetRace = isNextRaceAvailable ? nextRace : fallbackRace;
  const isSeasonComplete =
    nextRace === null && fullCalendar.length > 0 && availableRaces.length >= fullCalendar.length;
  const championDriver = latestStandings?.drivers[0] ?? null;
  const championConstructor = latestStandings?.constructors[0] ?? null;

  return (
    <div className="min-h-screen bg-f1darker text-gray-200 selection:bg-f1red selection:text-white pb-20">
      <Head>
        <title>F1 2026 Predictive Intelligence</title>
        <meta name="description" content="AI-Powered F1 2026 Race Predictions" />
      </Head>

      {/* Navigation */}
      <nav className="border-b border-gray-800 bg-black/50 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 min-h-16 py-2.5 sm:py-0 flex items-center justify-between gap-3">
          <div id="nav-brand-title" className="flex items-center gap-2 shrink-0">
            <div className="w-2 h-6 bg-f1red transform skew-x-[-15deg] shrink-0"></div>
            <span className="font-bold text-base sm:text-xl tracking-tight text-white whitespace-nowrap">
              F1<span className="text-gray-500">2026</span> PREDICTIONS
            </span>
          </div>
          <div className="flex items-center gap-2 sm:gap-3 shrink-0">
            <Link
              id="nav-history-hub-link"
              href="/history"
              className="inline-flex items-center gap-1.5 px-2.5 sm:px-3 py-1.5 bg-gray-900 hover:bg-gray-800 text-gray-200 hover:text-white border border-gray-700 hover:border-f1red/60 rounded-lg text-[11px] sm:text-xs font-mono uppercase tracking-wider whitespace-nowrap transition"
            >
              <History size={14} className="text-f1red shrink-0" />
              <span className="sm:hidden">History</span>
              <span className="hidden sm:inline">History Hub (1950–2026)</span>
            </Link>
            <div className="px-2.5 sm:px-3 py-1 bg-green-500/10 text-green-500 border border-green-500/20 rounded-full text-[11px] sm:text-xs font-mono flex items-center gap-1.5 whitespace-nowrap">
              <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse shrink-0"></span>
              <span className="hidden md:inline">SYSTEM </span>ONLINE
            </div>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-gray-800">
        {/* Background gradient/pattern */}
        <div className="absolute inset-0 bg-gradient-to-br from-f1darker via-f1darker to-black z-0"></div>
        <div className="absolute top-0 right-0 w-1/2 h-full bg-gradient-to-l from-f1red/5 to-transparent z-0 opacity-50"></div>
        
        <div className="max-w-7xl mx-auto px-4 py-20 relative z-10 flex flex-col md:flex-row items-center justify-between gap-10">
          <div className="flex-1 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 bg-f1red/10 border border-f1red/30 rounded-full text-f1red text-xs font-mono uppercase tracking-wider">
              <Activity size={14} />
              AI Intelligence Engine
            </div>
            <h1 className="text-5xl md:text-6xl font-black text-white tracking-tight leading-tight">
              ADVANCED <br />
              <span className="text-transparent bg-clip-text bg-gradient-to-r from-white to-gray-500">RACE FORECASTS</span>
            </h1>
            <p className="text-gray-400 text-lg max-w-xl leading-relaxed">
              Powered by XGBoost, LightGBM, and Google Gemini. Analyzing telemetry, track configurations, and tyre degradation to predict the 2026 F1 season with extreme precision.
            </p>
          </div>

          {/* Race Card — countdown to next GP + link to latest analysed race */}
          <div className="flex-1 w-full max-w-md">
            <div className="bg-black/40 backdrop-blur-xl border border-gray-800 rounded-2xl p-6 shadow-2xl relative overflow-hidden group">
              <div className="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-f1red to-orange-500"></div>
              
              <div className="flex justify-between items-start mb-6">
                <div>
                  <h3 className="text-gray-400 font-mono text-xs uppercase tracking-widest mb-1">
                    {isSeasonComplete ? "2026 Season Complete" : "Next Grand Prix"}
                  </h3>
                  <h2 className="text-2xl font-bold text-white">
                    {isSeasonComplete
                      ? "2026 World Championship"
                      : nextRace?.name || "Season Finale"}
                  </h2>
                  {isSeasonComplete ? (
                    <p className="text-emerald-400 text-xs mt-1 font-mono flex items-center gap-1.5">
                      <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                      {championDriver && championConstructor
                        ? `WDC: ${championDriver.driver} · WCC: ${championConstructor.team}`
                        : `All ${fullCalendar.length} Rounds Synced & Verified`}
                    </p>
                  ) : isNextRaceAvailable ? (
                    <p className="text-emerald-400 text-xs mt-1 font-mono flex items-center gap-1.5">
                      <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                      AI Intelligence Report Ready
                    </p>
                  ) : fallbackRace ? (
                    <p className="text-gray-500 text-xs mt-1 font-mono">
                      Latest analysis: <span className="text-f1red">{fallbackRace.name}</span>
                    </p>
                  ) : null}
                </div>
                <div className="w-10 h-10 rounded-full bg-f1dark flex items-center justify-center border border-gray-800">
                  {isSeasonComplete ? (
                    <Trophy size={18} className="text-yellow-400" />
                  ) : (
                    <MapPin size={18} className="text-f1red" />
                  )}
                </div>
              </div>

              <div className="mb-8">
                {isSeasonComplete ? (
                  <div className="grid grid-cols-4 gap-3 items-center">
                    <div className="flex flex-col items-center bg-f1dark p-3 rounded-lg border border-gray-800">
                      <span className="text-2xl font-bold text-white">{fullCalendar.length}</span>
                      <span className="text-[11px] text-gray-500 font-mono uppercase">Rounds</span>
                    </div>
                    <div className="flex flex-col items-center bg-f1dark p-3 rounded-lg border border-gray-800">
                      <span className="text-2xl font-bold text-yellow-400">
                        {championDriver?.driver ?? "P1"}
                      </span>
                      <span className="text-[11px] text-gray-500 font-mono uppercase">WDC P1</span>
                    </div>
                    <div className="flex flex-col items-center bg-f1dark p-3 rounded-lg border border-gray-800">
                      <span className="text-2xl font-bold text-white">
                        {championDriver ? championDriver.points.toFixed(0) : "--"}
                      </span>
                      <span className="text-[11px] text-gray-500 font-mono uppercase">Pts</span>
                    </div>
                    <div className="flex flex-col items-center bg-f1dark p-3 rounded-lg border border-gray-800">
                      <span className="text-2xl font-bold text-f1red">
                        {availableRaces.length}/{fullCalendar.length}
                      </span>
                      <span className="text-[11px] text-f1red/80 font-mono uppercase">Synced</span>
                    </div>
                  </div>
                ) : (
                  <CountdownTimer targetDate={targetDate} />
                )}
              </div>

              {heroTargetRace ? (
                <Link 
                  href={`/race/${heroTargetRace.round}`}
                  className="w-full py-3 bg-f1red hover:bg-red-700 text-white font-bold rounded-lg transition-colors flex items-center justify-center gap-2 group-hover:shadow-[0_0_20px_rgba(225,6,0,0.4)]"
                >
                  {isSeasonComplete
                    ? `View Season Finale (${fallbackRace?.name ?? "Abu Dhabi GP"})`
                    : isNextRaceAvailable
                    ? `View ${nextRace?.name ?? "Race"} Predictions`
                    : `View Latest Report (${fallbackRace?.name ?? "Analysis"})`}
                  <ChevronRight size={18} />
                </Link>
              ) : (
                <div className="w-full py-3 bg-gray-800 text-gray-500 font-bold rounded-lg flex items-center justify-center gap-2 cursor-not-allowed">
                  <Clock size={18} />
                  Analysis Pending
                </div>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* Stats Row */}
      <section className="border-b border-gray-800 bg-black/20">
        <div className="max-w-7xl mx-auto px-4 py-8 grid grid-cols-2 md:grid-cols-4 gap-6">
          <div className="space-y-1">
            <p className="text-gray-500 font-mono text-xs uppercase">Model Accuracy (MAE)</p>
            <p className="text-2xl font-bold text-white">0.142s</p>
          </div>
          <div className="space-y-1">
            <p className="text-gray-500 font-mono text-xs uppercase">Races Processed</p>
            <p className="text-2xl font-bold text-white">{availableRaces.length} / {fullCalendar.length}</p>
          </div>
          <div className="space-y-1">
            <p className="text-gray-500 font-mono text-xs uppercase">Data Points</p>
            <p className="text-2xl font-bold text-white">4.2M+</p>
          </div>
          <div className="space-y-1">
            <p className="text-gray-500 font-mono text-xs uppercase">Prediction Engine</p>
            <p className="text-2xl font-bold text-white">Stacking Regressor</p>
          </div>
        </div>
      </section>

      {/* Calendar Grid */}
      {/* Championships Standings (Constructors + Drivers) */}
      {latestStandings &&
        (latestStandings.constructors.length > 0 ||
          latestStandings.drivers.length > 0) && (
        <section className="max-w-7xl mx-auto px-4 pt-12">
          <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
            <div className="flex items-center gap-3">
              <Trophy className="text-yellow-400" size={24} />
              <div>
                <h2 className="text-2xl font-bold tracking-tight text-white">
                  2026 Championship Standings
                </h2>
                <p className="text-xs text-gray-500">
                  Official standings after {latestStandings.event} (R{latestStandings.round})
                </p>
              </div>
            </div>
            <Link
              href={`/race/${latestStandings.round}`}
              className="inline-flex items-center text-xs font-bold uppercase tracking-wider text-f1red hover:text-red-400 transition-colors"
            >
              View Constructors&apos; Battle <ChevronRight size={14} className="ml-1" />
            </Link>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Drivers' Championship Table */}
            {latestStandings.drivers.length > 0 && (
              <div className="rounded-xl bg-f1dark border border-gray-800 overflow-hidden shadow-xl">
                <div className="px-4 py-3 border-b border-gray-800 bg-black/30 flex items-center justify-between">
                  <h3 className="text-sm font-bold uppercase tracking-wider text-white">
                    Drivers&apos; Championship
                  </h3>
                  <span className="text-[11px] font-mono text-gray-500">
                    Top {latestStandings.drivers.length}
                  </span>
                </div>
                <div className="overflow-x-auto max-h-[440px] overflow-y-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="bg-black/40 text-[11px] uppercase tracking-wider text-gray-500 border-b border-gray-800 sticky top-0">
                      <tr>
                        <th className="py-2.5 px-4 w-14">Pos</th>
                        <th className="py-2.5 px-4">Driver</th>
                        <th className="py-2.5 px-4">Team</th>
                        <th className="py-2.5 px-4 text-right">Pts</th>
                        <th className="py-2.5 px-4 text-right">Gap</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-800/60">
                      {latestStandings.drivers.map((d) => {
                        const leaderPts = latestStandings.drivers[0]?.points ?? d.points;
                        const gap = leaderPts - d.points;
                        return (
                          <tr key={d.driver} className="hover:bg-white/[0.02] transition-colors">
                            <td className="py-2.5 px-4 font-bold text-gray-300">P{d.position}</td>
                            <td className="py-2.5 px-4">
                              <div className="flex items-center gap-2.5">
                                <span
                                  className="w-1.5 h-4 rounded-sm"
                                  style={{ background: d.color }}
                                />
                                <span className="font-mono font-bold text-white">{d.driver}</span>
                              </div>
                            </td>
                            <td className="py-2.5 px-4 text-xs text-gray-400 truncate max-w-[140px]">
                              {d.team}
                            </td>
                            <td className="py-2.5 px-4 text-right font-mono font-bold text-white">
                              {d.points.toFixed(0)}
                            </td>
                            <td className="py-2.5 px-4 text-right font-mono text-xs text-gray-400">
                              {gap === 0 ? "—" : `-${gap.toFixed(0)}`}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* Constructors' Championship Table */}
            {latestStandings.constructors.length > 0 && (
              <div className="rounded-xl bg-f1dark border border-gray-800 overflow-hidden shadow-xl">
                <div className="px-4 py-3 border-b border-gray-800 bg-black/30 flex items-center justify-between">
                  <h3 className="text-sm font-bold uppercase tracking-wider text-white">
                    Constructors&apos; Championship
                  </h3>
                  <span className="text-[11px] font-mono text-gray-500">
                    {latestStandings.constructors.length} Teams
                  </span>
                </div>
                <div className="overflow-x-auto max-h-[440px] overflow-y-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="bg-black/40 text-[11px] uppercase tracking-wider text-gray-500 border-b border-gray-800 sticky top-0">
                      <tr>
                        <th className="py-2.5 px-4 w-14">Pos</th>
                        <th className="py-2.5 px-4">Constructor</th>
                        <th className="py-2.5 px-4 text-right">Pts</th>
                        <th className="py-2.5 px-4 text-right">Gap</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-800/60">
                      {latestStandings.constructors.map((c) => {
                        const leaderPts = latestStandings.constructors[0]?.points ?? c.points;
                        const gap = leaderPts - c.points;
                        return (
                          <tr key={c.team} className="hover:bg-white/[0.02] transition-colors">
                            <td className="py-2.5 px-4 font-bold text-gray-300">P{c.position}</td>
                            <td className="py-2.5 px-4">
                              <div className="flex items-center gap-3">
                                <span
                                  className="w-1.5 h-5 rounded-sm"
                                  style={{ background: c.color }}
                                />
                                <span className="font-semibold text-white">{c.team}</span>
                              </div>
                            </td>
                            <td className="py-2.5 px-4 text-right font-mono font-bold text-white">
                              {c.points.toFixed(0)}
                            </td>
                            <td className="py-2.5 px-4 text-right font-mono text-xs text-gray-400">
                              {gap === 0 ? "—" : `-${gap.toFixed(0)}`}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </section>
      )}

      {/* Model Calibration & Accuracy Trend */}
      {accuracyHistory && accuracyHistory.rounds.length > 0 && (
        <section className="max-w-7xl mx-auto px-4 pt-10">
          <ModelAccuracyChart data={accuracyHistory} />
        </section>
      )}

      {/* Sprint vs Grand Prix Efficiency (2021+ Star Schema Gold) */}
      {sprintVsRace.length > 0 && (
        <section className="max-w-7xl mx-auto px-4 pt-10">
          <SprintVsRacePanel rows={sprintVsRace} />
        </section>
      )}

      {/* Interactive World Calendar Circuit DNA Geo Map */}
      {circuitDna.length > 0 && (
        <section className="max-w-7xl mx-auto px-4 pt-10">
          <WorldCalendarMap circuits={circuitDna} />
        </section>
      )}

      <section className="max-w-7xl mx-auto px-4 py-16">
        <div className="flex items-center justify-between mb-8">
          <div>
            <h2 className="text-3xl font-bold text-white mb-2">2026 Season Calendar</h2>
            <p className="text-gray-400">Select a completed race to view predictive analytics and AI insights.</p>
          </div>
          <Calendar size={32} className="text-gray-600" />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {fullCalendar.map((race) => {
            const isAvailable = availableRaces.some(r => r.round === race.round);
            // Mark the next race dynamically — the first future round, not a hardcoded number.
            const isNext = nextRace?.round === race.round;

            return (
              <div 
                key={race.round}
                className={`relative rounded-xl border p-5 transition-all duration-300 ${
                  isAvailable 
                    ? "bg-f1dark border-gray-700 hover:border-f1red/50 hover:bg-gray-900" 
                    : isNext
                    ? "bg-f1red/5 border-f1red/30"
                    : "bg-black/30 border-gray-800 opacity-60 grayscale"
                }`}
              >
                {isNext && (
                  <div className="absolute top-0 right-0 bg-f1red text-white text-[10px] font-bold px-2 py-1 rounded-bl-lg rounded-tr-xl uppercase tracking-wider">
                    Next Race
                  </div>
                )}
                
                <div className="flex items-start justify-between mb-4">
                  <span className="text-4xl font-black text-gray-800">
                    {race.round.toString().padStart(2, '0')}
                  </span>
                  {isAvailable && (
                    <div className="w-2 h-2 rounded-full bg-green-500 shadow-[0_0_8px_#22c55e]"></div>
                  )}
                </div>
                
                <h3 className={`text-lg font-bold mb-1 ${isAvailable ? "text-white" : "text-gray-400"}`}>
                  {race.name}
                </h3>
                
                <div className="flex items-center gap-2 text-sm text-gray-500 font-mono mb-6">
                  <Clock size={14} />
                  {race.date}
                </div>

                {isAvailable ? (
                  <Link 
                    href={`/race/${race.round}`}
                    className="inline-flex items-center text-sm font-bold text-f1red hover:text-red-400 transition-colors"
                  >
                    View Intelligence <ChevronRight size={16} className="ml-1" />
                  </Link>
                ) : (
                  <span className="inline-flex items-center text-sm font-medium text-gray-600">
                    Awaiting Data
                  </span>
                )}
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
