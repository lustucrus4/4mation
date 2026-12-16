import { useEffect } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";
import Header from "./Header";
import { useAccount } from "../../hooks/useAccount";

/** Revient en haut de page à chaque changement de page (sauf lien vers une ancre). */
function useScrollToTop() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (!hash) window.scrollTo(0, 0);
  }, [pathname, hash]);
}

export default function AppShell() {
  const { pathname } = useLocation();
  const { isAdmin } = useAccount();
  useScrollToTop();

  // Bandeau des pages d'administration : seulement pour un compte qui y a droit
  // (les autres voient la page « introuvable », sans aucune mention).
  const adminBand = isAdmin && pathname.startsWith("/admin");

  return (
    <div className="flex min-h-screen flex-col">
      <Header />
      {adminBand && (
        <div className="border-b border-line bg-panel">
          <p className="mx-auto max-w-[1280px] px-[clamp(16px,3vw,40px)] py-2 text-sm text-mut">
            <span className="mr-2.5 font-mono text-[13px] tracking-[1px] text-warn">ADMIN</span>
            Page réservée aux comptes administrateurs. Les autres joueurs ne voient ni cette page
            ni ses liens.
          </p>
        </div>
      )}
      <main className="mx-auto w-full max-w-[1280px] flex-1 px-[clamp(16px,3vw,40px)] pb-12 pt-7">
        <Outlet />
      </main>
      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-[1280px] flex-wrap items-center gap-x-7 gap-y-1 px-[clamp(16px,3vw,40px)] py-3.5 text-sm text-mut">
          <span>4mation · solveur exact 7×7</span>
          <Link to="/learn/rules" className="ml-auto inline-flex min-h-11 items-center hover:text-tx">
            Règles du jeu
          </Link>
        </div>
      </footer>
    </div>
  );
}
