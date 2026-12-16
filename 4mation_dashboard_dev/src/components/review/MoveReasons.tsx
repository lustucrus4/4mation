import { gameWords } from "../../lib/winLine";
import { Star } from "../ui/icons";

function ReasonCard({
  title,
  color,
  lines,
}: {
  title: React.ReactNode;
  color: string;
  lines: string[];
}) {
  return (
    <div className="min-w-0 flex-[1_1_240px] rounded-[10px] border px-4 py-3.5" style={{ borderColor: color }}>
      <p className="text-sm font-medium uppercase tracking-[1.5px]" style={{ color }}>
        {title}
      </p>
      {lines.length > 0 && (
        <ul className="mt-2 list-disc space-y-1 pl-5 text-[15px] leading-normal text-tx2">
          {lines.map((r) => (
            <li key={r}>{gameWords(r)}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** Pourquoi le meilleur coup est bon, et ce qui cloche avec le coup joué (textes de l'API). */
export default function MoveReasons({
  best,
  bestReasons,
  playedReasons,
  title,
  playedTitle,
  playedColor = "var(--color-ora)",
}: {
  best?: { row: number; col: number } | [number, number] | null;
  bestReasons?: string[];
  playedReasons?: string[];
  title?: string;
  playedTitle?: string;
  playedColor?: string;
}) {
  const b = Array.isArray(best) ? { row: best[0], col: best[1] } : best;
  const hasPlayed = !!playedReasons?.length || !!playedTitle;
  const hasBest = !!bestReasons?.length;
  if (!hasPlayed && !hasBest) return null;
  return (
    <div className="mt-4 flex flex-wrap gap-3">
      {hasPlayed && (
        <ReasonCard title={playedTitle ?? "Votre coup"} color={playedColor} lines={playedReasons ?? []} />
      )}
      {hasBest && (
        <ReasonCard
          title={
            <>
              {title ?? "Meilleur coup"}
              {b ? (
                <>
                  {" · "}
                  <Star size={13} /> ({b.row + 1},{b.col + 1})
                </>
              ) : null}
            </>
          }
          color="var(--color-ok)"
          lines={bestReasons ?? []}
        />
      )}
    </div>
  );
}
