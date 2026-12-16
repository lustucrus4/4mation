import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import RuleDiagram, { type CellValue } from "../components/learn/RuleDiagram";
import { BackLink, ErrorNote, Kicker, PageTitle } from "../components/ui/kit";
import { fetchLessons, type Lesson, type LessonDiagram } from "../lib/learnApi";

/**
 * Premier schéma d'une leçon, s'il existe : la vignette montre le schéma réel de la
 * leçon, celui qu'on retrouvera dans le texte.
 */
function firstDiagram(lesson: Lesson): LessonDiagram | null {
  for (const section of lesson.sections) {
    if (section.diagram) return section.diagram;
  }
  return null;
}

export default function LessonsPage() {
  const [lessons, setLessons] = useState<Lesson[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchLessons()
      .then(setLessons)
      .catch((err) => setError(err instanceof Error ? err.message : "Erreur"));
  }, []);

  return (
    <div className="mx-auto max-w-[1000px]">
      <BackLink to="/learn">Apprendre</BackLink>
      <Kicker className="mt-2">Apprendre</Kicker>
      <PageTitle>Leçons</PageTitle>
      <p className="mt-3 text-[17px] text-mut">Les principes du jeu, du débutant à l’expert.</p>

      {error && <ErrorNote>{error}</ErrorNote>}
      {!lessons && !error && <p className="mt-7 text-mut">Chargement…</p>}

      <div className="mt-7 grid gap-4 md:grid-cols-2">
        {lessons?.map((l) => {
          const diagram = firstDiagram(l);
          return (
            <Link
              key={l.id}
              to={`/learn/lessons/${l.id}`}
              className="flex items-center gap-[18px] rounded-[10px] border border-line p-4 hover:border-neut hover:bg-panel sm:p-[18px]"
            >
              <div className="w-20 shrink-0 sm:w-24" aria-hidden="true">
                <RuleDiagram
                  compact
                  board={(diagram?.board as CellValue[][]) ?? EMPTY}
                  highlights={diagram?.highlights}
                />
              </div>
              <div className="min-w-0">
                <span className="block text-[13px] font-medium uppercase tracking-[1.5px] text-mut">
                  {l.level}
                </span>
                <span className="mt-1 block text-[19px] font-semibold leading-tight">{l.title}</span>
                <span className="mt-1.5 block font-mono text-[13px] text-dim">~{l.duration_min} min</span>
              </div>
            </Link>
          );
        })}
      </div>
    </div>
  );
}

const EMPTY: CellValue[][] = Array.from({ length: 7 }, () => Array.from({ length: 7 }, () => 0 as CellValue));
