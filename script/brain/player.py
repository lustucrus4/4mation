"""
Le joueur « cerveau » pour un vrai match (bot) : ce qu'il sait prouver d'abord.

  1. certificat de preuve (ouvertures gagnantes de X, sous les 8 symétries) ;
  2. fin de partie exacte (solveur) dès `solve_max` cases vides ;
  3. coup de non-perte prouvé (ouvertures nulles, X comme O) ;
  4. sinon recherche MCTS guidée par le réseau.
"""

from __future__ import annotations

import time

from endgame import Budget, EndgameSolver
from mcts import choose, make_root, run_search


class BrainPlayer:
    def __init__(self, evaluator, oracle, sims=400, solve_max=16, solve_nodes=3_000_000, proofbook=None, nonloss=None,
                 time_target=0.0, time_max=0.0, max_sims=20000):
        self.ev = evaluator
        self.oracle = oracle
        self.sims = sims
        self.solve_max = solve_max
        self.solver = EndgameSolver(cache_size=2_000_000, max_nodes=solve_nodes)
        self.proofbook = proofbook
        self.nonloss = nonloss
        # budget de temps (0 = nombre fixe de simulations `sims`) : la recherche s'arrête
        # dès time_target, et jamais après time_max (solveur exact compris)
        self.time_target = time_target
        self.time_max = time_max or time_target
        self.max_sims = max_sims
        self.last = {}
        self.stats = {"preuve": 0, "exact": 0, "non_perte": 0, "recherche": 0}

    def move(self, board, player, last_move, rng):
        if self.proofbook is not None:
            m = self.proofbook.move(board, player, last_move)
            if m is not None:
                self.stats["preuve"] += 1
                return m
        t0 = time.perf_counter()
        empty = int((board == 0).sum())
        if empty <= self.solve_max:
            self.solver.nodes = 0
            self.solver.deadline = t0 + 0.5 * self.time_target if self.time_target else 0.0
            try:
                v, m = self.solver.solve_board(board, player, last_move)
                if m >= 0:
                    self.stats["exact"] += 1
                    return m
            except Budget:
                pass
        if self.nonloss is not None:
            m = self.nonloss.move(board, player, last_move)
            if m is not None:
                self.stats["non_perte"] += 1
                return m
        root = make_root(board, player, last_move, self.oracle, use_oracle=False)
        if self.time_target:
            n = 0
            stop = t0 + self.time_target
            hard = t0 + self.time_max - 0.05
            while n < self.max_sims:
                run_search([root], 16, [self.ev], self.oracle)
                n += 16
                now = time.perf_counter()
                if now >= stop or now >= hard:
                    break
            self.last = {"simulations": n, "secondes": round(time.perf_counter() - t0, 3)}
        else:
            run_search([root], self.sims, [self.ev], self.oracle)
        self.stats["recherche"] += 1
        return choose(root, getattr(self, "temperature", 0.0), rng)
