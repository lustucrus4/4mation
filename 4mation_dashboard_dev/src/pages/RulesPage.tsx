import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import RuleDiagram from "../components/learn/RuleDiagram";
import { buttonClass } from "../components/ui/Button";
import { BackLink, H2, Kicker, PageTitle } from "../components/ui/kit";
import {
  centerHeatmapDiagram,
  centerLinesDiagram,
  cornerFrontierDiagram,
  cornerLinesDiagram,
  drawDiagram,
  emptyBoardDiagram,
  firstMoveDiagram,
  frontierDiagram,
  frontierMidGameDiagram,
  ghostThreatDiagram,
  immediateWinDiagram,
  rescueRuleDiagram,
  threatOnFrontierDiagram,
  turnOrderDiagram,
  winAntiDiagonalDiagram,
  winDiagonalDiagram,
  winHorizontalDiagram,
  winLastMoveDiagram,
  winVerticalDiagram,
  type LearnDiagram,
} from "../components/learn/diagrams";

/** Sommaire de la page (ancres des sections ci-dessous). */
const SECTIONS = [
  "Le plateau",
  "Objectif : aligner 4 cubes",
  "Alternance des tours",
  "Premier coup libre",
  "Règle de la frontière",
  "Coup valide en milieu de partie",
  "Règle de secours",
  "Menaces et blocages",
  "Pourquoi le centre domine",
  "Fin de partie",
];

function Diagram({ diagram, compact }: { diagram: LearnDiagram; compact?: boolean }) {
  return <RuleDiagram {...diagram} compact={compact} />;
}

function Rule({ n, children }: { n: number; children: ReactNode }) {
  return (
    <section id={`regle-${n}`} className="mt-9 scroll-mt-6 border-t border-line pt-6">
      <h2 className="flex items-baseline gap-3.5 text-[22px] font-semibold leading-tight">
        <span className="font-mono text-base font-normal text-rose-soft">{String(n).padStart(2, "0")}</span>
        {SECTIONS[n - 1]}
      </h2>
      {children}
    </section>
  );
}

function P({ children }: { children: ReactNode }) {
  return <p className="mt-3.5 text-[17px] leading-relaxed text-tx2">{children}</p>;
}

function Note({ children }: { children: ReactNode }) {
  return <p className="mt-3.5 text-[15px] leading-normal text-mut">{children}</p>;
}

function One({ diagram }: { diagram: LearnDiagram }) {
  return (
    <div className="mt-5">
      <Diagram diagram={diagram} />
    </div>
  );
}

function Grid({ children }: { children: ReactNode }) {
  return <div className="mt-5 grid grid-cols-2 gap-x-5 gap-y-6 sm:max-w-[480px]">{children}</div>;
}

const strong = "font-semibold text-tx";

export default function RulesPage() {
  return (
    <article className="mx-auto max-w-[760px]">
      <BackLink to="/learn">Apprendre</BackLink>
      <Kicker className="mt-2">Apprendre</Kicker>
      <PageTitle>Règles du jeu</PageTitle>
      <p className="mt-3 text-[17px] text-mut">
        Comprendre 4mation en quelques minutes, schémas à l’appui. Les cases se lisent (ligne,
        colonne), de 1 à 7 en partant du coin en haut à gauche.
      </p>

      <nav aria-labelledby="sommaire" className="mt-6 rounded-[10px] border border-line px-[18px] py-4">
        <H2 id="sommaire">Sommaire</H2>
        <ol className="mt-2 grid gap-x-6 sm:grid-cols-2">
          {SECTIONS.map((label, i) => (
            <li key={label}>
              <a
                href={`#regle-${i + 1}`}
                className="flex min-h-11 items-center gap-3 text-base text-tx2 hover:text-tx"
              >
                <span className="font-mono text-[13px] text-rose-soft">{String(i + 1).padStart(2, "0")}</span>
                {label}
              </a>
            </li>
          ))}
        </ol>
      </nav>

      <Rule n={1}>
        <P>
          4mation se joue sur une grille carrée de <strong className={strong}>7×7 cases</strong>.
          Deux joueurs s’affrontent : <strong className="font-semibold text-rose-soft">Rose</strong>, qui
          commence, et <strong className="font-semibold text-bleu">Bleu</strong>. Chaque case vide peut
          recevoir un cube.
        </P>
        <One diagram={emptyBoardDiagram} />
      </Rule>

      <Rule n={2}>
        <P>
          Vous gagnez dès que <strong className={strong}>4 de vos cubes</strong> forment une ligne
          continue. Il existe <strong className={strong}>quatre directions</strong> : les deux
          diagonales comptent, et beaucoup de débutants les oublient.
        </P>
        <Grid>
          <Diagram compact diagram={winHorizontalDiagram} />
          <Diagram compact diagram={winVerticalDiagram} />
          <Diagram compact diagram={winDiagonalDiagram} />
          <Diagram compact diagram={winAntiDiagonalDiagram} />
        </Grid>
        <P>
          La victoire est immédiate : dès que la ligne est formée, la partie s’arrête, même si
          l’adversaire préparait son propre alignement.
        </P>
        <One diagram={winLastMoveDiagram} />
      </Rule>

      <Rule n={3}>
        <P>
          Les joueurs jouent à tour de rôle, et Rose commence. À chaque tour, vous posez
          exactement <strong className={strong}>un cube</strong> sur une case libre. Un cube posé ne
          bouge plus.
        </P>
        <One diagram={turnOrderDiagram} />
        <ol className="mt-3.5 space-y-1 text-[15px] text-mut">
          <li>
            <span className="font-mono text-tx">1</span> · Rose joue au centre, en (4,4)
          </li>
          <li>
            <span className="font-mono text-tx">2</span> · Bleu répond à côté, en (4,5)
          </li>
          <li>
            <span className="font-mono text-tx">3</span> · Rose se connecte par le haut, en (3,4)
          </li>
        </ol>
      </Rule>

      <Rule n={4}>
        <P>
          Au <strong className={strong}>premier coup</strong>, le plateau est vide : vous posez votre
          cube où vous voulez. C’est la seule fois. Ensuite, tout dépend du coup précédent.
        </P>
        <One diagram={firstMoveDiagram} />
        <Note>En pratique, on ouvre presque toujours au centre : la section 9 explique pourquoi.</Note>
      </Rule>

      <Rule n={5}>
        <P>
          À partir du deuxième coup, vous devez jouer sur l’une des{" "}
          <strong className={strong}>8 cases voisines du dernier cube posé</strong>, en ligne, en
          colonne ou en diagonale. Les autres cubes du plateau ne comptent pas : seul le coup
          précédent trace la frontière.
        </P>
        <One diagram={frontierDiagram} />
        <P>
          Les cases barrées d’une croix ne sont pas « mauvaises » : elles sont{" "}
          <strong className={strong}>interdites</strong>, simplement parce qu’elles sont trop loin du
          dernier coup.
        </P>
        <div className="mt-5 max-w-[220px]">
          <Diagram compact diagram={cornerFrontierDiagram} />
        </div>
        <Note>
          La frontière change de taille selon l’endroit : 8 réponses possibles après un coup au
          centre, 3 seulement après un coup dans un coin. C’est l’une des raisons pour lesquelles
          un coup au bord coûte cher.
        </Note>
      </Rule>

      <Rule n={6}>
        <P>
          Ici, Bleu vient de jouer en (4,5). Seules les cases qui touchent{" "}
          <strong className={strong}>ce dernier cube</strong> sont permises à Rose. La case (4,3)
          touche un cube rose plus ancien, mais pas le dernier coup : elle est refusée.
        </P>
        <One diagram={frontierMidGameDiagram} />
      </Rule>

      <Rule n={7}>
        <P>
          Que faire quand les 8 voisines du dernier cube sont{" "}
          <strong className={strong}>toutes occupées</strong> ? La partie ne se bloque pas : vous
          pouvez alors jouer sur n’importe quelle case vide qui touche un cube{" "}
          <strong className={strong}>adverse</strong>. C’est la seule exception à la frontière, et
          elle décide de nombreuses fins de partie, car elle permet de « sauter » vers une ligne
          d’attaque restée à distance.
        </P>
        <One diagram={rescueRuleDiagram} />
        <Note>
          La case (7,7) reste refusée : elle ne touche aucun cube bleu. La règle ouvre des cases,
          elle n’ouvre pas tout le plateau.
        </Note>
      </Rule>

      <Rule n={8}>
        <P>
          Trois cubes alignés avec une quatrième case libre forment une{" "}
          <strong className={strong}>menace</strong>. Mais compléter la ligne ne suffit pas : il faut
          aussi que la case soit <strong className={strong}>jouable</strong>. Une case qui termine
          l’alignement sans être sur la frontière ne sert à rien, on ne peut pas y poser de cube.
        </P>
        <One diagram={threatOnFrontierDiagram} />
        <P>
          Ici, (4,5) est à la fois sur la frontière et gagnante : Bleu{" "}
          <strong className={strong}>doit</strong> y répondre. (4,1) compléterait aussi la ligne,
          mais elle est hors frontière : Rose ne pourra pas y jouer. Retenez l’ordre des
          priorités : gagner tout de suite, puis empêcher l’adversaire de gagner, puis créer une
          menace.
        </P>
        <Grid>
          <Diagram compact diagram={immediateWinDiagram} />
          <Diagram compact diagram={ghostThreatDiagram} />
        </Grid>
        <Note>
          À gauche, un gain immédiat : la case marquée d’une étoile est jouable et termine
          l’alignement. À droite, trois cubes alignés qui ne menacent rien, parce que les deux
          cases qui complètent la ligne sont hors frontière. C’est la{" "}
          <strong className={strong}>menace fantôme</strong>, l’erreur de lecture la plus fréquente.
        </Note>
      </Rule>

      <Rule n={9}>
        <P>
          Toutes les cases ne se valent pas. Comptons les alignements de 4 qui passent par chaque
          case : un cube au centre participe à bien plus de lignes possibles qu’un cube au bord.
          C’est ce qui justifie d’ouvrir au centre.
        </P>
        <One diagram={centerHeatmapDiagram} />
        <Grid>
          <Diagram compact diagram={centerLinesDiagram} />
          <Diagram compact diagram={cornerLinesDiagram} />
        </Grid>
        <Note>
          Un cube dans un coin ne figure jamais dans plus de 3 alignements de 4 ; le centre, dans
          16. Sur un plateau 7×7, c’est presque toute votre puissance d’attaque.
        </Note>
      </Rule>

      <Rule n={10}>
        <ul className="mt-3.5 space-y-2 text-[17px] leading-relaxed text-tx2">
          <li>
            <strong className={strong}>Victoire</strong> : 4 cubes alignés (section 2).
          </li>
          <li>
            <strong className={strong}>Match nul</strong> : le plateau se remplit sans qu’aucun
            alignement de 4 n’apparaisse.
          </li>
          <li>
            <strong className={strong}>Abandon</strong> : en ligne, un joueur peut abandonner la
            partie.
          </li>
        </ul>
        <One diagram={drawDiagram} />
        <Note>
          Le match nul est rare mais réel : cette position est pleine, et pourtant aucune suite de
          4 n’existe dans aucune des quatre directions. Si vous ne voyez pas de gain, ne forcez
          pas : cherchez d’abord à bloquer.
        </Note>
        <div className="mt-7 flex flex-wrap gap-3">
          <Link to="/learn/trainer" className={buttonClass("primary")}>
            S’entraîner avec des indices
          </Link>
          <Link to="/learn/puzzles" className={buttonClass("secondary")}>
            Résoudre un puzzle
          </Link>
          <Link to="/play" className={buttonClass("secondary")}>
            Jouer une partie
          </Link>
        </div>
      </Rule>
    </article>
  );
}
