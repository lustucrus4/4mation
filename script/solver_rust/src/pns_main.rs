//! `4mation-pns` : prouve un gain forcé par recherche df-pn et écrit l'arbre de
//! preuve au format de `scripts/prove_tree.py` (à revérifier avec `verify`).
//!
//!     4mation-pns --opening "1,1 2,2" --out proof.json --tt-mb 4096 --time-s 3600
//!
//! L'attaquant est le joueur qui a joué le dernier coup de l'ouverture.
//! Code de sortie : 0 prouvé, 2 réfuté (l'attaquant ne gagne pas), 3 temps écoulé.

use std::collections::{HashMap, HashSet};
use std::time::Instant;

use clap::Parser;
use formation_worker::pns::{Pns, Pos, Stuck};
use serde_json::json;

#[derive(Parser)]
#[command(about = "Preuve df-pn d'un gain forcé à 4mation")]
struct Args {
    /// Coups de l'ouverture, ex. "1,1 2,2".
    #[arg(long)]
    opening: String,
    /// Fichier de sortie (JSON, format prove_tree).
    #[arg(long)]
    out: String,
    /// Mémoire de la table de transposition, en Mo.
    #[arg(long, default_value_t = 4096)]
    tt_mb: usize,
    /// Limite de temps en secondes (0 : aucune).
    #[arg(long, default_value_t = 0)]
    time_s: u64,
    /// Paramètre ε du seuil 1 + ε.
    #[arg(long, default_value_t = 0.25)]
    eps: f64,
    /// Position sans coup légal : defender-ok (prudent pour un gain, défaut),
    /// mover-loses (convention du moteur), defender-fails (prudent pour une non-perte).
    #[arg(long, default_value = "auto")]
    stuck: String,
    /// Joueur dont on cherche le gain (par défaut : l'auteur du dernier coup).
    #[arg(long)]
    attacker: Option<u8>,
    /// Si l'attaquant ne gagne pas, chercher et écrire la preuve que le défenseur
    /// ne perd pas (nulle ou gain du défenseur).
    #[arg(long)]
    hold: bool,
}

fn main() {
    let a = Args::parse();
    let mut n = Pos::start();
    let mut opening: Vec<(u8, u8)> = Vec::new();
    for part in a.opening.split_whitespace() {
        let mut it = part.split(',');
        let r: u8 = it.next().unwrap().parse().expect("ligne");
        let c: u8 = it.next().unwrap().parse().expect("colonne");
        let mv = r * 7 + c;
        assert!(n.moves() & (1u64 << mv) != 0, "coup illégal dans l'ouverture : {part}");
        n = n.play(mv);
        opening.push((r, c));
    }
    let attacker = a.attacker.unwrap_or(if opening.is_empty() { 1 } else { 3 - n.side });
    let t0 = Instant::now();
    let mut p = Pns::new(attacker, a.tt_mb, a.eps, a.time_s);
    p.stuck = match a.stuck.as_str() {
        "auto" => if a.hold { Stuck::DefenderFails } else { Stuck::DefenderOk },
        "defender-ok" => Stuck::DefenderOk,
        "mover-loses" => Stuck::MoverLoses,
        "defender-fails" => Stuck::DefenderFails,
        o => panic!("--stuck inconnu : {o}"),
    };
    // solve dit si le joueur au trait atteint son but ; on le ramène à l'attaquant.
    let res = p.solve(&n).map(|v| if n.side == attacker { v } else { !v });
    let search_s = t0.elapsed().as_secs_f64();
    eprintln!(
        "recherche : {} — {} nœuds, table {}, {:.1} s",
        match res {
            Some(true) => "PROUVÉ",
            Some(false) => "RÉFUTÉ (l'attaquant ne gagne pas de force)",
            None => "temps écoulé",
        },
        p.nodes,
        p.tt_len(),
        search_s
    );
    if std::env::var("PNS_DEBUG").is_ok() {
        for (mv, phi, delta, term) in p.child_values(&n) {
            eprintln!("  coup {},{} : φ={} δ={}{}", mv / 7, mv % 7, phi, delta, if term { " (fin)" } else { "" });
        }
    }
    let mut moves: HashMap<String, (u8, u8)> = HashMap::new();
    let mut ok = false;
    if res == Some(true) {
        let mut seen = HashSet::new();
        // Plus de limite de temps pour l'extraction.
        p.stopped = false;
        let mut q = p;
        ok = q.extract(&n, &mut moves, &mut seen);
        eprintln!("extraction : {} — {} coups d'attaque, {:.1} s", if ok { "OK" } else { "ÉCHEC" }, moves.len(), t0.elapsed().as_secs_f64() - search_s);
        p = q;
    } else if res == Some(false) && a.hold {
        let mut seen = HashSet::new();
        p.stopped = false;
        ok = p.extract_hold(&n, &mut moves, &mut seen);
        eprintln!("extraction (non-perte du défenseur) : {} — {} coups de défense", if ok { "OK" } else { "ÉCHEC" }, moves.len());
    }
    let mv_json: serde_json::Map<String, serde_json::Value> =
        moves.iter().map(|(k, (r, c))| (k.clone(), json!([r, c]))).collect();
    let data = json!({
        "root": {"opening": opening.iter().map(|(r, c)| json!([r, c])).collect::<Vec<_>>(), "attacker": attacker},
        "attacker": attacker,
        "goal": if res == Some(false) && a.hold { "nonperte" } else { "gain" },
        "stuck": a.stuck,
        "proven": ok,
        "method": "df-pn",
        "nodes": p.nodes,
        "seconds": (t0.elapsed().as_secs_f64() * 10.0).round() / 10.0,
        "moves": mv_json,
    });
    std::fs::write(&a.out, serde_json::to_string(&data).unwrap()).expect("écriture");
    std::process::exit(match res {
        Some(true) if ok => 0,
        Some(true) => 4,
        Some(false) if a.hold && ok => 5,
        Some(false) => 2,
        None => 3,
    });
}
