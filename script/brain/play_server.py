"""
Petit serveur LOCAL pour jouer contre le champion actuel du cerveau (rien n'est envoyé ailleurs).

Le bot joue comme lors des matchs contre le niveau 6 :
preuve de gain -> fin exacte (<= 16 cases vides) -> coup de non-perte prouvé -> recherche MCTS.

  python play_server.py            puis ouvrir http://127.0.0.1:8765
"""

from __future__ import annotations

import argparse
import json
import re
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np
import torch

from common import DEFAULT_DB, encode_planes, is_win, legal_mask
from endgame import Budget, EndgameSolver
from mcts import Evaluator, TablebaseOracle
from model import load_checkpoint
from player import BrainPlayer
from proofs import NonLossBook, ProofBook

HERE = Path(__file__).resolve().parent
CHAMPIONS = HERE / "run" / "champions"


def latest_champion() -> Path:
    cks = sorted(CHAMPIONS.glob("gen_*.pt"), key=lambda p: int(re.findall(r"\d+", p.stem)[0]))
    return cks[-1]


class Game:
    def __init__(self, sims: int, device: str, time_target: float = 1.0, time_max: float = 2.0, onnx=False, threads=4):
        self.time_target, self.time_max = time_target, time_max
        self.device = device
        self.onnx, self.threads = onnx, threads
        self.sims = sims
        self.oracle = TablebaseOracle(DEFAULT_DB, solver_leaf_max=10, solver_root_max=14)
        print("Chargement des livres de preuves...", flush=True)
        self.pb = ProofBook()
        self.nl = NonLossBook()
        self.bar_solver = EndgameSolver(cache_size=500_000, max_nodes=1_500_000)
        self.ck = None
        self.load()

    def load(self):
        ck = latest_champion()
        if ck != self.ck:
            self.ck = ck
            if self.onnx:
                from fast import OnnxEvaluator, export_onnx

                op = ck.with_suffix(".onnx")
                if not op.exists() or op.stat().st_mtime < ck.stat().st_mtime:
                    export_onnx(ck, op)
                self.ev = OnnxEvaluator(op, self.threads)
            else:
                self.ev = Evaluator(load_checkpoint(str(ck), self.device), self.device)
            self.player = BrainPlayer(self.ev, self.oracle, sims=self.sims, solve_max=16,
                                      time_target=self.time_target, time_max=self.time_max,
                                      proofbook=self.pb, nonloss=self.nl)
            print(f"Champion chargé : {ck.name}", flush=True)

    # rejoue la liste de coups ; rend l'état ou une erreur
    @staticmethod
    def replay(moves):
        board = np.zeros((7, 7), dtype=np.int8)
        player, lm, winner = 1, None, None
        for k, mv in enumerate(moves):
            if winner is not None:
                raise ValueError("partie déjà finie")
            r, c = divmod(int(mv), 7)
            if not legal_mask(board, player, lm)[r, c]:
                raise ValueError(f"coup illégal : {(r, c)}")
            board[r, c] = player
            if is_win(board, r, c):
                winner = player
            else:
                lm = (r, c)
                player = 3 - player
                if not (board == 0).any() or not legal_mask(board, player, lm).any():
                    winner = 0
        return board, player, lm, winner

    def bar(self, board, player, lm, winner):
        """Probabilités (victoire X, nulle, victoire O) et si c'est prouvé."""
        if winner is not None:
            return {"x": float(winner == 1), "nulle": float(winner == 0), "o": float(winner == 2), "source": "fin"}
        src = "cerveau"
        x = encode_planes(board, player, lm)[None]
        _, _, pv = self.ev(x)
        win, draw, loss = (float(v) for v in pv[0])  # pour le joueur au trait
        if int((board == 0).sum()) <= 16:
            try:
                self.bar_solver.nodes = 0
                v, _ = self.bar_solver.solve_board(board, player, lm)
                win, draw, loss = float(v == 1), float(v == 0), float(v == -1)
                src = "prouvé (fin exacte)"
            except Budget:
                pass
        if src == "cerveau" and self.pb.move(board, player, lm) is not None:
            win, draw, loss, src = 1.0, 0.0, 0.0, "prouvé (certificat)"
        if player == 1:
            return {"x": win, "nulle": draw, "o": loss, "source": src}
        return {"x": loss, "nulle": draw, "o": win, "source": src}

    def hints(self, board, player, lm):
        """Pour chaque coup légal du joueur au trait : (gain, nulle, perte) pour lui après ce coup."""
        legal = np.flatnonzero(legal_mask(board, player, lm).reshape(-1))
        res, todo, xs = {}, [], []
        for m in legal.tolist():
            r, c = divmod(m, 7)
            b = board.copy()
            b[r, c] = player
            if is_win(b, r, c):
                res[m] = {"gain": 1.0, "nulle": 0.0, "perte": 0.0, "prouve": True}
                continue
            opp = 3 - player
            if not (b == 0).any() or not legal_mask(b, opp, (r, c)).any():
                res[m] = {"gain": 0.0, "nulle": 1.0, "perte": 0.0, "prouve": True}
                continue
            if int((b == 0).sum()) <= 16:
                try:
                    self.bar_solver.nodes = 0
                    v, _ = self.bar_solver.solve_board(b, opp, (r, c))
                    res[m] = {"gain": float(v == -1), "nulle": float(v == 0), "perte": float(v == 1), "prouve": True}
                    continue
                except Budget:
                    pass
            if self.pb.move(b, opp, (r, c)) is not None:  # l'adversaire a un gain prouvé
                res[m] = {"gain": 0.0, "nulle": 0.0, "perte": 1.0, "prouve": True}
                continue
            todo.append(m)
            xs.append(encode_planes(b, opp, (r, c)))
        if xs:
            _, _, pv = self.ev(np.stack(xs))
            for m, (w, d, l) in zip(todo, pv.tolist()):  # w = gain de l'adversaire
                res[m] = {"gain": float(l), "nulle": float(d), "perte": float(w), "prouve": False}
        return {str(k): v for k, v in res.items()}

    def handle(self, req):
        self.load() if not req.get("moves") else None
        moves = [int(m) for m in req.get("moves", [])]
        board, player, lm, winner = self.replay(moves)
        out = {"champion": self.ck.stem}
        if req.get("bot") and winner is None:
            before = dict(self.player.stats)
            t0 = time.time()
            mv = int(self.player.move(board, player, lm, np.random.default_rng()))
            out["ms"] = round((time.time() - t0) * 1000)
            out["source"] = next((k for k in self.player.stats if self.player.stats[k] != before[k]), "?")
            if out["source"] == "recherche":
                out["simulations"] = self.player.last.get("simulations")
            out["bot_move"] = mv
            moves.append(mv)
            board, player, lm, winner = self.replay(moves)
        if req.get("hints") and winner is None:
            out["hints"] = self.hints(board, player, lm)
        legal = [] if winner is not None else np.flatnonzero(legal_mask(board, player, lm).reshape(-1)).tolist()
        out.update({"moves": moves, "board": board.reshape(-1).tolist(), "to_move": player, "legal": legal,
                    "winner": winner, "bar": self.bar(board, player, lm, winner)})
        return out


PAGE = r"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>4mation – contre le cerveau</title>
<style>
body{font-family:system-ui,sans-serif;background:#f4f1ea;color:#222;display:flex;flex-direction:column;align-items:center;margin:20px}
h1{font-size:20px;margin:4px 0 2px}#sub{color:#666;font-size:13px;margin-bottom:12px}
#ctrl button{font-size:14px;padding:6px 12px;margin:0 4px;border-radius:6px;border:1px solid #999;background:#fff;cursor:pointer}
#board{display:grid;grid-template-columns:repeat(7,56px);gap:4px;margin:14px 0;padding:8px;background:#c9b48a;border-radius:8px}
.c{width:56px;height:56px;border-radius:6px;background:#e9dcbc;display:flex;align-items:center;justify-content:center;font-size:30px;font-weight:700}
.c.legal{background:#f7efd9;cursor:pointer;box-shadow:inset 0 0 0 2px #8fbf8f}.c.legal:hover{background:#d9f0d9}
.c{position:relative}.h{position:absolute;font-size:11px;font-weight:700;line-height:1.1;text-align:center;color:#222}.h small{display:block;font-weight:400;color:#555;font-size:9px}
.c.last{box-shadow:inset 0 0 0 3px #d9534f}.X{color:#1f5fbf}.O{color:#c0392b}
#bar{display:flex;width:420px;height:26px;border-radius:6px;overflow:hidden;font-size:12px;color:#fff;font-weight:600}
#bar div{display:flex;align-items:center;justify-content:center;white-space:nowrap;overflow:hidden;transition:width .3s}
#bx{background:#1f5fbf}#bd{background:#888}#bo{background:#c0392b}
#info{margin-top:10px;font-size:14px;min-height:40px;text-align:center}#src{color:#666;font-size:12px}
</style></head><body>
<h1>4mation – contre le cerveau</h1><div id="sub">chargement…</div>
<div id="ctrl"><button onclick="start(1)">Nouvelle partie : je joue X (je commence)</button><button onclick="start(2)">Nouvelle partie : je joue O</button><button id="hb" onclick="toggleHints()">Afficher les chances par coup</button></div>
<div id="board"></div>
<div id="bar"><div id="bx"></div><div id="bd"></div><div id="bo"></div></div><div id="src"></div>
<div id="info"></div><div id="src" style="max-width:420px;text-align:center">Avec le bouton : sur chaque case jouable, vos chances de victoire après ce coup (en gros), nulle (N) et défaite (D) en petit. Vert = bon, rouge = mauvais, encadré = meilleur coup. ✔ = prouvé ; sinon estimation du cerveau.</div>
<script>
let me=1, st=null, busy=false, showH=false, H=null;
const B=document.getElementById('board');
for(let i=0;i<49;i++){const d=document.createElement('div');d.className='c';d.onclick=()=>play(i);B.appendChild(d)}
async function api(moves,bot){const r=await fetch('/api/play',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({moves,bot})});const j=await r.json();if(j.error)throw new Error(j.error);return j}
function pct(v){return Math.round(v*100)+' %'}
function draw(){
  const last=st.moves.length?st.moves[st.moves.length-1]:-1, mine=st.winner===null&&st.to_move===me&&!busy;
  [...B.children].forEach((d,i)=>{const v=st.board[i];d.textContent=v==1?'X':v==2?'O':'';d.className='c'+(v==1?' X':v==2?' O':'')+(i==last?' last':'')+(mine&&st.legal.includes(i)?' legal':'');d.style.background='';d.style.outline='';
    const h=showH&&mine&&H&&H[i];if(h){const best=Math.max(...Object.values(H).map(q=>q.gain+0.5*q.nulle));if(h.gain+0.5*h.nulle>=best-1e-6)d.style.outline='3px solid #2e7d32';else d.style.outline='';const g=h.gain,p=h.perte;d.style.background=`rgb(${Math.round(235-120*g+60*p)},${Math.round(225+20*g-110*p)},${Math.round(200-90*g-70*p)})`;
      d.innerHTML='<div class="h">'+(h.prouve?'✔ ':'')+Math.round(g*100)+'%<small>N '+Math.round(h.nulle*100)+' · D '+Math.round(h.perte*100)+'</small></div>'}});
  const b=st.bar;[['bx',b.x,'X '],['bd',b.nulle,'nulle '],['bo',b.o,'O ']].forEach(([id,v,l])=>{const e=document.getElementById(id);e.style.width=(v*100)+'%';e.textContent=v>0.08?l+pct(v):''});
  document.getElementById('src').textContent='Pronostic : '+b.source;
  document.getElementById('sub').textContent='Champion : '+st.champion+' · vous jouez '+(me==1?'X':'O');
  let t='';if(st.winner!==null)t=st.winner==0?'Nulle.':(st.winner==me?'Vous avez gagné !':'Le cerveau a gagné.');else t=busy?'Le cerveau réfléchit…':(st.to_move==me?'À vous de jouer.':'');
  if(st.lastBot!==undefined)t+='<br><span id="src">Dernier coup du cerveau : '+st.lastBot+'</span>';
  document.getElementById('info').innerHTML=t}
const SRC={preuve:'preuve de gain',exact:'fin exacte',non_perte:'preuve de non-perte',recherche:'recherche (cerveau)'};
async function loadHints(){H=null;if(!showH||!st||st.winner!==null||st.to_move!==me)return;
  try{const j=await fetch('/api/play',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({moves:st.moves,hints:true})}).then(r=>r.json());H=j.hints}catch(e){}draw()}
function toggleHints(){showH=!showH;document.getElementById('hb').textContent=showH?'Masquer les chances par coup':'Afficher les chances par coup';H=null;draw();loadHints()}
async function bot(){busy=true;draw();try{const j=await api(st.moves,true);j.lastBot=String.fromCharCode(97+j.bot_move%7)+(Math.floor(j.bot_move/7)+1)+' · '+(SRC[j.source]||j.source)+' · '+(j.ms/1000).toFixed(1)+' s';st=j}catch(e){alert(e.message)}busy=false;H=null;draw();loadHints()}
async function play(i){if(busy||!st||st.winner!==null||st.to_move!==me||!st.legal.includes(i))return;
  try{st=Object.assign(await api(st.moves.concat([i]),false),{lastBot:st.lastBot})}catch(e){alert(e.message);return}H=null;draw();if(st.winner===null)bot()}
async function start(side){me=side;H=null;st=await api([],false);draw();if(me==2)bot();else loadHints()}
start(1);
</script></body></html>"""


def make_handler(game: Game):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype):
            data = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._send(200, PAGE, "text/html; charset=utf-8")
            else:
                self._send(404, "introuvable", "text/plain; charset=utf-8")

        def do_POST(self):
            if self.path != "/api/play":
                return self._send(404, "{}", "application/json")
            try:
                req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                out = game.handle(req)
                self._send(200, json.dumps(out), "application/json")
            except ValueError as e:
                self._send(400, json.dumps({"error": str(e)}), "application/json")

    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--sims", type=int, default=400)
    ap.add_argument("--gpu", action="store_true", help="réseau sur la carte graphique (par défaut : CPU, plus rapide coup par coup)")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--onnx", action="store_true", help="réseau en ONNX (bot accéléré, CPU)")
    ap.add_argument("--time", type=float, default=1.0, help="temps visé par coup (s)")
    ap.add_argument("--time-max", type=float, default=2.0, help="temps maximum par coup (s)")
    a = ap.parse_args()
    dev = "cuda" if a.gpu and torch.cuda.is_available() else "cpu"
    torch.set_num_threads(a.threads)
    game = Game(a.sims, dev, a.time, a.time_max, onnx=a.onnx and dev == "cpu", threads=a.threads)
    srv = HTTPServer(("127.0.0.1", a.port), make_handler(game))
    print(f"Prêt : ouvrir http://127.0.0.1:{a.port}  (fermer cette fenêtre pour arrêter)", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
