import { Link, NavLink } from "react-router-dom";
import AccountMenu from "./AccountMenu";

const links = [
  { to: "/play", label: "Jouer" },
  { to: "/learn", label: "Apprendre" },
  { to: "/analyze", label: "Analyser" },
];

function linkClass({ isActive }: { isActive: boolean }) {
  return [
    "inline-flex min-h-11 items-center px-3 py-3",
    isActive ? "text-tx shadow-[inset_0_-2px_0_var(--color-tx)]" : "text-mut hover:text-tx",
  ].join(" ");
}

/**
 * En-tête commun : logo, trois rubriques, compte.
 * Sous 768 px, les rubriques passent sur une seconde ligne (logo et compte restent en haut).
 */
export default function Header() {
  return (
    <header className="border-b border-line">
      <div className="mx-auto flex max-w-[1280px] flex-wrap items-center gap-x-6 gap-y-1 px-[clamp(16px,3vw,40px)] py-2 lg:gap-x-10">
        <Link to="/" className="flex min-h-11 items-center gap-3 text-tx" aria-label="4mation, accueil">
          <span aria-hidden="true" className="grid grid-cols-[11px_11px] gap-[3px]">
            <span className="h-[11px] rounded-[3px] bg-rose" />
            <span className="h-[11px]" />
            <span className="h-[11px]" />
            <span className="h-[11px] rounded-[3px] bg-bleu" />
          </span>
          <span className="font-display text-[17px] tracking-[2px]">4MATION</span>
        </Link>

        <nav
          aria-label="Navigation principale"
          className="order-3 -mx-3 flex w-[calc(100%+1.5rem)] gap-2 text-base font-medium md:order-none md:mx-0 md:w-auto"
        >
          {links.map((l) => (
            <NavLink key={l.to} to={l.to} className={linkClass}>
              {l.label}
            </NavLink>
          ))}
        </nav>

        <div className="ml-auto min-w-0">
          <AccountMenu />
        </div>
      </div>
    </header>
  );
}
