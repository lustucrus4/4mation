import { Link } from "react-router-dom";
import RuleDiagram from "../components/learn/RuleDiagram";
import { Kicker, PageTitle } from "../components/ui/kit";
import {
  centerHeatmapDiagram,
  frontierDiagram,
  ghostThreatDiagram,
  threatOnFrontierDiagram,
  turnOrderDiagram,
  winLastMoveDiagram,
} from "../components/learn/diagrams";
import type { LearnDiagram } from "../components/learn/diagrams";

/** Chaque tuile montre un aperçu du plateau qu'on y manipule. */
const tiles: { to: string; title: string; desc: string; diagram: LearnDiagram }[] = [
  {
    to: "/learn/rules",
    title: "Règles",
    desc: "Les règles expliquées pas à pas, avec des schémas.",
    diagram: winLastMoveDiagram,
  },
  {
    to: "/learn/openings",
    title: "Ouvertures",
    desc: "Explorez l’arbre des ouvertures et leurs taux de victoire.",
    diagram: centerHeatmapDiagram,
  },
  {
    to: "/learn/puzzles",
    title: "Puzzles",
    desc: "Des positions à gain forcé : trouvez la suite gagnante.",
    diagram: threatOnFrontierDiagram,
  },
  {
    to: "/learn/erreurs",
    title: "Mes erreurs",
    desc: "Rejouez les positions où vous vous êtes trompé : trouvez le bon coup.",
    diagram: ghostThreatDiagram,
  },
  {
    to: "/learn/trainer",
    title: "Entraîneur",
    desc: "Jouez avec des indices et le % de victoire sur chaque case.",
    diagram: frontierDiagram,
  },
  {
    to: "/learn/lessons",
    title: "Leçons",
    desc: "Les principes du jeu, du débutant à l’expert.",
    diagram: turnOrderDiagram,
  },
];

export default function LearnPage() {
  return (
    <div className="mx-auto max-w-[1000px]">
      <Kicker>Apprendre</Kicker>
      <PageTitle>Progresser</PageTitle>
      <p className="mt-3 text-[17px] text-mut">
        Règles illustrées, ouvertures, puzzles, entraînement guidé et leçons.
      </p>
      <div className="mt-7 grid gap-4 md:grid-cols-2">
        {tiles.map((t) => (
          <Link
            key={t.to}
            to={t.to}
            className="flex items-center gap-5 rounded-[10px] border border-line p-4 hover:border-neut hover:bg-panel sm:p-5"
          >
            <div className="w-24 shrink-0 sm:w-[132px]" aria-hidden="true">
              <RuleDiagram board={t.diagram.board} highlights={t.diagram.highlights} compact />
            </div>
            <div className="min-w-0">
              <span className="block text-[22px] font-semibold leading-tight">{t.title}</span>
              <span className="mt-1.5 block text-[15px] leading-normal text-mut">{t.desc}</span>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
