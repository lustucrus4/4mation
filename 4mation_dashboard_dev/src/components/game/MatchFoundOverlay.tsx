import { SideSquare } from "../ui/kit";

export interface MatchIntro {
  youName: string;
  opponentName: string;
  opponentElo: number;
  yourColor: number;
}

/** Annonce de l'adversaire trouvé, posée quelques secondes sur le plateau. */
export default function MatchFoundOverlay({ intro }: { intro: MatchIntro }) {
  const other = intro.yourColor === 1 ? 2 : 1;
  return (
    <div
      className="absolute inset-0 z-20 grid place-items-center p-3"
      role="status"
      aria-live="polite"
      aria-label={`Adversaire trouvé : ${intro.youName} contre ${intro.opponentName}`}
    >
      <div className="absolute inset-0 rounded-2xl bg-tray/85" />
      <div className="panel-in relative w-full max-w-md rounded-[10px] border border-tx bg-panel px-5 py-6">
        <p className="text-sm font-medium uppercase tracking-[1.5px] text-mut">Adversaire trouvé</p>
        <div className="mt-4 space-y-2.5 text-lg font-semibold">
          <p className="flex items-center gap-3">
            <SideSquare player={intro.yourColor} />
            <span className="min-w-0 truncate">{intro.youName}</span>
            <span className="ml-auto whitespace-nowrap text-sm font-normal text-mut">
              vous · {intro.yourColor === 1 ? "en premier" : "en second"}
            </span>
          </p>
          <p className="flex items-center gap-3">
            <SideSquare player={other} />
            <span className="min-w-0 truncate">{intro.opponentName}</span>
            <span className="ml-auto whitespace-nowrap font-mono text-sm font-normal text-mut">
              {intro.opponentElo} Elo
            </span>
          </p>
        </div>
        <p className="mt-4 text-[15px] text-mut">La partie commence dans un instant…</p>
        <div className="match-found-progress mt-3 h-1 overflow-hidden rounded-full bg-line2">
          <div className="h-full bg-tx" />
        </div>
      </div>
    </div>
  );
}
