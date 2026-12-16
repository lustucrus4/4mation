/**
 * Compte fictif pour le développement local (jamais dans un build de production).
 *
 *   VITE_MOCK_ACCOUNT=user  npm run dev   → joueur connecté
 *   VITE_MOCK_ACCOUNT=admin npm run dev   → compte administrateur
 *
 * En local, le SSO Lab211 ne connecte personne : impossible de voir le menu du compte, le
 * profil, l'historique, la revue de partie ou les pages d'administration. Ce plugin
 * remplace le SDK par un faux et répond lui-même aux routes de compte avec des données
 * d'exemple. Le reste de l'API (jeu, leçons, puzzles) passe toujours par le vrai serveur.
 */
import type { IncomingMessage, ServerResponse } from "node:http";
import type { Plugin } from "vite";

type Cell = { row: number; col: number };

function rng(seed: number) {
  let s = seed;
  return () => {
    s = (s * 1664525 + 1013904223) % 4294967296;
    return s / 4294967296;
  };
}

const DIRS = [
  [0, 1],
  [1, 0],
  [1, 1],
  [1, -1],
];

function wins(b: number[][], r: number, c: number): boolean {
  const p = b[r][c];
  return DIRS.some(([dr, dc]) => {
    let n = 1;
    for (const s of [1, -1]) {
      let rr = r + dr * s;
      let cc = c + dc * s;
      while (rr >= 0 && rr < 7 && cc >= 0 && cc < 7 && b[rr][cc] === p) {
        n++;
        rr += dr * s;
        cc += dc * s;
      }
    }
    return n >= 4;
  });
}

function neighbours(b: number[][], cell: Cell): Cell[] {
  const out: Cell[] = [];
  for (let dr = -1; dr <= 1; dr++)
    for (let dc = -1; dc <= 1; dc++) {
      const r = cell.row + dr;
      const c = cell.col + dc;
      if ((dr || dc) && r >= 0 && r < 7 && c >= 0 && c < 7 && b[r][c] === 0) out.push({ row: r, col: c });
    }
  return out;
}

/** Partie légale tirée au hasard (règle de la frontière, règle de secours). */
function playGame(seed: number) {
  const rand = rng(seed);
  const b = Array.from({ length: 7 }, () => Array(7).fill(0) as number[]);
  const history: { index: number; player: number; row: number; col: number }[] = [];
  let last: Cell | null = null;
  let winner: number | null = null;
  for (let i = 0; i < 49; i++) {
    const player = (i % 2) + 1;
    let legal: Cell[];
    if (!last) legal = [{ row: 3, col: 3 }];
    else {
      legal = neighbours(b, last);
      if (!legal.length) {
        const seen = new Set<string>();
        for (let r = 0; r < 7; r++)
          for (let c = 0; c < 7; c++)
            if (b[r][c] === 3 - player)
              for (const n of neighbours(b, { row: r, col: c })) {
                const k = `${n.row},${n.col}`;
                if (!seen.has(k)) {
                  seen.add(k);
                  legal.push(n);
                }
              }
      }
    }
    if (!legal.length) break;
    const winning = legal.find((m) => {
      b[m.row][m.col] = player;
      const w = wins(b, m.row, m.col);
      b[m.row][m.col] = 0;
      return w;
    });
    const move = winning && i > 14 ? winning : legal[Math.floor(rand() * legal.length)];
    b[move.row][move.col] = player;
    history.push({ index: i + 1, player, row: move.row, col: move.col });
    last = move;
    if (wins(b, move.row, move.col)) {
      winner = player;
      break;
    }
  }
  return { history, winner };
}

function makeGames() {
  const specs = [
    { seed: 11, mode: "standard", level: 3, bot: "brain_3", color: 1 },
    { seed: 23, mode: "online", name: "Margaux", oppElo: 1512, color: 2 },
    { seed: 37, mode: "standard", level: 5, bot: "brain_5", color: 2 },
    { seed: 41, mode: "standard", level: 6, bot: "brain_auto", color: 1 },
    { seed: 59, mode: "online", name: "Un_pseudo_vraiment_tres_long_22", oppElo: 1390, color: 1 },
    { seed: 67, mode: "standard", level: 1, bot: "brain_1", color: 1 },
  ];
  let elo = 1480;
  return specs.map((s, i) => {
    const { history, winner } = playGame(s.seed);
    const result = winner == null ? "draw" : winner === s.color ? "win" : "loss";
    const delta = result === "win" ? 14 - i : result === "loss" ? -(9 + i) : 0;
    const before = elo;
    elo += delta;
    return {
      id: `exemple-${i + 1}`,
      game_mode: s.mode,
      bot_id: s.bot,
      bot_level: s.level,
      opponent_name: s.name,
      opponent_elo: s.oppElo,
      result,
      move_count: history.length,
      elo_before: before,
      elo_after: elo,
      elo_delta: delta,
      started_at: `2026-12-${String(15 - i).padStart(2, "0")}T18:02:00Z`,
      finished_at: `2026-12-${String(15 - i).padStart(2, "0")}T18:09:00Z`,
      human_color: s.color,
      winner,
      history,
    };
  });
}

type Game = ReturnType<typeof makeGames>[number];

function makeReview(g: Game) {
  const rand = rng(g.history.length * 97 + 5);
  const classes = ["best", "best", "excellent", "good", "best", "inaccuracy", "good", "mistake", "best", "blunder"];
  const n = g.history.length;
  let p1 = 0.5;
  const wdl = (x: number, exact: boolean) =>
    exact
      ? { p1: x > 0.5 ? 1 : 0, draw: 0, p2: x > 0.5 ? 0 : 1 }
      : { p1: Math.max(0, x - 0.12), draw: 0.24 - Math.abs(x - 0.5) * 0.3, p2: Math.max(0, 1 - x - 0.12) + Math.abs(x - 0.5) * 0.3 };
  const graph = [{ move_index: 0, win_rate_p1: 0.5, wdl_p1: wdl(0.5, false), exact: false }];
  const final = g.winner === 1 ? 1 : g.winner === 2 ? 0 : 0.5;
  const moves = g.history.map((m, i) => {
    const cls = i === n - 1 ? "best" : classes[Math.floor(rand() * classes.length)];
    const isHuman = m.player === g.human_color;
    const loss = cls === "blunder" ? 0.3 : cls === "mistake" ? 0.16 : cls === "inaccuracy" ? 0.07 : 0.01;
    const before = p1;
    const drift = (final - p1) * (i / n) * 0.5;
    p1 = Math.min(0.97, Math.max(0.03, p1 + drift + (m.player === 1 ? -loss : loss) * 0.6));
    const exact = i >= n - 5;
    if (i === n - 1) p1 = final;
    graph.push({ move_index: i + 1, win_rate_p1: p1, wdl_p1: wdl(p1, exact), exact });
    const mine = m.player === 1 ? before : 1 - before;
    const bad = ["inaccuracy", "mistake", "blunder"].includes(cls);
    return {
      index: m.index,
      player: m.player,
      row: m.row,
      col: m.col,
      classification: cls,
      win_rate_before: before,
      wdl_before_p1: wdl(before, i >= n - 4),
      best_reasons: bad
        ? ["Il crée une ligne de trois avec deux cases jouables au coup suivant.", "Il garde le dernier cube près du centre."]
        : [],
      played_reasons: bad
        ? ["Ce coup laisse à l'adversaire une case qui complète son alignement.", "Il éloigne le jeu de vos cubes."]
        : [],
      win_rate_played: Math.max(0, mine - loss),
      win_rate_best: mine,
      best_move: bad ? [Math.min(6, m.row + 1), m.col] : null,
      accuracy: Math.round(100 - loss * 220),
      source: exact ? "tablebase" : "cerveau",
      exact,
      is_human: isHuman,
      nature: exact ? "proven" : "estimated",
      phase: i < 8 ? "opening" : i < n - 6 ? "middlegame" : "endgame",
      verdict: bad && exact ? "Ce coup transforme une position gagnante en position perdante." : undefined,
    };
  });
  const key = moves
    .filter((m) => ["mistake", "blunder"].includes(m.classification))
    .slice(0, 4)
    .map((m) => ({
      index: m.index,
      player: m.player,
      is_human: m.is_human,
      row: m.row,
      col: m.col,
      phase: m.phase,
      classification: m.classification,
      nature: m.nature,
      win_rate_loss: 0.2,
      delta_p1: -0.2,
      best_move: m.best_move,
      description: "",
    }));
  const phases = { opening: 91, middlegame: 78, endgame: 84 };
  const counts = { opening: 4, middlegame: 6, endgame: 3 };
  const player = (text: string) => ({
    accuracy: 84,
    counts: {},
    strengths: 3,
    errors: { total: 2, proven: 1, estimated: 1 },
    decisive_move: null,
    decisive_phase: null,
    text,
  });
  return {
    final_wdl_p1: { p1: final === 1 ? 1 : 0, draw: final === 0.5 ? 1 : 0, p2: final === 0 ? 1 : 0 },
    human_color: g.human_color,
    human_accuracy: 84,
    bot_accuracy: 79,
    moves,
    graph,
    move_count: n,
    accuracy_by_phase: { human: phases, bot: { opening: 88, middlegame: 71, endgame: null }, counts: { human: counts, bot: counts } },
    key_moments: key,
    summary: {
      human: player("Bonne ouverture, puis deux erreurs en milieu de partie qui ont rendu l'avantage. La finale est jouée proprement."),
      bot: player("L'adversaire a manqué un gain forcé avant de reprendre la main."),
    },
    proven_stats: { proven_moves: 5, estimated_moves: n - 5, unknown_moves: 0, proven_errors: 1, estimated_errors: 2, missed_forced_wins: 1, by_phase: {}, mixed: true },
  };
}

function json(res: ServerResponse, body: unknown, status = 200) {
  res.statusCode = status;
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.end(JSON.stringify(body));
}

export default function devMock(kind: string): Plugin {
  const admin = kind === "admin";
  const games = makeGames();
  const summaries = games.map(({ history: _h, winner: _w, ...s }) => s);
  const user = {
    id: 1,
    lab211_id: "exemple",
    username: admin ? "lucien" : "paul",
    display_name: admin ? "Lucien" : "Paul",
    email: admin ? "lucien@exemple.test" : "paul@exemple.test",
  };
  const fakeSdk = `<script>(function(){var listeners=[];var session=${JSON.stringify({
    authenticated: true,
    user: { id: "exemple", username: user.username, display_name: user.display_name, email: user.email },
  })};var out={authenticated:false,user:null};var cur=session;function emit(){listeners.forEach(function(cb){cb(cur)})}
window.Lab211Auth={init:function(){return Promise.resolve()},getSession:function(){return Promise.resolve(cur)},getUser:function(){return cur.user},
onChange:function(cb){listeners.push(cb);return function(){listeners=listeners.filter(function(x){return x!==cb})}},
openLogin:function(){cur=session;emit();return Promise.resolve(cur)},logout:function(){cur=out;emit();return Promise.resolve()}};})();</script>`;

  const handle = (req: IncomingMessage, res: ServerResponse, next: () => void) => {
    const url = (req.url ?? "").split("?")[0];
    const query = (req.url ?? "").split("?")[1] ?? "";
    if (url === "/api/me") {
      return json(res, {
        success: true,
        is_admin: admin,
        user,
        rating: { mode: "bot", elo: 1480, games_played: 42, wins: 25, losses: 15, draws: 2 },
        rating_online: { mode: "online", elo: 1512, games_played: 9, wins: 5, losses: 4, draws: 0 },
        recent_games: summaries.slice(0, 4),
      });
    }
    if (url === "/api/me/games") return json(res, { success: true, games: summaries });
    const m = url.match(/^\/api\/me\/games\/([^/]+)(\/review)?$/);
    if (m) {
      const g = games.find((x) => x.id === m[1]);
      if (!g) return json(res, { success: false, error: "Partie introuvable" }, 404);
      if (!m[2]) return json(res, { success: true, game: g });
      const review = makeReview(g);
      if (!query.includes("stream=1")) return json(res, { success: true, game: g, review });
      res.statusCode = 200;
      res.setHeader("Content-Type", "application/x-ndjson; charset=utf-8");
      res.write(JSON.stringify({ type: "start", game: g }) + "\n");
      let i = 0;
      const total = g.history.length;
      const timer = setInterval(() => {
        i += 4;
        if (i < total) {
          res.write(JSON.stringify({ type: "progress", current: i, total }) + "\n");
          return;
        }
        clearInterval(timer);
        res.end(JSON.stringify({ type: "complete", game: g, review }) + "\n");
      }, 120);
      return;
    }
    if (url.startsWith("/api/rl/") || url === "/api/solver/status" || url === "/api/solver/work/stats") {
      if (!admin) return json(res, { success: false, error: "Réservé aux administrateurs" }, 403);
      if (url === "/api/rl/status")
        return json(res, {
          success: true,
          running: false,
          step: 18400,
          total_games: 2_944_000,
          cores: 16,
          games_per_sec: 412.4,
          last_self_play_win_rate: 0.547,
          last_eval_vs_level3: 0.83,
          last_eval_vs_level5: 0.41,
          eta_seconds: null,
          message: "Dernière campagne terminée le 12 décembre.",
          checkpoint: "script/rl_rust/checkpoints/az_lite_step_18400.safetensors",
        });
      if (url === "/api/rl/metrics") {
        const metrics = [];
        for (let s = 0; s < 40; s++) {
          metrics.push({ ts: "", step: s * 460, event: "self_play", games: 160, self_play_win_rate_p1: 0.5 + Math.sin(s / 5) * 0.06, games_per_sec: 400 + s });
          if (s % 4 === 3) {
            metrics.push({ ts: "", step: s * 460, event: "eval_level3", games: 200, eval_vs_level3: Math.min(0.9, 0.3 + s * 0.015) });
            metrics.push({ ts: "", step: s * 460, event: "eval_level5", games: 200, eval_vs_level5: Math.min(0.5, 0.05 + s * 0.009) });
          }
        }
        return json(res, { success: true, metrics });
      }
      if (url === "/api/solver/work/stats")
        return json(res, {
          success: true,
          pending: 128_450,
          in_progress: 2_048,
          active_worker_count: 2,
          active_workers: [
            { worker_id: "kvm4-solveur-01", positions_in_progress: 1024, last_claim: "2026-12-16 05:10:02" },
            { worker_id: "pc-lucien-ryzen-worker-avec-un-nom-long", positions_in_progress: 1024, last_claim: "2026-12-16 05:09:41" },
          ],
        });
      return json(res, {
        success: true,
        status: "en_cours",
        db_available: true,
        total_positions_solved: 31_204_118,
        total_positions_target: 412_000_000,
        progress_percent: 7.57,
        progress_unknown: false,
        positions_per_second: 1840,
        eta_seconds: 207_000,
        started_at: "2026-12-10T08:00:00Z",
        last_update: "2026-12-16T05:10:00Z",
        current_phase: "midgame",
        recent_positions: games.slice(0, 6).map((g, i) => {
          const cut = g.history.slice(0, 9 + i);
          const board = Array.from({ length: 7 }, () => Array(7).fill(0) as number[]);
          for (const h of cut) board[h.row][h.col] = h.player;
          const last = cut[cut.length - 1];
          const best = neighbours(board, last)[0] ?? null;
          return { hash: `a3f9c2e17b${i}d44`, board, last_move: { row: last.row, col: last.col }, best_move: best, result: "WLD"[i % 3], win_rate: [1, 0, 0.5][i % 3] };
        }),
      });
    }
    next();
  };

  return {
    name: "4mation-dev-mock-account",
    apply: "serve",
    transformIndexHtml(html) {
      return html.replace(/<script src="https:\/\/auth\.lab211\.fr\/sdk\/lab211-auth\.js" defer><\/script>/, fakeSdk);
    },
    configureServer(server) {
      server.middlewares.use(handle);
    },
  };
}
