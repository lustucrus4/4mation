import { useEffect } from "react";
import { Link } from "react-router-dom";
import GameHistoryList from "../components/account/GameHistoryList";
import AuthButton from "../components/auth/AuthButton";
import { ArrowRight } from "../components/ui/icons";
import { ErrorNote, H2, Kicker, PageTitle, Section, StatBox } from "../components/ui/kit";
import { useAccount } from "../hooks/useAccount";
import type { UserRating } from "../lib/accountApi";

function ratio(r: UserRating): string {
  return r.games_played > 0 ? `${Math.round((r.wins / r.games_played) * 100)} %` : "…";
}

function RatingGrid({ title, rating, empty }: { title: string; rating?: UserRating; empty: string }) {
  return (
    <Section>
      <H2>{title}</H2>
      {rating ? (
        <>
          <div className="mt-3.5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            <StatBox label="Elo" value={rating.elo} />
            <StatBox label="Parties" value={rating.games_played} />
            <StatBox label="Victoires" value={rating.wins} color="var(--color-ok)" />
            <StatBox label="Défaites" value={rating.losses} color="var(--color-bad)" />
            <StatBox label="Victoires en %" value={ratio(rating)} />
          </div>
          {rating.games_played === 0 && <p className="mt-3 text-[15px] text-mut">{empty}</p>}
        </>
      ) : (
        <p className="mt-2.5 text-[15px] text-mut">{empty}</p>
      )}
    </Section>
  );
}

export default function ProfilePage() {
  const { authenticated, authLoading, profile, isAdmin, loading, error, refresh } = useAccount();

  useEffect(() => {
    const handler = () => refresh();
    window.addEventListener("4mation:game-saved", handler);
    return () => window.removeEventListener("4mation:game-saved", handler);
  }, [refresh]);

  if (authLoading || (authenticated && loading)) {
    return <p className="mx-auto max-w-[900px] text-mut">Chargement du profil…</p>;
  }

  if (!authenticated) {
    return (
      <div className="mx-auto max-w-[620px] py-6">
        <Kicker>Profil</Kicker>
        <PageTitle>Votre compte</PageTitle>
        <p className="mt-4 text-[17px] leading-normal text-tx2">
          Connectez-vous pour enregistrer vos parties, suivre votre Elo et revoir votre
          historique. Sans compte, vous pouvez toujours jouer, sans sauvegarde.
        </p>
        <div className="mt-6">
          <AuthButton />
        </div>
      </div>
    );
  }

  if (error || !profile) {
    return (
      <div className="mx-auto max-w-[620px] py-6">
        <Kicker>Profil</Kicker>
        <PageTitle>Votre compte</PageTitle>
        <ErrorNote>Impossible de charger le profil pour le moment. Réessayez dans un instant.</ErrorNote>
      </div>
    );
  }

  const { user } = profile;

  return (
    <div className="mx-auto max-w-[900px]">
      <Kicker>Profil{isAdmin ? " · administrateur" : ""}</Kicker>
      <PageTitle>{user.display_name || user.username}</PageTitle>
      {user.email && <p className="mt-2 break-all text-[15px] text-mut">{user.email}</p>}

      {isAdmin && (
        <Section>
          <H2>Développement</H2>
          <div className="mt-3.5 grid gap-3 sm:grid-cols-2">
            {[
              { to: "/admin/cerveau", title: "Entraînement du cerveau", desc: "Suivi des générations et des mesures." },
              { to: "/admin/solveur", title: "Avancement du solveur", desc: "Positions résolues et machines de calcul." },
            ].map((t) => (
              <Link
                key={t.to}
                to={t.to}
                className="flex items-center justify-between gap-4 rounded-lg border border-line px-4 py-3.5 hover:border-neut hover:bg-panel"
              >
                <span className="min-w-0">
                  <span className="block text-[17px] font-semibold">{t.title}</span>
                  <span className="mt-0.5 block text-sm text-mut">{t.desc}</span>
                </span>
                <span className="text-warn">
                  <ArrowRight size={15} />
                </span>
              </Link>
            ))}
          </div>
        </Section>
      )}

      <RatingGrid
        title="Contre l’IA"
        rating={profile.rating}
        empty="Jouez une partie contre l’IA pour lancer votre classement."
      />
      <RatingGrid
        title="En ligne"
        rating={profile.rating_online}
        empty="Aucune partie en ligne pour l’instant."
      />

      <Section>
        <div className="flex items-center justify-between gap-3">
          <H2>Dernières parties</H2>
          <Link to="/analyze" className="inline-flex min-h-11 items-center gap-2 text-[15px] text-mut hover:text-tx">
            Tout voir
            <ArrowRight size={14} />
          </Link>
        </div>
        <div className="mt-1.5">
          <GameHistoryList
            games={profile.recent_games ?? []}
            linkToReview
            emptyMessage="Aucune partie enregistrée pour l’instant."
          />
        </div>
      </Section>
    </div>
  );
}
