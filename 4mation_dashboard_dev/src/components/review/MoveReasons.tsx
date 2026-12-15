/** Pourquoi le meilleur coup est bon, et ce qui cloche avec le coup joué (textes de l'API). */
export default function MoveReasons({
  best,
  bestReasons,
  playedReasons,
  title,
}: {
  best?: { row: number; col: number } | [number, number] | null;
  bestReasons?: string[];
  playedReasons?: string[];
  title?: string;
}) {
  const b = Array.isArray(best) ? { row: best[0], col: best[1] } : best;
  if (!bestReasons?.length && !playedReasons?.length) return null;
  return (
    <div className="mt-2 space-y-2 text-sm">
      {playedReasons && playedReasons.length > 0 && (
        <div>
          <p className="text-xs font-bold uppercase tracking-wide text-p1/90">Votre coup</p>
          <ul className="mt-0.5 list-disc space-y-0.5 pl-5 text-white/80">
            {playedReasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </div>
      )}
      {bestReasons && bestReasons.length > 0 && (
        <div>
          <p className="text-xs font-bold uppercase tracking-wide text-gold">
            {title ?? "Meilleur coup"}
            {b ? ` ★ (${b.row + 1},${b.col + 1})` : ""}
          </p>
          <ul className="mt-0.5 list-disc space-y-0.5 pl-5 text-white/80">
            {bestReasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
