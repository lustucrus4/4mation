//! Recherche par nombres de preuve (df-pn) pour prouver un gain forcé.
//!
//! L'alpha-bêta du moteur (`engine.rs`) cherche en largeur complète jusqu'à une
//! profondeur donnée : pour un mat en 41 demi-coups, il doit d'abord épuiser
//! toutes les profondeurs inférieures. La recherche par nombres de preuve
//! (Allis 1994, version en profondeur d'abord de Nagai 2002) ne fixe pas de
//! profondeur : elle développe toujours la position « la plus facile à
//! prouver ou à réfuter », mesurée par deux nombres :
//!
//! - φ (phi) : coût estimé pour prouver que le joueur au trait atteint son but ;
//! - δ (delta) : coût estimé pour prouver qu'il ne l'atteint pas.
//!
//! Le but de l'attaquant est de gagner ; celui du défenseur, de ne pas perdre
//! (une nulle suffit). Une position est prouvée quand φ = 0, réfutée quand δ = 0.
//!
//! Le résultat n'a pas besoin d'être cru : `extract` écrit l'arbre de preuve au
//! format de `scripts/prove_tree.py`, que `prove_tree.py verify` revérifie avec
//! les seules règles Python. Une collision de clé, une erreur de règle ou un bug
//! ici ferait échouer cette vérification.
//!
//! Variante utilisée : df-pn avec le seuil « 1 + ε » (Pawlewicz et Lew 2007),
//! qui limite les allers-retours entre deux branches de coût proche.

use std::collections::{HashMap, HashSet};
use std::time::{Duration, Instant};

use crate::proof::{
    collect_moves, empty_hashes, has_four, move_mask, prune_symmetric, sort_moves, tt_key, CELLS,
};

/// « Infini » pour φ et δ. Les sommes non résolues sont plafonnées juste en dessous.
pub const INF: u32 = 1 << 30;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct Pos {
    pub p1: u64,
    pub p2: u64,
    /// Joueur au trait (1 ou 2).
    pub side: u8,
    /// Dernier coup joué (indice r * 7 + c), 255 au début.
    pub last: u8,
}

impl Pos {
    pub fn start() -> Self {
        Pos { p1: 0, p2: 0, side: 1, last: 255 }
    }

    #[inline]
    pub fn my(&self) -> u64 {
        if self.side == 1 { self.p1 } else { self.p2 }
    }

    #[inline]
    pub fn opp(&self) -> u64 {
        if self.side == 1 { self.p2 } else { self.p1 }
    }

    #[inline]
    pub fn moves(&self) -> u64 {
        move_mask(self.p1, self.p2, self.side, self.last)
    }

    #[inline]
    pub fn play(&self, mv: u8) -> Pos {
        let bit = 1u64 << mv;
        let (p1, p2) = if self.side == 1 { (self.p1 | bit, self.p2) } else { (self.p1, self.p2 | bit) };
        Pos { p1, p2, side: 3 - self.side, last: mv }
    }

    /// Clé du format Python (`prove_tree.key_of`) : 49 chiffres, dernier coup, trait.
    pub fn py_key(&self) -> String {
        let mut s = String::with_capacity(56);
        for i in 0..CELLS {
            let ch = if (self.p1 >> i) & 1 == 1 {
                '1'
            } else if (self.p2 >> i) & 1 == 1 {
                '2'
            } else {
                '0'
            };
            s.push(ch);
        }
        s.push(':');
        if self.last == 255 {
            s.push('-');
        } else {
            s.push_str(&format!("{}{}", self.last / 7, self.last % 7));
        }
        s.push(':');
        s.push_str(&self.side.to_string());
        s
    }
}

/// Coup gagnant immédiat du joueur au trait, s'il en existe un.
#[inline]
fn immediate_win(n: &Pos) -> Option<u8> {
    let my = n.my();
    let mut b = n.moves();
    while b != 0 {
        let i = b.trailing_zeros() as u8;
        b &= b - 1;
        if has_four(my | (1u64 << i)) {
            return Some(i);
        }
    }
    None
}

/// Convention pour un joueur au trait sans aucun coup légal (cas non prévu par
/// les règles Python, donc refusé par les deux vérificateurs).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Stuck {
    DefenderOk,
    MoverLoses,
    DefenderFails,
}

#[derive(Clone, Copy)]
struct Entry {
    phi: u32,
    delta: u32,
    /// Nœuds dépensés sous cette position (sert au ménage de la table).
    work: u32,
}

pub struct Pns {
    pub attacker: u8,
    tt: HashMap<u64, Entry>,
    cap: usize,
    e1: u64,
    e2: u64,
    pub nodes: u64,
    pub gc_runs: u32,
    eps: f64,
    deadline: Option<Instant>,
    pub stopped: bool,
    t0: Instant,
    progress_every: u64,
    root: Option<Pos>,
    /// Que vaut une position sans coup légal ? Les règles Python ne le disent pas.
    pub stuck: Stuck,
}

impl Pns {
    /// `tt_mb` : mémoire visée pour la table (environ 32 octets par entrée).
    pub fn new(attacker: u8, tt_mb: usize, eps: f64, time_s: u64) -> Self {
        let cap = (tt_mb * 1024 * 1024 / 32).max(1 << 16);
        let (e1, e2) = empty_hashes();
        Pns {
            attacker,
            tt: HashMap::with_capacity(cap / 2),
            cap,
            e1,
            e2,
            nodes: 0,
            gc_runs: 0,
            eps,
            deadline: if time_s == 0 { None } else { Some(Instant::now() + Duration::from_secs(time_s)) },
            stopped: false,
            t0: Instant::now(),
            progress_every: 1 << 21,
            root: None,
            stuck: Stuck::DefenderOk,
        }
    }

    /// Valeurs (φ, δ) des coups du joueur au trait, pour le diagnostic.
    pub fn child_values(&self, n: &Pos) -> Vec<(u8, u32, u32, bool)> {
        let mut out = Vec::new();
        let mut b = n.moves();
        while b != 0 {
            let mv = b.trailing_zeros() as u8;
            b &= b - 1;
            let c = n.play(mv);
            let (phi, delta) = self.lookup(&c);
            out.push((mv, phi, delta, self.status(&c).is_some()));
        }
        out
    }

    pub fn tt_len(&self) -> usize {
        self.tt.len()
    }

    #[inline]
    fn key(&self, n: &Pos) -> u64 {
        tt_key(n.p1, n.p2, n.side, n.last, self.e1, self.e2)
    }

    /// Valeur connue sans recherche : position finie, ou gain immédiat du joueur au trait.
    /// Rend (φ, δ) du point de vue du joueur au trait.
    #[inline]
    fn status(&self, n: &Pos) -> Option<(u32, u32)> {
        if has_four(n.opp()) {
            return Some((INF, 0)); // l'adversaire vient d'aligner quatre
        }
        let defender = n.side != self.attacker;
        if (n.p1 | n.p2).count_ones() as usize == CELLS {
            // Nulle : suffit au défenseur, échec pour l'attaquant.
            return Some(if defender { (0, INF) } else { (INF, 0) });
        }
        let mask = n.moves();
        if mask == 0 {
            // Aucun coup légal. Les règles Python ne savent pas conclure : on ne
            // compte pas cette branche comme gagnée pour l'attaquant.
            return Some(match self.stuck {
                // Prudent pour une preuve de gain : l'attaquant n'y gagne jamais.
                Stuck::DefenderOk => if defender { (0, INF) } else { (INF, 0) },
                // Convention du moteur Rust : le joueur bloqué perd.
                Stuck::MoverLoses => (INF, 0),
                // Prudent pour une preuve de non-perte : le défenseur y échoue toujours.
                Stuck::DefenderFails => if defender { (INF, 0) } else { (0, INF) },
            });
        }
        if immediate_win(n).is_some() {
            return Some((0, INF));
        }
        None
    }

    #[inline]
    fn lookup(&self, n: &Pos) -> (u32, u32) {
        if let Some(v) = self.status(n) {
            return v;
        }
        if let Some(e) = self.tt.get(&self.key(n)) {
            return (e.phi, e.delta);
        }
        // Initialisation par mobilité : prouver le but du joueur au trait demande
        // un seul bon coup, le réfuter demande de réfuter tous ses coups.
        (1, n.moves().count_ones())
    }

    fn store(&mut self, n: &Pos, phi: u32, delta: u32, work: u64) {
        let k = self.key(n);
        let w = work.min(u32::MAX as u64) as u32;
        let e = self.tt.entry(k).or_insert(Entry { phi, delta, work: 0 });
        e.phi = phi;
        e.delta = delta;
        e.work = e.work.saturating_add(w);
        if self.tt.len() >= self.cap {
            self.gc();
        }
    }

    /// Ménage : enlève d'abord les positions non résolues peu coûteuses, puis,
    /// s'il le faut, des positions résolues peu coûteuses (elles se recalculent).
    fn gc(&mut self) {
        self.gc_runs += 1;
        let target = self.cap * 6 / 10;
        let mut tu: u32 = 1;
        let mut tr: u32 = 0;
        loop {
            self.tt.retain(|_, e| {
                let resolved = e.phi == 0 || e.delta == 0;
                if resolved { e.work > tr } else { e.work > tu }
            });
            if self.tt.len() <= target {
                break;
            }
            if tu < u32::MAX / 4 {
                tu = tu.saturating_mul(4);
            } else {
                tr = if tr == 0 { 1 } else { tr.saturating_mul(4) };
                if tr >= u32::MAX / 4 {
                    break;
                }
            }
        }
    }

    fn children(&self, n: &Pos) -> Vec<Pos> {
        let mut buf = collect_moves(n.moves());
        sort_moves(&mut buf, n.my(), n.opp());
        prune_symmetric(&mut buf, n.p1, n.p2, n.last);
        (0..buf.n).map(|i| n.play(buf.m[i])).collect()
    }

    fn check_time(&mut self) {
        if let Some(d) = self.deadline {
            if Instant::now() >= d {
                self.stopped = true;
            }
        }
    }

    fn progress(&self) {
        let (phi, delta) = match self.root {
            Some(r) => self.lookup(&r),
            None => (0, 0),
        };
        eprintln!(
            "  {:>12} nœuds  table {:>10}  ménages {:>3}  racine φ={} δ={}  {:>7.0} s",
            self.nodes,
            self.tt.len(),
            self.gc_runs,
            phi,
            delta,
            self.t0.elapsed().as_secs_f64()
        );
    }

    /// Une itération de df-pn sous les seuils (thphi, thdelta).
    fn mid(&mut self, n: &Pos, thphi: u32, thdelta: u32) {
        self.nodes += 1;
        if self.nodes & 4095 == 0 {
            self.check_time();
            if self.nodes % self.progress_every == 0 {
                self.progress();
            }
        }
        if self.stopped {
            return;
        }
        let start = self.nodes;
        let kids = self.children(n);
        let mut vals: Vec<(u32, u32)> = Vec::with_capacity(kids.len());
        loop {
            vals.clear();
            for c in &kids {
                vals.push(self.lookup(c));
            }
            // φ(n) = min δ(enfant) ; δ(n) = Σ φ(enfant).
            let mut phi_n = INF;
            let mut delta_sum: u64 = 0;
            let mut best = 0usize;
            let mut d2 = INF; // deuxième plus petit δ
            for (i, &(cphi, cdelta)) in vals.iter().enumerate() {
                delta_sum += cphi as u64;
                if cdelta < phi_n {
                    d2 = phi_n;
                    phi_n = cdelta;
                    best = i;
                } else if cdelta < d2 {
                    d2 = cdelta;
                }
            }
            let (phi_n, delta_n) = if phi_n == 0 {
                (0, INF)
            } else if delta_sum == 0 {
                (INF, 0)
            } else {
                (phi_n, delta_sum.min((INF - 1) as u64) as u32)
            };
            if phi_n == 0 || delta_n == 0 || phi_n >= thphi || delta_n >= thdelta || self.stopped {
                self.store(n, phi_n, delta_n, self.nodes - start);
                return;
            }
            let (cphi, _) = vals[best];
            let grown = ((d2 as f64) * (1.0 + self.eps)).ceil() as u64;
            let c_thdelta = (thphi as u64).min(grown.max(d2 as u64 + 1)).min((INF - 1) as u64) as u32;
            let c_thphi = (thdelta as u64 + cphi as u64 - delta_n as u64).min((INF - 1) as u64) as u32;
            let c = kids[best];
            self.mid(&c, c_thphi, c_thdelta);
        }
    }

    /// Cherche jusqu'à preuve, réfutation ou fin du temps.
    /// Rend Some(true) prouvé, Some(false) réfuté, None si le temps est écoulé.
    pub fn solve(&mut self, n: &Pos) -> Option<bool> {
        if self.root.is_none() {
            self.root = Some(*n);
        }
        loop {
            let (phi, delta) = self.lookup(n);
            if phi == 0 {
                return Some(true);
            }
            if delta == 0 {
                return Some(false);
            }
            if self.stopped {
                return None;
            }
            self.mid(n, INF, INF);
        }
    }

    /// Le joueur au trait en n atteint-il son but ? (re-cherche si la table a oublié)
    fn proven_for_mover(&mut self, n: &Pos) -> Option<bool> {
        let (phi, delta) = self.lookup(n);
        if phi == 0 {
            return Some(true);
        }
        if delta == 0 {
            return Some(false);
        }
        self.solve(n)
    }

    /// Écrit l'arbre de preuve depuis n (attaquant ou défenseur au trait).
    /// `moves` reçoit, pour chaque position où l'attaquant joue, le coup gagnant.
    pub fn extract(
        &mut self,
        n: &Pos,
        moves: &mut HashMap<String, (u8, u8)>,
        seen: &mut HashSet<Pos>,
    ) -> bool {
        if !seen.insert(*n) {
            return true;
        }
        if n.side == self.attacker {
            if let Some(mv) = immediate_win(n) {
                moves.insert(n.py_key(), (mv / 7, mv % 7));
                return true;
            }
            let mut buf = collect_moves(n.moves());
            sort_moves(&mut buf, n.my(), n.opp());
            for pass in 0..2 {
                let mut chosen = None;
                for i in 0..buf.n {
                    let c = n.play(buf.m[i]);
                    if self.status(&c).is_some() {
                        continue; // nulle, ou le défenseur gagne aussitôt
                    }
                    let (_, delta) = self.lookup(&c);
                    if delta == 0 {
                        chosen = Some(buf.m[i]);
                        break;
                    }
                }
                if chosen.is_none() && pass == 0 {
                    // La table a pu oublier : on relance la recherche ici.
                    if self.solve(n) != Some(true) {
                        return false;
                    }
                    continue;
                }
                let Some(mv) = chosen else { return false };
                moves.insert(n.py_key(), (mv / 7, mv % 7));
                let c = n.play(mv);
                return self.extract(&c, moves, seen);
            }
            false
        } else {
            let mask = n.moves();
            if mask == 0 {
                return false;
            }
            let mut b = mask;
            while b != 0 {
                let mv = b.trailing_zeros() as u8;
                b &= b - 1;
                let c = n.play(mv);
                if has_four(c.opp()) || (c.p1 | c.p2).count_ones() as usize == CELLS {
                    return false;
                }
                // c : l'attaquant au trait, il doit y atteindre son but.
                if self.proven_for_mover(&c) != Some(true) {
                    return false;
                }
                if !self.extract(&c, moves, seen) {
                    return false;
                }
            }
            true
        }
    }
}

impl Pns {
    /// Arbre de « non-perte » du défenseur depuis n : pour chaque position où le
    /// défenseur joue, un coup qui tient ; tous les coups de l'attaquant sont
    /// suivis. Une feuille est une nulle (plateau plein) ou un alignement du
    /// défenseur. À vérifier avec `prove_tree.py verify` (but « nonperte »).
    pub fn extract_hold(
        &mut self,
        n: &Pos,
        moves: &mut HashMap<String, (u8, u8)>,
        seen: &mut HashSet<Pos>,
    ) -> bool {
        if !seen.insert(*n) {
            return true;
        }
        let defender = 3 - self.attacker;
        if n.side == defender {
            if let Some(mv) = immediate_win(n) {
                moves.insert(n.py_key(), (mv / 7, mv % 7));
                return true;
            }
            let mut buf = collect_moves(n.moves());
            sort_moves(&mut buf, n.my(), n.opp());
            for pass in 0..2 {
                let mut chosen = None;
                for i in 0..buf.n {
                    let c = n.play(buf.m[i]);
                    if (c.p1 | c.p2).count_ones() as usize == CELLS {
                        chosen = Some(buf.m[i]); // nulle : le défenseur tient
                        break;
                    }
                    if c.moves() == 0 {
                        continue; // attaquant bloqué : cas refusé par le vérificateur
                    }
                    let (_, delta) = self.lookup(&c);
                    if delta == 0 {
                        chosen = Some(buf.m[i]);
                        break;
                    }
                }
                if chosen.is_none() && pass == 0 {
                    if self.solve(n) != Some(true) {
                        return false;
                    }
                    continue;
                }
                let Some(mv) = chosen else { return false };
                moves.insert(n.py_key(), (mv / 7, mv % 7));
                let c = n.play(mv);
                if (c.p1 | c.p2).count_ones() as usize == CELLS {
                    return true;
                }
                return self.extract_hold(&c, moves, seen);
            }
            false
        } else {
            let mask = n.moves();
            if mask == 0 {
                return false;
            }
            let mut b = mask;
            while b != 0 {
                let mv = b.trailing_zeros() as u8;
                b &= b - 1;
                let c = n.play(mv);
                if has_four(c.opp()) {
                    return false; // l'attaquant aligne quatre
                }
                if (c.p1 | c.p2).count_ones() as usize == CELLS {
                    continue; // nulle
                }
                if c.moves() == 0 {
                    return false;
                }
                if self.proven_for_mover(&c) != Some(true) {
                    return false;
                }
                if !self.extract_hold(&c, moves, seen) {
                    return false;
                }
            }
            true
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn bit(r: u8, c: u8) -> u8 {
        r * 7 + c
    }

    #[test]
    fn gain_immediat_prouve() {
        // X : (3,0) (3,1) (3,2) ; O : (0,0) (0,1) ; dernier coup O en (2,3)... on
        // construit à la main une position où X gagne en un coup.
        let mut n = Pos::start();
        for mv in [bit(3, 0), bit(0, 0), bit(3, 1), bit(0, 1), bit(3, 2), bit(2, 3)] {
            n = n.play(mv);
        }
        // X au trait, (3,3) est voisin de (2,3) et aligne quatre.
        assert_eq!(n.side, 1);
        let mut p = Pns::new(1, 16, 0.25, 0);
        assert_eq!(p.solve(&n), Some(true));
        let mut moves = HashMap::new();
        let mut seen = HashSet::new();
        assert!(p.extract(&n, &mut moves, &mut seen));
        assert_eq!(moves.get(&n.py_key()), Some(&(3, 3)));
    }

    #[test]
    fn cle_python() {
        let n = Pos::start().play(bit(3, 3));
        let k = n.py_key();
        assert!(k.ends_with(":33:2"));
        assert_eq!(&k[24..25], "1");
    }
}
