import Head from "next/head";
import Link from "next/link";
import { ArrowLeft, Trophy } from "lucide-react";
import { HistoricalAnalyticsHub } from "../components/HistoricalAnalyticsHub";
import {
  getConstructorDominance,
  getDriverDominance,
  getHistoricalConstructorStandings,
  getHistoricalDriverStandings,
  type ConstructorDominanceRow,
  type DriverDominanceRow,
  type HistoricalConstructorStandingRow,
  type HistoricalDriverStandingRow,
} from "../utils/fileReader";

interface HistoryPageProps {
  driverStandings: HistoricalDriverStandingRow[];
  constructorStandings: HistoricalConstructorStandingRow[];
  driverDominance: DriverDominanceRow[];
  constructorDominance: ConstructorDominanceRow[];
}

export async function getStaticProps() {
  const year = 2026;
  return {
    props: {
      driverStandings: getHistoricalDriverStandings(year),
      constructorStandings: getHistoricalConstructorStandings(year),
      driverDominance: getDriverDominance(year),
      constructorDominance: getConstructorDominance(year),
    },
    revalidate: 3600,
  };
}

export default function HistoryPage({
  driverStandings,
  constructorStandings,
  driverDominance,
  constructorDominance,
}: HistoryPageProps) {
  return (
    <div className="min-h-screen bg-f1darker text-white">
      <Head>
        <title>Historical Intelligence Hub (1950–2026) | F1 Predictions</title>
        <meta
          name="description"
          content="FIA-accurate World Championship standings (1950–2026), all-time Hall of Fame dominance index, and multi-season head-to-head rivalry trajectories."
        />
      </Head>

      <nav className="border-b border-gray-800 bg-black/60 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 min-h-16 py-2.5 sm:py-0 flex items-center justify-between gap-3">
          <Link
            id="back-to-main-page-button"
            href="/"
            className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-gray-900 border border-gray-800 text-xs sm:text-sm text-gray-200 hover:text-white hover:border-f1red/60 whitespace-nowrap transition"
          >
            <ArrowLeft size={16} />
            <span className="sm:hidden">Dashboard</span>
            <span className="hidden sm:inline">Back to Main Dashboard</span>
          </Link>
          <div className="flex items-center gap-2 text-xs font-mono text-gray-400 whitespace-nowrap">
            <Trophy size={14} className="text-f1red shrink-0" />
            <span>F1 Archive · 1950–2026</span>
          </div>
        </div>
      </nav>

      <main className="max-w-7xl mx-auto px-4 py-10 space-y-8">
        <header className="space-y-3 border-b border-gray-800 pb-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-f1red/10 border border-f1red/30 text-f1red text-xs font-mono uppercase tracking-wider">
            77 Seasons · Formula 1 Championship Archive
          </div>
          <h1 className="text-3xl md:text-4xl font-black tracking-tight text-white">
            F1 Historical Intelligence Hub
          </h1>
          <p className="text-gray-400 max-w-3xl text-sm md:text-base">
            Explore FIA-accurate Driver &amp; Constructor Championship standings
            from 1950 through the completed 2026 season, compare all-time
            dominance with era-normalized efficiency, and trace legendary
            head-to-head rivalries.
          </p>
        </header>

        <HistoricalAnalyticsHub
          driverStandings={driverStandings}
          constructorStandings={constructorStandings}
          driverDominance={driverDominance}
          constructorDominance={constructorDominance}
        />
      </main>
    </div>
  );
}
