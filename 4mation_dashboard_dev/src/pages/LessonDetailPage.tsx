import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import LessonBody from "../components/learn/LessonBody";
import RuleDiagram, { type CellValue } from "../components/learn/RuleDiagram";
import { buttonClass } from "../components/ui/Button";
import { ArrowRight } from "../components/ui/icons";
import { BackLink, ErrorNote, Kicker, PageTitle } from "../components/ui/kit";
import { gameWords } from "../lib/winLine";
import { fetchLesson, fetchLessons, type Lesson } from "../lib/learnApi";

/** Suite pratique proposée à la fin de certaines leçons. */
const FOLLOW_UP: Record<string, { to: string; label: string }> = {
  intro: { to: "/learn/rules", label: "Voir les règles illustrées" },
  ouvertures: { to: "/learn/openings", label: "Ouvrir l’explorateur d’ouvertures" },
  "lire-coach": { to: "/learn/trainer", label: "Lancer l’entraîneur" },
  menaces: { to: "/learn/rules", label: "Voir les menaces illustrées" },
};

export default function LessonDetailPage() {
  const { lessonId } = useParams<{ lessonId: string }>();
  const [lesson, setLesson] = useState<Lesson | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [next, setNext] = useState<Lesson | null>(null);

  useEffect(() => {
    if (!lessonId) return;
    setNext(null);
    fetchLessons()
      .then((all) => {
        const i = all.findIndex((l) => l.id === lessonId);
        setNext(i >= 0 && i + 1 < all.length ? all[i + 1] : null);
      })
      .catch(() => setNext(null));
  }, [lessonId]);

  useEffect(() => {
    if (!lessonId) return;
    setLesson(null);
    setError(null);
    fetchLesson(lessonId)
      .then(setLesson)
      .catch((err) => setError(err instanceof Error ? err.message : "Erreur"));
  }, [lessonId]);

  if (error) {
    return (
      <div className="mx-auto max-w-[760px]">
        <BackLink to="/learn/lessons">Leçons</BackLink>
        <ErrorNote>{error}</ErrorNote>
      </div>
    );
  }

  if (!lesson) {
    return <p className="mx-auto max-w-[760px] text-mut">Chargement…</p>;
  }

  const follow = FOLLOW_UP[lesson.id];

  return (
    <article className="mx-auto max-w-[760px]">
      <BackLink to="/learn/lessons">Leçons</BackLink>
      <Kicker className="mt-2">
        {lesson.level} · ~{lesson.duration_min} min de lecture
      </Kicker>
      <PageTitle>{gameWords(lesson.title)}</PageTitle>

      {lesson.sections.map((s) => (
        <section key={s.heading} className="mt-8 border-t border-line pt-6">
          <h2 className="text-[22px] font-semibold leading-tight">{gameWords(s.heading)}</h2>
          <LessonBody body={s.body} />
          {s.diagram && (
            <div className="mt-5">
              <RuleDiagram
                board={s.diagram.board as CellValue[][]}
                highlights={s.diagram.highlights}
                labels={s.diagram.labels}
                caption={s.diagram.caption}
              />
            </div>
          )}
        </section>
      ))}

      <nav className="mt-9 flex flex-wrap items-center gap-3 border-t border-line pt-6">
        {next && (
          <Link to={`/learn/lessons/${next.id}`} className={buttonClass("primary")}>
            Leçon suivante : {gameWords(next.title)}
            <ArrowRight size={14} />
          </Link>
        )}
        {follow && (
          <Link to={follow.to} className={buttonClass("secondary")}>
            {follow.label}
          </Link>
        )}
        <Link to="/learn/lessons" className={buttonClass("ghost")}>
          Toutes les leçons
        </Link>
      </nav>
    </article>
  );
}
