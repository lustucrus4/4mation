import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import Board, { emptyBoard } from "../components/game/Board";
import MatchFoundOverlay from "../components/game/MatchFoundOverlay";
import GameOverOverlay from "../components/game/GameOverOverlay";
import Button from "../components/ui/Button";
import {
  ErrorNote,
  H2,
  Kicker,
  PageTitle,
  PlayerStrip,
  Section,
  SideSquare,
  StatusLine,
  ToolLayout,
} from "../components/ui/kit";
import { useOnlineGame } from "../hooks/useOnlineGame";
import { useAccount } from "../hooks/useAccount";
import { getGuestName, rollGuestName, setGuestName } from "../lib/socket";
import { isGenericGuestName } from "../lib/guestNames";
import AuthButton from "../components/auth/AuthButton";

const inputClass =
  "min-h-[46px] min-w-0 flex-1 rounded-md border border-neut bg-tray px-3.5 text-base text-tx placeholder:text-dim disabled:opacity-50";

function PrivateCode({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);

  const copyCode = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      /* presse-papier indisponible (HTTP, permissions…) */
    }
  };

  return (
    <button
      type="button"
      onClick={() => void copyCode()}
      title="Copier le code"
      className="inline-flex min-h-[46px] cursor-pointer items-center gap-3 rounded-md border border-tx bg-tray px-4 hover:bg-hover"
    >
      <span className="font-mono text-lg font-medium tracking-[3px]">{code}</span>
      <span className="text-sm text-mut">{copied ? "Copié" : "Copier"}</span>
    </button>
  );
}

export default function OnlinePlayPage() {
  const navigate = useNavigate();
  const { authenticated, profile } = useAccount();
  const [nickname, setNickname] = useState(getGuestName);
  const [joinCode, setJoinCode] = useState("");
  const online = useOnlineGame();
  const boardRef = useRef<HTMLDivElement>(null);

  // Adversaire trouvé : sur téléphone, on est souvent descendu dans les réglages (code de
  // salle, recherche). On ramène le plateau à l'écran pour ne pas rater le début.
  const matchFound = !!online.matchIntro;
  useEffect(() => {
    if (!matchFound) return;
    const el = boardRef.current;
    if (!el) return;
    const box = el.getBoundingClientRect();
    if (box.top < 0 || box.bottom > window.innerHeight) {
      el.scrollIntoView({ block: "start", behavior: "smooth" });
    }
  }, [matchFound]);

  const board =
    online.phase === "playing" && online.state?.board
      ? online.state.board
      : online.phase === "match_found" || online.rematchWaiting
        ? emptyBoard()
        : online.state?.board ?? emptyBoard();
  const yourColor = online.yourColor;
  const isYourTurn =
    online.phase === "playing" &&
    !!online.state &&
    yourColor != null &&
    !online.state.is_terminal &&
    online.state.current_player === yourColor;
  const guest = online.isGuest && !authenticated;
  const opponent = online.state?.opponent ?? online.sessionOpponent ?? null;
  const inGame = online.phase === "playing" && !!online.state && !online.state.is_terminal;
  const nickLocked = online.phase === "playing" || online.phase === "private_wait";
  const history = online.state?.history ?? [];
  const elo = online.elo ?? profile?.rating_online?.elo ?? null;

  const applyNickname = () => {
    const trimmed = nickname.trim();
    if (!trimmed || isGenericGuestName(trimmed)) return;
    const next = trimmed.slice(0, 24);
    setGuestName(next);
    setNickname(next);
    if (online.canSearch || online.phase === "connecting") {
      online.reconnectWithGuest(next);
    }
  };

  const randomizeNickname = () => {
    const next = rollGuestName();
    setNickname(next);
    if (online.canSearch || online.phase === "connecting") {
      online.reconnectWithGuest(next);
    }
  };

  const main = (
    <>
      <div ref={boardRef} className="scroll-mt-3" />
      <PlayerStrip
        left={{
          label: opponent ? `${opponent.display_name} · ${opponent.elo} Elo` : "En attente d’un adversaire",
          player: opponent && yourColor != null ? (yourColor === 1 ? 2 : 1) : null,
        }}
        right={{
          label: online.displayName ?? "Vous",
          player: opponent && yourColor != null ? yourColor : null,
        }}
      />
      <div className="relative mt-2.5">
        <Board
          key={online.boardRoomId ?? online.phase}
          board={board}
          playable={isYourTurn ? online.playable : []}
          playColor={yourColor ?? 1}
          lastMove={online.phase === "playing" ? (online.state?.last_move ?? null) : null}
          thinking={online.busy || online.phase === "match_found"}
          onCellClick={({ row, col }) => online.playMove(row, col)}
        />
        {online.matchIntro ? <MatchFoundOverlay intro={online.matchIntro} /> : null}
      </div>

      {online.gameOverOverlay ? (
        <GameOverOverlay
          intro={online.gameOverOverlay}
          primaryAction={
            online.inPrivateSession
              ? {
                  label: online.rematchWaiting ? "En attente…" : "Rejouer",
                  onClick: online.requestPrivateRematch,
                }
              : { label: "Nouvelle partie", onClick: online.joinQueue }
          }
          secondaryAction={
            online.gameOverOverlay.savedGameId
              ? {
                  label: "Analyser la partie",
                  onClick: () => navigate(`/analyze/${online.gameOverOverlay!.savedGameId}`),
                }
              : undefined
          }
        />
      ) : (
        <StatusLine
          sub={
            online.phase === "playing" && online.state && yourColor != null ? (
              <span className="font-mono text-[13px]">
                Coup {online.state.move_count} · vous jouez {yourColor === 1 ? "Rose" : "Bleu"}
              </span>
            ) : online.phase === "queued" ? (
              "Appariement avec un joueur d’Elo proche."
            ) : undefined
          }
        >
          {online.message}
        </StatusLine>
      )}
      {online.error && <ErrorNote>{online.error}</ErrorNote>}
      {!online.error && !online.socketConnected && online.phase !== "connecting" && (
        <p role="status" className="mt-3 rounded-md border border-warn px-3.5 py-2.5 text-[15px] text-warn">
          Connexion au jeu en ligne perdue. Reconnexion en cours…
        </p>
      )}
    </>
  );

  const side = (
    <>
      <div className="hidden lg:block">
        <Kicker>En ligne</Kicker>
        <PageTitle>Jouer</PageTitle>
      </div>
      <h1 className="sr-only lg:hidden">Jouer en ligne</h1>

      {!guest && (
        <div className="flex items-center justify-between gap-3 rounded-lg border border-line px-4 py-3.5 lg:mt-5">
          <span className="text-[15px] text-mut">Votre Elo en ligne</span>
          <span className="font-mono text-[22px] font-medium">{elo ?? "…"}</span>
        </div>
      )}

      <Section className={guest ? "!mt-0 border-t-0 !pt-0 lg:!mt-5 lg:border-t lg:!pt-[18px]" : "!mt-5"}>
        <H2>Matchmaking</H2>
        <p className="mt-2.5 text-[15px] text-tx2">
          Un adversaire de votre niveau, tiré parmi les joueurs en attente.
        </p>
        <div className="mt-3 flex flex-wrap gap-2.5">
          {online.canSearch ? <Button onClick={online.joinQueue}>Rechercher une partie</Button> : null}
          {online.phase === "queued" ? (
            <Button variant="secondary" onClick={online.leaveQueue}>
              Annuler la recherche
            </Button>
          ) : null}
          {inGame ? (
            <Button variant="secondary" onClick={online.resign}>
              Abandonner
            </Button>
          ) : null}
          {online.phase === "finished" && !online.inPrivateSession ? (
            <Button onClick={online.joinQueue}>Rejouer</Button>
          ) : null}
          {online.phase === "connecting" ? <p className="text-[15px] text-mut">Connexion…</p> : null}
        </div>
      </Section>

      <Section className="!mt-5">
        <H2>Partie privée</H2>
        <p className="mt-2.5 text-[15px] text-tx2">
          Créez une salle et donnez le code à un ami, ou entrez le sien.
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-2.5">
          {online.canSearch ? (
            <Button variant="secondary" onClick={online.createPrivate}>
              Créer une salle
            </Button>
          ) : null}
          {online.phase === "private_wait" && online.privateCode ? (
            <>
              <PrivateCode code={online.privateCode} />
              <Button variant="ghost" onClick={online.leaveQueue}>
                Annuler
              </Button>
            </>
          ) : null}
          {online.inPrivateSession && online.privateCode ? (
            <>
              <PrivateCode code={online.privateCode} />
              <span className="text-sm text-mut">Salle active</span>
            </>
          ) : null}
        </div>
        {(online.phase === "private_session" || online.inPrivateSession) && (
          <div className="mt-3 flex flex-wrap gap-2.5">
            <Button
              onClick={online.requestPrivateRematch}
              disabled={online.rematchWaiting || online.phase === "playing"}
            >
              {online.rematchWaiting ? "En attente de l’adversaire…" : "Rejouer"}
            </Button>
            <Button variant="ghost" onClick={online.leavePrivate}>
              Quitter la salle
            </Button>
          </div>
        )}
        {online.canSearch && (
          <form
            className="mt-3 flex gap-2.5"
            onSubmit={(e) => {
              e.preventDefault();
              if (joinCode.length === 6) online.joinPrivate(joinCode);
            }}
          >
            <input
              value={joinCode}
              onChange={(e) => setJoinCode(e.target.value.toUpperCase().slice(0, 6))}
              placeholder="CODE"
              aria-label="Code de la salle"
              maxLength={6}
              autoComplete="off"
              className={`${inputClass} font-mono tracking-[3px]`}
            />
            <Button type="submit" variant="secondary" disabled={joinCode.length !== 6}>
              Rejoindre
            </Button>
          </form>
        )}
      </Section>

      {guest && (
        <Section className="!mt-5">
          <H2>Sans compte</H2>
          <p className="mt-2.5 text-[15px] text-tx2">
            Vous jouez en invité sous un pseudo. Votre Elo et vos parties ne sont pas enregistrés.
          </p>
          <label className="mt-3 block text-sm text-mut" htmlFor="nick">
            Pseudo
          </label>
          <div className="mt-1.5 flex gap-2.5">
            <input
              id="nick"
              value={nickname}
              onChange={(e) => setNickname(e.target.value)}
              onBlur={applyNickname}
              maxLength={24}
              disabled={nickLocked}
              autoComplete="off"
              className={inputClass}
            />
            <Button variant="secondary" onClick={randomizeNickname} disabled={nickLocked}>
              Au hasard
            </Button>
          </div>
          <div className="mt-3.5">
            <AuthButton label="Se connecter pour garder son Elo" variant="secondary" />
          </div>
        </Section>
      )}

      {history.length > 0 && (
        <Section className="!mt-5">
          <H2>Historique</H2>
          <ol className="mt-2.5 flex max-h-[150px] flex-col gap-1 overflow-y-auto font-mono text-sm">
            {[...history].reverse().map((e) => (
              <li key={e.index} className="grid grid-cols-[44px_28px_96px_1fr] items-center">
                <span className="text-dim">#{e.index}</span>
                <SideSquare player={e.player} size={12} />
                <span>{e.player === yourColor ? "Vous" : "Adversaire"}</span>
                <span>
                  ({e.row + 1}, {e.col + 1})
                </span>
              </li>
            ))}
          </ol>
        </Section>
      )}
    </>
  );

  return <ToolLayout main={main} side={side} />;
}
