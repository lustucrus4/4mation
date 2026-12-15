import { apiFetch } from "./api";

export interface OpeningExplore {
  board: number[][];
  current_player: number;
  move_count: number;
  is_terminal: boolean;
  last_move: { row: number; col: number } | null;
  book: {
    result: string;
    win_rate: number;
    best_move: [number, number] | null;
    exact: boolean;
    ply: number;
    source: string;
  } | null;
  analysis_label: string | null;
  best_move: [number, number] | null;
  continuations: {
    move: { row: number; col: number };
    in_book: boolean;
    win_rate?: number;
    result?: string;
    exact?: boolean;
    ply?: number;
  }[];
  history: { index: number; player: number; row: number; col: number }[];
}

export interface PuzzleMove {
  player: number;
  row: number;
  col: number;
}

export interface PackPuzzleSummary {
  id: string;
  difficulty: "easy" | "medium" | "hard";
  human_moves: number;
  /** Coups humains reellement necessaires pour forcer la victoire (<= human_moves). */
  min_moves: number;
  title: string;
  theme: string;
}

export interface PackPuzzle extends PackPuzzleSummary {
  history: PuzzleMove[];
  player_to_move: number;
}

export interface Puzzle {
  id: string;
  history: { index: number; player: number; row: number; col: number }[];
  player_to_move: number;
  solution: { row: number; col: number };
  win_rate: number;
  gap: number;
  exact: boolean;
  label: string;
  theme: string;
}

export interface PackPuzzleCheckResult {
  correct: boolean;
  reason?: string;
  history?: PuzzleMove[];
  opponent_move?: PuzzleMove | null;
  solved?: boolean;
  step?: number;
  human_moves?: number;
  player_to_move?: number;
  expected_step?: number;
}

export interface LessonDiagram {
  /** Matrice row-major : 0 vide, 1 joueur 1, 2 joueur 2. */
  board: number[][];
  /** Surbrillance par case "row,col". */
  highlights?: Record<string, "valid" | "invalid" | "win" | "focus" | "last">;
  /** Texte court par case "row,col" (ordre des coups, repère de lecture). */
  labels?: Record<string, string>;
  /** Ligne gagnante à tracer, de la première à la dernière case de l'alignement. */
  win_line?: [number, number][];
  caption?: string;
}

export interface LessonSection {
  heading: string;
  body: string;
  /** Schéma de plateau optionnel, rendu sous le texte. */
  diagram?: LessonDiagram;
}

export interface Lesson {
  id: string;
  title: string;
  level: string;
  duration_min: number;
  sections: LessonSection[];
}

export function exploreOpening(
  moves: { row: number; col: number }[]
): Promise<OpeningExplore> {
  return apiFetch<{ success: boolean } & OpeningExplore>("/api/learn/openings/explore", {
    method: "POST",
    body: JSON.stringify({ moves }),
  }).then((d) => d as OpeningExplore);
}

export function fetchPackPuzzles(): Promise<PackPuzzleSummary[]> {
  return apiFetch<{ puzzles: PackPuzzleSummary[] }>("/api/learn/puzzles").then((d) => d.puzzles);
}

export function fetchPackPuzzle(id: string): Promise<PackPuzzle> {
  return apiFetch<{ puzzle: PackPuzzle }>(`/api/learn/puzzles/${id}`).then((d) => d.puzzle);
}

export function fetchRandomPuzzle(): Promise<Puzzle> {
  return apiFetch<{ puzzle: Puzzle }>("/api/learn/puzzles/random").then((d) => d.puzzle);
}

export function checkPackPuzzle(
  puzzleId: string,
  history: PuzzleMove[],
  move: { row: number; col: number }
): Promise<PackPuzzleCheckResult> {
  return apiFetch<PackPuzzleCheckResult>("/api/learn/puzzles/check", {
    method: "POST",
    body: JSON.stringify({
      puzzle_id: puzzleId,
      history,
      move,
    }),
  });
}

export function checkPuzzle(
  puzzle: Puzzle,
  move: { row: number; col: number }
): Promise<{ correct: boolean; solution?: { row: number; col: number }; win_rate?: number; note?: string; reason?: string }> {
  return apiFetch("/api/learn/puzzles/check", {
    method: "POST",
    body: JSON.stringify({
      history: puzzle.history,
      player_to_move: puzzle.player_to_move,
      move,
    }),
  });
}

export function fetchLessons(): Promise<Lesson[]> {
  return apiFetch<{ lessons: Lesson[] }>("/api/learn/lessons").then((d) => d.lessons);
}

export function fetchLesson(id: string): Promise<Lesson> {
  return apiFetch<{ lesson: Lesson }>(`/api/learn/lessons/${id}`).then((d) => d.lesson);
}

export const DIFFICULTY_LABELS: Record<PackPuzzleSummary["difficulty"], string> = {
  easy: "Facile (3 coups)",
  medium: "Intermédiaire (5 coups)",
  hard: "Difficile (8 coups)",
};

/** Puzzle tiré d'une erreur du joueur (la solution reste côté serveur). */
export interface MistakePuzzle {
  id: string;
  history: { player: number; row: number; col: number }[];
  player_to_move: number;
  move_number: number;
  played: { row: number; col: number };
  played_win_rate: number;
  best_win_rate: number;
  exact: boolean;
  theme: string;
}

export interface MistakeCheck {
  correct: boolean;
  reason?: string;
  win_rate?: number | null;
  best_win_rate?: number;
  reasons?: string[];
  solution?: { row: number; col: number };
  explanation?: string[];
}

export function fetchMistakePuzzles(
  history: { row: number; col: number }[],
  humanColor: number
): Promise<MistakePuzzle[]> {
  return apiFetch<{ puzzles: MistakePuzzle[] }>("/api/learn/puzzles/mistakes", {
    method: "POST",
    body: JSON.stringify({ history, human_color: humanColor }),
  }).then((d) => d.puzzles);
}

export function checkMistakePuzzle(
  history: { row: number; col: number }[],
  move: { row: number; col: number } | null,
  reveal = false
): Promise<MistakeCheck> {
  return apiFetch<MistakeCheck>("/api/learn/puzzles/mistakes/check", {
    method: "POST",
    body: JSON.stringify({ history, move, reveal }),
  });
}
