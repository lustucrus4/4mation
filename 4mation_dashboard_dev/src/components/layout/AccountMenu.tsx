import { useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { useAccount } from "../../hooks/useAccount";
import { logoutLab211, openLab211Login } from "../../lib/lab211";
import { Chevron } from "../ui/icons";

const chip =
  "flex min-h-11 max-w-full items-center gap-2.5 rounded-md border border-neut pl-3.5 pr-3 " +
  "text-[15px] font-medium text-tx transition-colors cursor-pointer hover:border-mut";

const row =
  "flex min-h-11 w-full items-center rounded-md px-3 text-left text-[15px] text-tx " +
  "cursor-pointer hover:bg-hover focus-visible:bg-hover";

/**
 * Compte du joueur dans l'en-tête. Hors connexion : bouton « Connexion ». Connecté : le
 * pseudo ouvre une liste (profil, raccourcis, pages d'administration, déconnexion).
 */
export default function AccountMenu() {
  const { authenticated, authLoading, user, profile, isAdmin } = useAccount();
  const queryClient = useQueryClient();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const menuId = useId();

  // Changer de page referme la liste.
  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!open) return;
    const onPointer = (e: PointerEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: globalThis.KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setOpen(false);
      buttonRef.current?.focus();
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  if (authLoading) {
    // Réserve la place du bouton : pas de saut de mise en page à l'arrivée de la session.
    return <span aria-hidden="true" className="block min-h-11 w-[104px]" />;
  }

  if (!authenticated) {
    return (
      <button type="button" className={chip} onClick={() => void openLab211Login()}>
        Connexion
      </button>
    );
  }

  const name =
    profile?.user.display_name ||
    profile?.user.username ||
    user?.display_name ||
    user?.username ||
    "Mon compte";
  const elo = profile?.rating?.elo;
  const eloOnline = profile?.rating_online?.elo;

  const items = () =>
    Array.from(panelRef.current?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? []);

  const focusItem = (index: number) => {
    const list = items();
    if (!list.length) return;
    list[(index + list.length) % list.length].focus();
  };

  const onButtonKey = (e: KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setOpen(true);
      requestAnimationFrame(() => focusItem(0));
    }
  };

  const onPanelKey = (e: KeyboardEvent) => {
    if (e.key === "Escape") {
      setOpen(false);
      buttonRef.current?.focus();
      return;
    }
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp" && e.key !== "Home" && e.key !== "End") return;
    e.preventDefault();
    const list = items();
    const current = list.indexOf(document.activeElement as HTMLElement);
    if (e.key === "Home") focusItem(0);
    else if (e.key === "End") focusItem(list.length - 1);
    else focusItem(current + (e.key === "ArrowDown" ? 1 : -1));
  };

  const logout = async () => {
    setOpen(false);
    await logoutLab211();
    queryClient.removeQueries({ queryKey: ["profile"] });
    queryClient.removeQueries({ queryKey: ["games"] });
  };

  const item = (to: string, label: ReactNode) => (
    <Link to={to} role="menuitem" className={row} onClick={() => setOpen(false)}>
      {label}
    </Link>
  );

  const separator = <div aria-hidden="true" className="my-1.5 h-px bg-line2" />;

  return (
    <div ref={rootRef} className="relative">
      <button
        ref={buttonRef}
        type="button"
        className={`${chip} ${open ? "!border-tx" : ""}`}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => setOpen((v) => !v)}
        onKeyDown={onButtonKey}
      >
        <span className="max-w-[9rem] truncate sm:max-w-[12rem]">{name}</span>
        {isAdmin ? (
          <span className="font-mono text-[13px] text-warn">admin</span>
        ) : elo != null ? (
          <span className="whitespace-nowrap font-mono text-[13px] text-mut">{elo} Elo</span>
        ) : null}
        <Chevron size={12} />
      </button>

      {open && (
        <div
          ref={panelRef}
          id={menuId}
          role="menu"
          aria-label="Mon compte"
          onKeyDown={onPanelKey}
          className="panel-in absolute right-0 top-[calc(100%+8px)] z-40 w-[264px] max-w-[calc(100vw-32px)] rounded-[10px] border border-line2 bg-panel p-1.5 shadow-[0_16px_40px_rgba(5,4,16,0.6)]"
        >
          <div className="px-3 pb-2.5 pt-2">
            <p className="truncate text-base font-semibold">{name}</p>
            {elo != null && (
              <p className="mt-1.5 flex justify-between gap-3 text-sm text-mut">
                <span>Elo contre l’IA</span>
                <span className="font-mono text-tx2">{elo}</span>
              </p>
            )}
            {eloOnline != null && (
              <p className="mt-0.5 flex justify-between gap-3 text-sm text-mut">
                <span>Elo en ligne</span>
                <span className="font-mono text-tx2">{eloOnline}</span>
              </p>
            )}
          </div>
          {separator}
          {item("/profile", "Profil")}
          {item("/analyze", "Mes parties")}
          {item("/learn/erreurs", "Mes erreurs à rejouer")}
          {isAdmin && (
            <>
              {separator}
              <p className="px-3 pb-0.5 pt-2 font-mono text-xs tracking-[1px] text-warn">
                ADMINISTRATION
              </p>
              {item("/admin/cerveau", "Entraînement du cerveau")}
              {item("/admin/solveur", "Avancement du solveur")}
            </>
          )}
          {separator}
          <button type="button" role="menuitem" className={row} onClick={() => void logout()}>
            Se déconnecter
          </button>
        </div>
      )}
    </div>
  );
}
