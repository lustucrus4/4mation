import { useQuery } from "@tanstack/react-query";
import { ErrorNote, H2, Kicker, PageTitle, Section, StatBox } from "../../components/ui/kit";
import { fetchRlMetrics, fetchRlStatus, type RlMetric } from "../../lib/rlApi";

function selfPlayRate(m: RlMetric): number | null | undefined {
  return m.self_play_win_rate_p1 ?? m.self_play_win_rate;
}

function pct(v: number | undefined | null): string {
  if (v == null || Number.isNaN(v)) return "…";
  return `${(v * 100).toFixed(1).replace(".", ",")} %`;
}

function duration(sec: number | undefined | null): string {
  if (sec == null || sec <= 0) return "…";
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  return h > 0 ? `${h} h ${m} min` : `${m} min`;
}

const int = (n: number | undefined | null) => (n == null ? "…" : n.toLocaleString("fr-FR"));

/** Courbe d'une mesure entre 0 et 100 %, avec repère à 50 %. */
function Curve({ title, values, color }: { title: string; values: number[]; color: string }) {
  const w = 320;
  const h = 72;
  const last = values.length ? values[values.length - 1] : null;
  const pts = values
    .map((v, i) => `${(i / Math.max(1, values.length - 1)) * w},${h - Math.max(0, Math.min(1, v)) * h}`)
    .join(" ");
  return (
    <div className="min-w-0 rounded-lg border border-line px-4 py-3.5">
      <div className="flex items-baseline justify-between gap-3">
        <p className="text-[15px] font-medium">{title}</p>
        <p className="font-mono text-[15px]" style={{ color }}>
          {pct(last)}
        </p>
      </div>
      {values.length >= 2 ? (
        <svg
          viewBox={`0 0 ${w} ${h}`}
          preserveAspectRatio="none"
          className="mt-3 h-[72px] w-full overflow-visible"
          role="img"
          aria-label={`${title} : ${values.length} mesures, dernière à ${pct(last)}`}
        >
          <line x1="0" x2={w} y1={h / 2} y2={h / 2} stroke="var(--color-line2)" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />
          <polyline fill="none" stroke={color} strokeWidth="2" points={pts} vectorEffect="non-scaling-stroke" />
        </svg>
      ) : (
        <p className="mt-3 text-sm text-mut">Pas assez de mesures pour tracer une courbe.</p>
      )}
      <p className="mt-2 font-mono text-[13px] text-dim">
        {values.length} mesure{values.length > 1 ? "s" : ""} · pointillé à 50 %
      </p>
    </div>
  );
}

function eventLabel(event: string): string {
  if (event === "self_play") return "Parties contre lui-même";
  if (event.startsWith("eval_level")) return `Mesure contre le niveau ${event.replace(/\D/g, "")}`;
  return event;
}

export default function BrainTrainingPage() {
  const statusQ = useQuery({
    queryKey: ["rl-status"],
    queryFn: fetchRlStatus,
    refetchInterval: (q) => (q.state.data?.running ? 2000 : 5000),
  });
  const metricsQ = useQuery({
    queryKey: ["rl-metrics"],
    queryFn: () => fetchRlMetrics(400),
    refetchInterval: () => (statusQ.data?.running ? 3000 : 10000),
  });

  const status = statusQ.data;
  const metrics = metricsQ.data ?? [];
  const selfPlay = metrics.filter((m) => m.event === "self_play").map((m) => selfPlayRate(m) ?? 0);
  const vs3 = metrics
    .filter((m) => m.event.replace("_", "").startsWith("evallevel") && m.eval_vs_level3 != null)
    .map((m) => m.eval_vs_level3 ?? 0);
  const vs5 = metrics
    .filter((m) => m.event.replace("_", "").startsWith("evallevel") && m.eval_vs_level5 != null)
    .map((m) => m.eval_vs_level5 ?? 0);

  return (
    <div>
      <Kicker>Développement</Kicker>
      <PageTitle>Entraînement du cerveau</PageTitle>
      <p className="mt-3 max-w-[720px] text-[17px] leading-normal text-mut">
        Suivi de l’apprentissage par parties contre lui-même, avec des mesures régulières contre
        les niveaux de référence.
      </p>

      {statusQ.isError && (
        <ErrorNote>Les données d’entraînement sont injoignables pour le moment.</ErrorNote>
      )}
      {status && !status.running && (
        <p className="mt-5 rounded-md border border-warn px-3.5 py-2.5 text-[15px] leading-normal text-warn">
          Entraînement à l’arrêt : les chiffres ci-dessous sont ceux de la dernière campagne.
        </p>
      )}

      <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-4">
        <StatBox
          label="État"
          value={status ? (status.running ? "En cours" : "À l’arrêt") : "…"}
          color={status?.running ? "var(--color-ok)" : undefined}
        />
        <StatBox label="Étape" value={int(status?.step)} />
        <StatBox label="Parties jouées" value={int(status?.total_games)} />
        <StatBox
          label="Débit"
          value={status?.games_per_sec ? `${Math.round(status.games_per_sec).toLocaleString("fr-FR")} /s` : "…"}
        />
        <StatBox label="Contre le niveau 3" value={pct(status?.last_eval_vs_level3)} />
        <StatBox label="Contre le niveau 5" value={pct(status?.last_eval_vs_level5)} />
        <StatBox label="Cœurs utilisés" value={int(status?.cores)} />
        <StatBox label="Temps restant" value={duration(status?.eta_seconds)} />
      </div>

      {status?.message && (
        <p className="mt-4 break-words text-[15px] leading-normal text-mut">
          {status.message}
          {status.checkpoint ? (
            <span className="mt-1 block break-all font-mono text-[13px] text-dim">{status.checkpoint}</span>
          ) : null}
        </p>
      )}

      <Section>
        <H2>Taux de victoire</H2>
        <div className="mt-3.5 grid gap-3 md:grid-cols-3">
          <Curve title="Rose, contre lui-même" values={selfPlay} color="var(--color-rose)" />
          <Curve title="Contre le niveau 3" values={vs3} color="var(--color-bleu)" />
          <Curve title="Contre le niveau 5" values={vs5} color="var(--color-ok)" />
        </div>
      </Section>

      <Section>
        <H2>Dernières mesures</H2>
        {metrics.length === 0 ? (
          <p className="mt-2.5 text-[15px] text-mut">
            {metricsQ.isLoading ? "Chargement…" : "Aucune mesure enregistrée."}
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-[15px]">
              <thead>
                <tr className="text-[13px] uppercase tracking-[1px] text-mut">
                  <th className="py-2 pr-3 font-medium">Étape</th>
                  <th className="py-2 pr-3 font-medium">Mesure</th>
                  <th className="py-2 pr-3 text-right font-medium">Contre lui-même</th>
                  <th className="py-2 pr-3 text-right font-medium">Niveau 3</th>
                  <th className="py-2 pr-3 text-right font-medium">Niveau 5</th>
                  <th className="py-2 text-right font-medium">Parties /s</th>
                </tr>
              </thead>
              <tbody className="font-mono text-sm">
                {[...metrics]
                  .reverse()
                  .slice(0, 24)
                  .map((m, i) => {
                    const isEval = m.event.startsWith("eval_level");
                    return (
                      <tr key={`${m.step}-${m.event}-${i}`} className="border-t border-line">
                        <td className="py-2 pr-3">{int(m.step)}</td>
                        <td className="py-2 pr-3 font-sans text-[15px] text-tx2">{eventLabel(m.event)}</td>
                        <td className="py-2 pr-3 text-right">{pct(selfPlayRate(m))}</td>
                        <td className="py-2 pr-3 text-right">{isEval ? pct(m.eval_vs_level3) : ""}</td>
                        <td className="py-2 pr-3 text-right">{isEval ? pct(m.eval_vs_level5) : ""}</td>
                        <td className="py-2 text-right">
                          {m.games_per_sec != null ? m.games_per_sec.toFixed(1).replace(".", ",") : ""}
                        </td>
                      </tr>
                    );
                  })}
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </div>
  );
}
