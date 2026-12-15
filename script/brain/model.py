"""
Petit réseau résiduel valeur + politique pour 4mation (plateau 7x7).

Entrée : 4 plans 7x7 (pierres du trait, pierres adverses, coups légaux, dernier coup)
         + 1 plan constant ajouté ici (aide le réseau à voir les bords).
Sorties : valeur 3 classes (gain / nulle / perte pour le trait)
          politique 49 cases, masquée par le plan des coups légaux.
"""

from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F


class ResBlock(nn.Module):
    def __init__(self, ch: int):
        super().__init__()
        self.c1 = nn.Conv2d(ch, ch, 3, padding=1, bias=False)
        self.b1 = nn.BatchNorm2d(ch)
        self.c2 = nn.Conv2d(ch, ch, 3, padding=1, bias=False)
        self.b2 = nn.BatchNorm2d(ch)

    def forward(self, x):
        y = F.relu(self.b1(self.c1(x)))
        y = self.b2(self.c2(y))
        return F.relu(x + y)


class BrainNet(nn.Module):
    def __init__(self, blocks: int = 6, ch: int = 64, in_planes: int = 4):
        super().__init__()
        self.config = {"blocks": blocks, "ch": ch, "in_planes": in_planes}
        self.stem = nn.Sequential(
            nn.Conv2d(in_planes + 1, ch, 3, padding=1, bias=False), nn.BatchNorm2d(ch), nn.ReLU()
        )
        self.body = nn.Sequential(*[ResBlock(ch) for _ in range(blocks)])
        # tête valeur
        self.v_conv = nn.Sequential(nn.Conv2d(ch, 8, 1, bias=False), nn.BatchNorm2d(8), nn.ReLU())
        self.v_fc = nn.Sequential(nn.Linear(8 * 49, 128), nn.ReLU(), nn.Linear(128, 3))
        # tête politique
        self.p_conv = nn.Sequential(nn.Conv2d(ch, 4, 1, bias=False), nn.BatchNorm2d(4), nn.ReLU())
        self.p_fc = nn.Linear(4 * 49, 49)

    def forward(self, x: torch.Tensor):
        """x : (B,4,7,7) float. Retourne (logits valeur (B,3), logits politique masqués (B,49))."""
        ones = torch.ones_like(x[:, :1])
        h = self.body(self.stem(torch.cat([x, ones], dim=1)))
        v = self.v_fc(self.v_conv(h).flatten(1))
        p = self.p_fc(self.p_conv(h).flatten(1))
        legal = x[:, 2].flatten(1) > 0.5
        p = p.masked_fill(~legal, -1e4)
        return v, p


def load_checkpoint(path, device="cpu") -> BrainNet:
    ck = torch.load(path, map_location=device, weights_only=False)
    net = BrainNet(**ck["config"]).to(device)
    net.load_state_dict(ck["model"])
    net.eval()
    return net
