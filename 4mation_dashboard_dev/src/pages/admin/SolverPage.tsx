import { useQuery } from "@tanstack/react-query";
import RuleDiagram, { type CellValue, type HighlightKind } from "../../components/learn/RuleDiagram";
import { ErrorNote, H2, Kicker, PageTitle, Section, StatBox, Tag } from "../../components/ui/kit";
import { apiFetch } from "../../lib/api";

interface Cell {
  row: number;
  col: number;
}

interface SolvedPosition {
  hash?: string;
  board?: number[][];
  best_move?: Cell | null;
  last_move?: Cell | null;
  result: string;
  win_rate: number;
}

interface SolverStatus {
  status?: string;
  total_positions_solved?: number;
  total_positions_target?: number | null;
  progress_percent?: number | null;
  progress_unknown?: boolean;
  positions_per_second?: number;
  eta_seconds?: number | null;
  started_at?: string;
  last_update?: string;
  current_phase?: string;
  phase_label?: string;
  db_available?: boolean;
  recent_positions?: SolvedPosition[];
}

interface WorkStats {
  pending?: number;
  in_progress?: number;
  active_worker_count?: number;
  active_workers?: { worker_id: string; positions_in_progress: number; last_claim?: string }[];
}

const POLL_MS = 2500;
const int = (n: number | undefined | null) => (n == null ? "…" : n.toLocaleString("fr-FR"));

function duration(seconds: number | null | undefined): string {
  if (seconds == null || Number.isNaN(seconds)) return "…";
  const s = Math.max(0, Math.floor(seconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (h > 0) return `${h} h ${m} min`;
  if (m > 0) return `${m} min ${s % 60} s`;
  return `${s} s`;
}

function elapsedSince(iso?: string): number | null {
  if (!iso) return null;
  const start = new Date(iso).getTime();
  return Number.isNaN(start) ? null : (Date.now() - start) / 1000;
}

const STATES: Record<string, { text: string; color: string }> = {
  en_cours: { text: "En cours", color: "var(--color-ok)" },
  calcul_long: { text: "Calcul long", color: "var(--color-ok)" },
  rechargement: { text: "Rechargement", color: "var(--color-warn)" },
  pause: { text: "En pause", color: "var(--color-warn)" },
  termine: { text: "Terminé", color: "var(--color-mut)" },
};

const PHASES: Record<string, string> = {
  endgame: "Fin de partie",
  midgame: "Milieu de partie",
  opening: "Ouverture",
  complet: "Complet",
  full: "Exploration",
};

const RESULTS: Record<string, { text: string; color: string }> = {
  W: { text: "Victoire", color: "var(--color-ok)" },
  L: { text: "Défaite", color: "var(--color-bad)" },
  D: { text: "Nul", color: "var(--color-mut)" },
};

function progressText(pct: number | null, solved: number): string {
  if (pct == null) return solved > 0 ? "Exploration en cours" : "…";
  const v = Math.min(100, Math.max(0, pct));
  if (v > 0 && v < 0.01) return "< 0,01 %";
  if (v > 0 && v < 0.1) return `${v.toFixed(2).replace(".", ",")} %`;
  return `${v.toFixed(1).replace(".", ",")} %`;
}

function highlightsOf(p: SolvedPosition): Record<string, HighlightKind> {
  const out: Record<string, HighlightKind> = {};
  if (p.last_move && p.board?.[p.last_move.row]?.[p.last_move.col]) {
    out[`${p.last_move.row},${p.last_move.col}`] = "last";
  }
  if (p.best_move) out[`${p.best_move.row},${p.best_move.col}`] = "best";
  return out;
}

export default function SolverPage() {
  const statusQ = useQuery({
    queryKey: ["solver-status"],
    queryFn: () => apiFetch<SolverStatus>("/api/solver/status"),
    refetchInterval: POLL_MS,
  });
  const workQ = useQuery({
    queryKey: ["solver-work"],
    queryFn: () => apiFetch<WorkStats>("/api/solver/work/stats"),
    refetchInterval: POLL_MS,
  });

  const data = statusQ.data;
  const work = workQ.data;
  const solved = data?.total_positions_solved ?? 0;
  const pct = !data || data.progress_unknown ? null : (data.progress_percent ?? 0);
  const state = data?.status ? (STATES[data.status] ?? { text: data.status, color: "var(--color-mut)" }) : null;
  const workers = work?.active_workers ?? [];
  const recent = data?.recent_positions ?? [];

  return (
    <div>
      <Kicker>Développement</Kicker>
      <PageTitle>Avancement du solveur</PageTitle>
      <p className="mt-3 max-w-[720px] text-[17px] leading-normal text-mut">
        Résolution exhaustive et progressive des positions du plateau 7×7.
      </p>

      {statusQ.isError && <ErrorNote>Le solveur est injoignable pour le moment.</ErrorNote>}
      {data && data.db_available === false && (
        <ErrorNote>La base des positions résolues est absente sur le serveur.</ErrorNote>
      )}

      <div className="mt-6 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <p className="font-mono text-[clamp(26px,6vw,40px)] font-medium leading-tight">
          {data ? progressText(pct, solved) : "…"}
        </p>
        {state && <Tag color={state.color}>{state.text}</Tag>}
      </div>
      <div
        className="mt-3 h-2.5 overflow-hidden rounded-[5px] bg-panel shadow-[inset_0_0_0_1px_var(--color-line2)]"
        role="progressbar"
        aria-label="Part des positions résolues"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(pct ?? 0)}
      >
        <div className="h-full bg-tx transition-all duration-500" style={{ width: `${Math.min(100, Math.max(0, pct ?? 0))}%` }} />
      </div>
      <p className="mt-2 font-mono text-[13px] text-dim">
        Dernière mise à jour : {data?.last_update ? new Date(data.last_update).toLocaleString("fr-FR") : "…"}
      </p>

      <div className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-3">
        <StatBox label="Positions résolues" value={data ? int(solved) : "…"} />
        <StatBox
          label="Espace estimé"
          value={
            !data
              ? "…"
              : data.progress_unknown || data.total_positions_target == null
                ? "Estimation en cours"
                : `~${int(data.total_positions_target)}`
          }
        />
        <StatBox
          label="Vitesse"
          value={data?.positions_per_second ? `${int(data.positions_per_second)} /s` : "…"}
        />
        <StatBox label="Temps restant" value={data?.eta_seconds != null ? `~${duration(data.eta_seconds)}` : "…"} />
        <StatBox label="Durée écoulée" value={duration(elapsedSince(data?.started_at))} />
        <StatBox
          label="Phase"
          value={data ? (data.phase_label ?? PHASES[data.current_phase ?? ""] ?? data.current_phase ?? "…") : "…"}
        />
      </div>

      <Section>
        <H2>Machines de calcul</H2>
        <div className="mt-3.5 grid grid-cols-3 gap-3">
          <StatBox label="En attente" value={int(work?.pending)} />
          <StatBox label="En cours" value={int(work?.in_progress)} />
          <StatBox label="Machines actives" value={int(work?.active_worker_count)} />
        </div>
        {workers.length > 0 ? (
          <ul className="mt-3.5 border-t border-line">
            {workers.map((w) => (
              <li key={w.worker_id} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5 border-b border-line py-2.5">
                <span className="break-all font-mono text-[15px]">{w.worker_id}</span>
                <span className="font-mono text-[13px] text-mut">
                  {int(w.positions_in_progress)} positions
                  {w.last_claim
                    ? ` · ${new Date(`${w.last_claim.replace(" ", "T")}Z`).toLocaleString("fr-FR")}`
                    : ""}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-3 text-[15px] text-mut">
            {workQ.isError ? "État des machines indisponible." : "Aucune machine active pour l’instant."}
          </p>
        )}
      </Section>

      <Section>
        <H2>Derniers coups calculés</H2>
        {recent.length === 0 ? (
          <p className="mt-2.5 text-[15px] text-mut">Aucune position récente pour l’instant.</p>
        ) : (
          <div className="mt-3.5 grid grid-cols-2 gap-x-4 gap-y-5 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
            {recent.map((p, i) => {
              const res = RESULTS[p.result] ?? { text: p.result, color: "var(--color-mut)" };
              return (
                <div key={`${p.hash ?? "p"}-${i}`} className="min-w-0">
                  {p.board?.length ? (
                    <RuleDiagram compact board={p.board as CellValue[][]} highlights={highlightsOf(p)} />
                  ) : (
                    <p className="text-sm text-mut">Plateau indisponible</p>
                  )}
                  <p className="mt-2 flex items-baseline justify-between gap-2">
                    <Tag color={res.color}>{res.text}</Tag>
                    <span className="font-mono text-[13px] text-mut">
                      {(p.win_rate * 100).toFixed(1).replace(".", ",")} %
                    </span>
                  </p>
                  <p className="truncate font-mono text-[12px] text-dim" title={p.hash}>
                    {(p.hash ?? "").slice(0, 10)}
                  </p>
                </div>
              );
            })}
          </div>
        )}
      </Section>
    </div>
  );
}
