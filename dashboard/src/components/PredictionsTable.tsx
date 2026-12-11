import type {
  PredictionRow,
  ActualResult,
  DriverCircuitHistoryRow,
} from "../utils/fileReader";
import { TeamLogo } from "./TeamLogo";

interface PredictionsTableProps {
  data: (PredictionRow | ActualResult)[];
  view: "predicted" | "actual";
  circuitHistory?: Record<string, DriverCircuitHistoryRow>;
}

const TEAM_COLORS: Record<string, string> = {
  Mercedes: "bg-[#00d2be]",
  Ferrari: "bg-[#dc0000]",
  McLaren: "bg-[#ff8700]",
  "Red Bull Racing": "bg-[#0600ef]",
  "Red Bull": "bg-[#0600ef]",
  "Aston Martin": "bg-[#006f62]",
  "Aston Martin Aramco": "bg-[#006f62]",
  Alpine: "bg-[#0090ff]",
  Williams: "bg-[#005aff]",
  "Racing Bulls": "bg-[#4e7c9b]",
  "RB": "bg-[#4e7c9b]",
  Haas: "bg-[#b6babd]",
  "Haas F1 Team": "bg-[#b6babd]",
  Audi: "bg-[#a5a5a5]",
  "Sauber": "bg-[#52e252]",
  "Kick Sauber": "bg-[#52e252]",
  Cadillac: "bg-[#ffffff]",
};

function getTeamColor(team: string) {
  return TEAM_COLORS[team] ?? "bg-gray-500";
}

export function PredictionsTable({
  data,
  view,
  circuitHistory,
}: PredictionsTableProps) {
  return (
    <div className="w-full">
      <table className="w-full text-left text-sm">
        <thead className="text-xs md:text-sm uppercase tracking-widest text-gray-500 border-b border-white/5">
          <tr>
            <th className="px-4 py-3 font-medium w-12">Pos</th>
            <th className="px-4 py-3 font-medium">Driver</th>
            <th className="px-4 py-3 font-medium">Team</th>
            <th className="px-4 py-3 font-medium text-right">Time / Gap</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/5">
          {data.map((row, idx) => {
            const isPredicted = view === "predicted";
            const driver = isPredicted ? (row as PredictionRow).Driver : (row as ActualResult).driver;
            const team = isPredicted ? (row as PredictionRow).Team : (row as ActualResult).team;
            const position = isPredicted 
              ? (row as PredictionRow).predicted_position 
              : (row as ActualResult).position;
            
            // For predicted: P1 shows its absolute predicted lap time, others show gap to P1
            const p1LapTime = isPredicted
              ? parseFloat(
                  (data[0] as PredictionRow).predicted_laptime_stack_s ||
                    (data[0] as PredictionRow).predicted_laptime_xgb_s
                )
              : 0;

            const myLapTime = isPredicted
              ? parseFloat(
                  (row as PredictionRow).predicted_laptime_stack_s ||
                    (row as PredictionRow).predicted_laptime_xgb_s
                )
              : 0;

            const displayTime = isPredicted
              ? idx === 0
                ? `${myLapTime.toFixed(3)}s`
                : `+${(myLapTime - p1LapTime).toFixed(3)}s`
              : (row as ActualResult).time ?? (row as ActualResult).gap ?? "--";

            return (
              <tr key={idx} className="hover:bg-white/5 transition-colors group">
                <td className="px-4 py-4 whitespace-nowrap">
                  <span className={`text-xs md:text-sm font-bold ${
                    idx === 0 ? "text-yellow-500" :
                    idx === 1 ? "text-gray-300" :
                    idx === 2 ? "text-amber-600" :
                    "text-gray-500"
                  }`}>
                    P{position || idx + 1}
                  </span>
                </td>

                <td className="px-4 py-4 whitespace-nowrap">
                  <div className="flex items-center gap-2.5">
                    <TeamLogo team={team} size={20} />
                    <div className="flex items-center gap-2">
                      <span className="text-sm md:text-base font-bold text-white group-hover:text-red-400 transition-colors">
                        {driver}
                      </span>
                      {(() => {
                        const hist = circuitHistory?.[driver.toUpperCase()];
                        if (!hist || hist.starts <= 0) return null;
                        if (hist.wins > 0) {
                          return (
                            <span
                              title={`${hist.driver_name} at this circuit (2014+): ${hist.wins}W, ${hist.podiums}P in ${hist.starts} starts`}
                              className="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold bg-amber-500/15 text-amber-400 border border-amber-500/30"
                            >
                              {hist.wins}W{hist.podiums > hist.wins ? `·${hist.podiums}P` : ""}
                            </span>
                          );
                        }
                        if (hist.podiums > 0) {
                          return (
                            <span
                              title={`${hist.driver_name} at this circuit (2014+): ${hist.podiums} podiums in ${hist.starts} starts`}
                              className="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold bg-sky-500/15 text-sky-400 border border-sky-500/30"
                            >
                              {hist.podiums}P
                            </span>
                          );
                        }
                        return null;
                      })()}
                    </div>
                  </div>
                </td>

                <td className="px-4 py-4 whitespace-nowrap">
                  <span className="text-gray-400 text-xs md:text-sm truncate">{team}</span>
                </td>

                <td className="px-4 py-4 whitespace-nowrap text-right">
                  <span className="font-mono text-sm md:text-base text-gray-300">
                    {displayTime}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
