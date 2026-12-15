# -*- coding: utf-8 -*-
from lib import *

SCRIPT = r'''class Component extends DCLogic {
  fresh(level, side) {
    var human = side === 'rose' ? 1 : side === 'bleu' ? 2 : (Math.random() < 0.5 ? 1 : 2);
    var board = [];
    for (var r = 0; r < 7; r++) { board.push([0, 0, 0, 0, 0, 0, 0]); }
    return { level: level, side: side, human: human, board: board, last: null, turn: 1, over: null, winCells: [], history: [] };
  }
  cur() {
    return (this.state && this.state.board) ? this.state : this.fresh('brain_2', 'rose');
  }
  legal(board, last, player) {
    var out = [], r, c, dr, dc;
    if (!last) {
      for (r = 0; r < 7; r++) for (c = 0; c < 7; c++) if (!board[r][c]) out.push([r, c]);
      return out;
    }
    for (dr = -1; dr <= 1; dr++) for (dc = -1; dc <= 1; dc++) {
      r = last[0] + dr; c = last[1] + dc;
      if ((dr || dc) && r >= 0 && r < 7 && c >= 0 && c < 7 && !board[r][c]) out.push([r, c]);
    }
    if (out.length) return out;
    var opp = 3 - player;
    for (r = 0; r < 7; r++) for (c = 0; c < 7; c++) {
      if (board[r][c]) continue;
      var near = false;
      for (dr = -1; dr <= 1; dr++) for (dc = -1; dc <= 1; dc++) {
        var rr = r + dr, cc = c + dc;
        if ((dr || dc) && rr >= 0 && rr < 7 && cc >= 0 && cc < 7 && board[rr][cc] === opp) near = true;
      }
      if (near) out.push([r, c]);
    }
    return out;
  }
  line(board, r, c, p) {
    var dirs = [[0, 1], [1, 0], [1, 1], [1, -1]];
    for (var i = 0; i < 4; i++) {
      var d = dirs[i], cells = [[r, c]], k, rr, cc;
      for (k = 1; k < 7; k++) { rr = r + d[0] * k; cc = c + d[1] * k; if (rr < 0 || rr > 6 || cc < 0 || cc > 6 || board[rr][cc] !== p) break; cells.push([rr, cc]); }
      for (k = 1; k < 7; k++) { rr = r - d[0] * k; cc = c - d[1] * k; if (rr < 0 || rr > 6 || cc < 0 || cc > 6 || board[rr][cc] !== p) break; cells.push([rr, cc]); }
      if (cells.length >= 4) return cells;
    }
    return null;
  }
  put(s, r, c) {
    var p = s.turn, board = s.board.map(function (row) { return row.slice(); });
    board[r][c] = p;
    var history = s.history.concat([{ p: p, r: r, c: c }]);
    var win = this.line(board, r, c, p);
    var over = null;
    if (win) over = { winner: p };
    else if (!this.legal(board, [r, c], 3 - p).length) over = { winner: 0 };
    return { level: s.level, side: s.side, human: s.human, board: board, last: [r, c], turn: 3 - p, over: over, winCells: win || [], history: history };
  }
  botMove() {
    var s = this.cur();
    if (s.over || s.turn === s.human) return;
    var me = s.turn, moves = this.legal(s.board, s.last, me), self = this;
    if (!moves.length) return;
    var pick = null, i;
    for (i = 0; i < moves.length; i++) {
      var t = this.put(s, moves[i][0], moves[i][1]);
      if (t.over && t.over.winner === me) { pick = moves[i]; break; }
    }
    if (!pick) {
      var safe = moves.filter(function (m) {
        var t = self.put(s, m[0], m[1]);
        return !self.legal(t.board, t.last, t.turn).some(function (q) {
          var u = self.put(t, q[0], q[1]);
          return u.over && u.over.winner === s.human;
        });
      });
      var pool = safe.length ? safe : moves;
      var noise = s.level === 'brain_1' ? 6 : 1.5;
      var best = -1e9;
      pool.forEach(function (m) {
        var sc = -(Math.abs(m[0] - 3) + Math.abs(m[1] - 3)) + Math.random() * noise;
        if (sc > best) { best = sc; pick = m; }
      });
    }
    this.setState(this.put(s, pick[0], pick[1]));
  }
  schedule() {
    var self = this;
    if (this._t) clearTimeout(this._t);
    this._t = setTimeout(function () { self.botMove(); }, 600);
  }
  componentWillUnmount() { if (this._t) clearTimeout(this._t); }
  start(level, side) {
    var s = this.fresh(level, side);
    this.setState(s);
    if (s.human === 2) this.schedule();
  }
  play(r, c) {
    var s = this.cur();
    if (s.over || s.turn !== s.human) return;
    if (!this.legal(s.board, s.last, s.turn).some(function (m) { return m[0] === r && m[1] === c; })) return;
    var t = this.put(s, r, c);
    this.setState(t);
    if (!t.over) this.schedule();
  }
  undo() {
    var s = this.cur(), h = s.history.slice();
    if (!h.some(function (m) { return m.p === s.human; })) return;
    do { h.pop(); } while (h.length && (h.length % 2 === 0 ? 1 : 2) !== s.human);
    var t = this.fresh(s.level, s.side);
    t.human = s.human;
    for (var i = 0; i < h.length; i++) t = this.put(t, h[i].r, h[i].c);
    this.setState(t);
    if (t.turn !== t.human) this.schedule();
  }
  renderVals() {
    var s = this.cur(), self = this;
    var legal = (!s.over && s.turn === s.human) ? this.legal(s.board, s.last, s.turn) : [];
    var cells = [];
    for (var r = 0; r < 7; r++) for (var c = 0; c < 7; c++) (function (r, c) {
      var v = s.board[r][c];
      var can = legal.some(function (m) { return m[0] === r && m[1] === c; });
      var where = 'Case ligne ' + (r + 1) + ', colonne ' + (c + 1);
      cells.push({
        rose: v === 1, bleu: v === 2,
        last: !!s.last && s.last[0] === r && s.last[1] === c,
        playRose: can && !!s.last && s.human === 1, playBleu: can && !!s.last && s.human === 2,
        win: s.winCells.some(function (m) { return m[0] === r && m[1] === c; }),
        label: where + (v === 1 ? ' : cube rose' : v === 2 ? ' : cube bleu' : can ? ' : vide, jouable' : ' : vide'),
        pick: function () { self.play(r, c); }
      });
    })(r, c);
    var LV = [
      ['brain_1', 'Facile', 'Suit son intuition, mais joue souvent au hasard : idéal pour découvrir.'],
      ['brain_2', 'Intermédiaire', 'Joue d’intuition sans calculer, avec quelques coups au hasard.'],
      ['brain_3', 'Difficile', 'Son intuition est solide et il se trompe rarement.'],
      ['brain_4', 'Hardcore', 'Calcule avant de jouer et résout les fins de partie.'],
      ['brain_5', 'Extrême', 'Le cerveau complet : joue les preuves et réfléchit environ 1 s par coup.'],
      ['brain_auto', 'Adaptatif', 'S’ajuste à votre niveau après chaque partie.']
    ];
    var levelName = '', levelDesc = '';
    var levels = LV.map(function (l) {
      var on = l[0] === s.level;
      if (on) { levelName = l[1]; levelDesc = l[2]; }
      return { name: l[1], on: on, off: !on, pick: function () { self.start(l[0], s.side); } };
    });
    var SD = [['rose', 'Rose', 'vous commencez'], ['bleu', 'Bleu', 'le cerveau commence'], ['hasard', 'Au hasard', 'tiré à chaque partie']];
    var sides = SD.map(function (d) {
      var on = d[0] === s.side;
      return { label: d[1], sub: d[2], on: on, off: !on, rose: d[0] === 'rose', bleu: d[0] === 'bleu', pick: function () { self.start(s.level, d[0]); } };
    });
    var status = '';
    if (!s.over) {
      if (s.turn === s.human) status = s.history.length === 0 ? 'À vous de jouer : posez votre premier cube où vous voulez' : 'À vous de jouer sur une case encadrée';
      else status = 'Le cerveau réfléchit…';
    }
    var overTitle = '', overSub = '';
    if (s.over) {
      if (s.over.winner === 0) { overTitle = 'MATCH NUL'; overSub = 'Plus aucun alignement possible.'; }
      else if (s.over.winner === s.human) { overTitle = 'VICTOIRE'; overSub = 'Quatre cubes alignés en ' + s.history.length + ' coups.'; }
      else { overTitle = 'DÉFAITE'; overSub = 'Le cerveau a aligné quatre cubes.'; }
    }
    var rows = s.history.map(function (m, i) {
      return { n: '#' + (i + 1), who: m.p === s.human ? 'Vous' : 'Cerveau', rose: m.p === 1, bleu: m.p === 2, pos: '(' + (m.r + 1) + ', ' + (m.c + 1) + ')' };
    }).reverse();
    return {
      cells: cells, levels: levels, levelName: levelName, levelDesc: levelDesc, sides: sides,
      humanRose: s.human === 1, humanBleu: s.human === 2,
      status: status, over: !!s.over, overTitle: overTitle, overSub: overSub,
      rows: rows, noHistory: rows.length === 0, moveLine: rows.length ? 'Coup ' + rows.length : 'Nouvelle partie',
      newGame: function () { self.start(s.level, s.side); },
      undo: function () { self.undo(); }
    };
  }
}'''

PILL = "width: 100%; min-height: 44px; padding: 0 10px; border-radius: 6px; font: inherit; font-size: 15px; cursor: pointer; box-sizing: border-box"
PILL_ON = f"{PILL}; border: 1px solid {TX}; background: {TX}; color: {BG}; font-weight: 600"
PILL_OFF = f"{PILL}; border: 1px solid {NEUT}; background: transparent; color: {TX}; font-weight: 500"
SIDE = "width: 100%; min-height: 64px; padding: 8px 12px; border-radius: 6px; font: inherit; cursor: pointer; box-sizing: border-box; display: flex; flex-direction: column; align-items: flex-start; justify-content: center; gap: 2px; text-align: left"
SIDE_ON = f"{SIDE}; border: 1px solid {TX}; background: {PANEL}; color: {TX}"
SIDE_OFF = f"{SIDE}; border: 1px solid {NEUT}; background: transparent; color: {TX}"


def side_inner():
    return (f'<span style="display: flex; align-items: center; gap: 8px; font-size: 16px; font-weight: 600">'
            f'<sc-if value="{{{{sd.rose}}}}" hint-placeholder-val="{{{{false}}}}"><span style="width: 14px; height: 14px; border-radius: 3px; background: {ROSE}"></span></sc-if>'
            f'<sc-if value="{{{{sd.bleu}}}}" hint-placeholder-val="{{{{false}}}}"><span style="width: 14px; height: 14px; border-radius: 3px; background: {BLEU}"></span></sc-if>'
            f'{{{{sd.label}}}}</span><span style="font-size: 13px; color: {MUT}">{{{{sd.sub}}}}</span>')


def tabs(active):
    def t(label, href, on):
        if on:
            return f'<a href="{href}" style="padding: 12px 4px; color: {TX}; font-weight: 600; text-decoration: none; box-shadow: inset 0 -2px 0 {ROSE}">{label}</a>'
        return f'<a href="{href}" style="padding: 12px 4px; font-weight: 500; text-decoration: none">{label}</a>'
    return (f'<nav aria-label="Mode de jeu" style="display: flex; gap: 28px; margin-bottom: 24px; border-bottom: 1px solid {LINE}; font-size: 16px">'
            + t("Contre l’IA", "Jouer.dc.html", active == "ia") + t("En ligne", "EnLigne.dc.html", active == "ligne") + '</nav>')


def build():
    cellbtn = f"{cell_style()}; border: 0; padding: 0; margin: 0; font: inherit; cursor: pointer; display: block; width: 100%"
    left = f'''<div style="display: flex; align-items: center; justify-content: space-between; min-height: 40px; font-size: 15px">
<sc-if value="{{{{humanRose}}}}" hint-placeholder-val="{{{{true}}}}"><span style="display: flex; align-items: center; gap: 10px; color: {MUT}"><span style="width: 14px; height: 14px; border-radius: 3px; background: {BLEU}"></span>Cerveau · {{{{levelName}}}}</span><span style="display: flex; align-items: center; gap: 10px; font-weight: 600">Vous<span style="width: 14px; height: 14px; border-radius: 3px; background: {ROSE}"></span></span></sc-if>
<sc-if value="{{{{humanBleu}}}}" hint-placeholder-val="{{{{false}}}}"><span style="display: flex; align-items: center; gap: 10px; color: {MUT}"><span style="width: 14px; height: 14px; border-radius: 3px; background: {ROSE}"></span>Cerveau · {{{{levelName}}}}</span><span style="display: flex; align-items: center; gap: 10px; font-weight: 600">Vous<span style="width: 14px; height: 14px; border-radius: 3px; background: {BLEU}"></span></span></sc-if>
</div>
<div style="position: relative; margin-top: 10px; width: min(100%, 572px)">
<div style="display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 6px; padding: 14px; box-sizing: border-box; background: {TRAY}; border-radius: 16px; box-shadow: inset 0 0 0 1px {LINE}">
<sc-for list="{{{{cells}}}}" as="cell" hint-placeholder-count="49">
<button type="button" aria-label="{{{{cell.label}}}}" onClick="{{{{cell.pick}}}}" style="{cellbtn}">
<sc-if value="{{{{cell.rose}}}}" hint-placeholder-val="{{{{false}}}}"><span style="position: absolute; inset: 7%; border-radius: 16%; background: {ROSE}"></span></sc-if>
<sc-if value="{{{{cell.bleu}}}}" hint-placeholder-val="{{{{false}}}}"><span style="position: absolute; inset: 7%; border-radius: 16%; background: {BLEU}"></span></sc-if>
<sc-if value="{{{{cell.last}}}}" hint-placeholder-val="{{{{false}}}}"><span style="position: absolute; inset: 40%; border-radius: 3px; background: {BG}"></span></sc-if>
<sc-if value="{{{{cell.win}}}}" hint-placeholder-val="{{{{false}}}}"><span style="position: absolute; inset: 1%; border-radius: 18%; box-shadow: 0 0 0 3px #FFFFFF"></span></sc-if>
<sc-if value="{{{{cell.playRose}}}}" hint-placeholder-val="{{{{false}}}}"><span style="position: absolute; inset: 0; border-radius: 9px; box-shadow: inset 0 0 0 2px {ROSE}"></span></sc-if>
<sc-if value="{{{{cell.playBleu}}}}" hint-placeholder-val="{{{{false}}}}"><span style="position: absolute; inset: 0; border-radius: 9px; box-shadow: inset 0 0 0 2px {BLEU}"></span></sc-if>
</button>
</sc-for>
</div>
<sc-if value="{{{{over}}}}" hint-placeholder-val="{{{{false}}}}">
<div style="margin-top: 14px; padding: 18px 22px; box-sizing: border-box; border: 1px solid {TX}; border-radius: 10px; display: flex; flex-wrap: wrap; align-items: center; gap: 14px 24px">
<div style="flex: 1 1 200px"><p style="margin: 0; font-family: {DISP}; font-size: 24px; letter-spacing: 1px">{{{{overTitle}}}}</p><p style="margin: 4px 0 0; font-size: 15px; color: {MUT}">{{{{overSub}}}}</p></div>
<div style="display: flex; flex-wrap: wrap; gap: 10px">{btn("Nouvelle partie", "primary", attrs='onClick="{{newGame}}"')}{btn("Analyser la partie", "secondary", href="Revue.dc.html")}</div>
</div>
</sc-if>
</div>
<p aria-live="polite" style="margin: 16px 0 0; min-height: 26px; font-size: 18px; font-weight: 600">{{{{status}}}}</p>
<p style="margin: 2px 0 0; font-family: {MONO}; font-size: 13px; color: {DIM}">{{{{moveLine}}}}</p>'''

    right = f'''{kicker("Contre l’IA")}
{h1("JOUER")}
{section(f"""{h2("Adversaire")}
<div style="margin-top: 12px; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px">
<sc-for list="{{{{levels}}}}" as="lv" hint-placeholder-count="6">
<div>
<sc-if value="{{{{lv.on}}}}" hint-placeholder-val="{{{{false}}}}"><button type="button" aria-pressed="true" style="{PILL_ON}">{{{{lv.name}}}}</button></sc-if>
<sc-if value="{{{{lv.off}}}}" hint-placeholder-val="{{{{true}}}}"><button type="button" aria-pressed="false" onClick="{{{{lv.pick}}}}" style="{PILL_OFF}">{{{{lv.name}}}}</button></sc-if>
</div>
</sc-for>
</div>
<p style="margin: 12px 0 0; min-height: 44px; font-size: 15px; line-height: 1.45; color: {TX2}">{{{{levelDesc}}}}</p>""", mt=20)}
{section(f"""{h2("Votre camp")}
<div style="margin-top: 12px; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px">
<sc-for list="{{{{sides}}}}" as="sd" hint-placeholder-count="3">
<div>
<sc-if value="{{{{sd.on}}}}" hint-placeholder-val="{{{{false}}}}"><button type="button" aria-pressed="true" style="{SIDE_ON}">{side_inner()}</button></sc-if>
<sc-if value="{{{{sd.off}}}}" hint-placeholder-val="{{{{true}}}}"><button type="button" aria-pressed="false" onClick="{{{{sd.pick}}}}" style="{SIDE_OFF}">{side_inner()}</button></sc-if>
</div>
</sc-for>
</div>
<p style="margin: 12px 0 0; font-size: 14px; color: {MUT}">Rose pose toujours le premier cube. Changer d’adversaire ou de camp lance une nouvelle partie.</p>""", mt=18)}
<div style="margin-top: 22px; display: flex; flex-wrap: wrap; gap: 10px">
{btn("Nouvelle partie", "primary", attrs='onClick="{{newGame}}"')}
{btn("Annuler le coup", "secondary", attrs='onClick="{{undo}}"')}
</div>
<p style="margin: 16px 0 0; font-size: 14px; line-height: 1.5; color: {MUT}">Mode classique, sans aide. Pour jouer avec les pourcentages et le coach, passez par <a href="Entraineur.dc.html" style="color: {TX}">l’entraîneur</a>.</p>
{section(f"""{h2("Historique")}
<sc-if value="{{{{noHistory}}}}" hint-placeholder-val="{{{{true}}}}"><p style="margin: 10px 0 0; font-size: 15px; color: {MUT}">Aucun coup joué.</p></sc-if>
<ol style="margin: 10px 0 0; padding: 0; list-style: none; max-height: 150px; overflow-y: auto; font-family: {MONO}; font-size: 14px; display: flex; flex-direction: column; gap: 4px">
<sc-for list="{{{{rows}}}}" as="row" hint-placeholder-count="0">
<li style="display: grid; grid-template-columns: 44px 28px 96px 1fr; align-items: center"><span style="color: {DIM}">{{{{row.n}}}}</span><span><sc-if value="{{{{row.rose}}}}" hint-placeholder-val="{{{{false}}}}"><span style="display: block; width: 12px; height: 12px; border-radius: 3px; background: {ROSE}"></span></sc-if><sc-if value="{{{{row.bleu}}}}" hint-placeholder-val="{{{{false}}}}"><span style="display: block; width: 12px; height: 12px; border-radius: 3px; background: {BLEU}"></span></sc-if></span><span>{{{{row.who}}}}</span><span>{{{{row.pos}}}}</span></li>
</sc-for>
</ol>""", mt=20)}'''

    body = tabs("ia") + two_cols(left, right, side=400)
    html = page("Jouer", "jouer contre l'IA", "Jouer", body, 980, script=SCRIPT)
    return html


if __name__ == "__main__":
    build()
