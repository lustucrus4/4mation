import { useEffect } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import Button, { buttonClass } from "../components/ui/Button";
import GameHistoryList from "../components/account/GameHistoryList";
import AuthButton from "../components/auth/AuthButton";
import { ErrorNote, H2, Kicker, PageTitle, Section } from "../components/ui/kit";
import { useAccount } from "../hooks/useAccount";
import { fetchGames } from "../lib/accountApi";
import { parseApiErrorMessage } from "../lib/apiErrors";

export default function AnalyzePage() {
  const { authenticated, authLoading, refresh } = useAccount();

  const gamesQuery = useQuery({
    queryKey: ["games", "all"],
    queryFn: () => fetchGames(50, 0),
    enabled: authenticated,
    staleTime: 30_000,
    retry: 2,
  });

  useEffect(() => {
    const handler = () => {
      refresh();
      gamesQuery.refetch();
    };
    window.addEventListener("4mation:game-saved", handler);
    return () => window.removeEventListener("4mation:game-saved", handler);
  }, [refresh, gamesQuery]);

  const historyError = gamesQuery.isError
    ? parseApiErrorMessage(gamesQuery.error, "Impossible de charger l'historique.")
    : null;
  const games = gamesQuery.data ?? [];

  return (
    <div className="mx-auto max-w-[900px]">
      <Kicker>Analyser</Kicker>
      <PageTitle>Vos parties</PageTitle>
      <p className="mt-3 max-w-[640px] text-[17px] leading-normal text-mut">
        Ouvrez une partie pour la revoir coup par coup : chances de chaque camp, erreurs et
        meilleur coup.
      </p>

      {authLoading && <p className="mt-7 text-mut">Chargement…</p>}

      {!authLoading && !authenticated && (
        <Section>
          <H2>Parties enregistrées</H2>
          <p className="mt-2.5 max-w-[560px] text-[17px] leading-normal text-tx2">
            Connectez-vous pour retrouver ici vos parties contre l’IA et en ligne. Sans compte,
            vous pouvez jouer, mais rien n’est enregistré.
          </p>
          <div className="mt-4 flex flex-wrap gap-3">
            <AuthButton />
            <Link to="/play" className={buttonClass("secondary")}>
              Jouer sans compte
            </Link>
          </div>
        </Section>
      )}

      {authenticated && (
        <Section>
          <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <H2>Parties enregistrées{games.length ? ` · ${games.length}` : ""}</H2>
            <p className="text-sm text-dim">Le carré indique la couleur que vous jouiez.</p>
          </div>
          <div className="mt-3.5">
            {gamesQuery.isLoading ? (
              <p className="text-mut">Chargement…</p>
            ) : gamesQuery.isError ? (
              <>
                <ErrorNote>{historyError}</ErrorNote>
                <Button variant="secondary" className="mt-3" onClick={() => void gamesQuery.refetch()}>
                  Réessayer
                </Button>
              </>
            ) : (
              <GameHistoryList
                games={games}
                linkToReview
                emptyMessage="Aucune partie enregistrée pour l’instant. Terminez une partie contre l’IA ou en ligne : elle apparaîtra ici."
              />
            )}
          </div>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link to="/play" className={buttonClass("primary")}>
              Jouer une partie
            </Link>
            <Link to="/learn/erreurs" className={buttonClass("secondary")}>
              Rejouer mes erreurs
            </Link>
          </div>
        </Section>
      )}
    </div>
  );
}
