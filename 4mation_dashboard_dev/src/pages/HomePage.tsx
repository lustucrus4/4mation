import { Link } from "react-router-dom";
import { buttonClass } from "../components/ui/Button";
import { Kicker } from "../components/ui/kit";

/** Plateau de l'accueil : seul endroit du site où les cubes brillent, comme sur la boîte. */
const HERO = [
  [0, 0, 0, 0, 1],
  [0, 2, 0, 1, 0],
  [0, 2, 1, 2, 0],
  [0, 1, 1, 2, 0],
  [0, 0, 0, 0, 0],
];

const ROSE_CUBE = {
  background: "linear-gradient(150deg, #FFA6D0 0%, #FF3D9A 42%, #D81B7A 100%)",
  boxShadow:
    "inset 0 2px 1px rgba(255,255,255,.65), inset 0 -5px 8px rgba(120,0,70,.45), 0 0 26px rgba(255,61,154,.5), 0 4px 0 #8E0F52",
};
const BLEU_CUBE = {
  background: "linear-gradient(150deg, #CFF3FF 0%, #46C6FF 42%, #1593D6 100%)",
  boxShadow:
    "inset 0 2px 1px rgba(255,255,255,.75), inset 0 -5px 8px rgba(0,60,110,.45), 0 0 26px rgba(70,198,255,.45), 0 4px 0 #0B5F8F",
};

const RUBRIQUES = [
  {
    n: "01",
    to: "/play",
    title: "Jouer",
    desc: "Contre le cerveau, du niveau Facile au niveau Extrême, contre un ami ou en ligne.",
  },
  {
    n: "02",
    to: "/learn",
    title: "Apprendre",
    desc: "Les règles en schémas, des puzzles, les ouvertures et un entraîneur qui commente vos coups.",
  },
  {
    n: "03",
    to: "/analyze",
    title: "Analyser",
    desc: "Rejouez vos parties coup par coup : chances de chaque camp, erreurs et meilleur coup.",
  },
];

export default function HomePage() {
  return (
    <>
      <section className="flex flex-wrap items-center gap-x-16 gap-y-10 pb-11 pt-5">
        <div className="min-w-0 flex-[1_1_420px]">
          <Kicker>Deux joueurs · plateau 7×7</Kicker>
          <h1 className="mt-4 font-display text-[clamp(26px,2.6vw+9px,42px)] uppercase leading-tight tracking-[1px]">
            Alignez quatre cubes
          </h1>
          <p className="mt-5 max-w-[520px] text-[19px] leading-normal text-tx2">
            Une seule contrainte : chaque cube doit toucher le dernier cube posé. Simple à
            apprendre, et bien plus retors qu’il n’y paraît.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/play" className={buttonClass("primary", "!min-h-[52px] !px-[30px] !text-[17px]")}>
              Jouer maintenant
            </Link>
            <Link
              to="/learn/rules"
              className={buttonClass("secondary", "!min-h-[52px] !px-[26px] !text-[17px]")}
            >
              Apprendre les règles
            </Link>
          </div>
        </div>
        <div
          role="img"
          aria-label="Plateau : quatre cubes roses alignés en diagonale"
          className="mx-auto grid min-w-0 flex-[0_1_440px] grid-cols-5 gap-1.5 rounded-2xl bg-[#06050f] p-3.5 shadow-[inset_0_0_0_1px_var(--color-line)]"
        >
          {HERO.flatMap((row, r) =>
            row.map((v, c) => (
              <div
                key={`${r},${c}`}
                className="relative aspect-square rounded-[9px] bg-[#0d0b1f] shadow-[inset_0_0_0_1px_#24214c,inset_0_3px_8px_rgba(0,0,0,.7)]"
              >
                {v !== 0 && (
                  <span className="absolute inset-[7%] rounded-[16%]" style={v === 1 ? ROSE_CUBE : BLEU_CUBE} />
                )}
                {v === 1 && r + c === 4 && (
                  <span className="absolute inset-[1%] rounded-[18%] shadow-[0_0_0_3px_#fff,0_0_30px_rgba(255,61,154,.9)]" />
                )}
              </div>
            ))
          )}
        </div>
      </section>

      <section aria-label="Rubriques" className="grid border-t border-line md:grid-cols-3">
        {RUBRIQUES.map((r, i) => (
          <Link
            key={r.to}
            to={r.to}
            className={`group flex flex-col gap-1.5 py-6 md:pr-7 ${
              i > 0 ? "border-t border-line md:border-l md:border-t-0 md:pl-7" : ""
            }`}
          >
            <span className="font-mono text-[13px] text-rose-soft">{r.n}</span>
            <span className="text-2xl font-semibold underline-offset-4 group-hover:underline">{r.title}</span>
            <span className="text-base leading-normal text-mut">{r.desc}</span>
          </Link>
        ))}
      </section>
    </>
  );
}
