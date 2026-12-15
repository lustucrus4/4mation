# -*- coding: utf-8 -*-
from lib import *
from pages1 import GAME

G8 = place(GAME[:8])          # à Rose de jouer, dernier cube bleu en (5,3)
LEGAL8 = neighbors(G8, 5, 3)  # (5,2) (6,2) (6,3) (6,4)


def figure(b, caption):
    return (f'<figure style="margin: 18px 0 0">{b}'
            f'<figcaption style="margin-top: 8px; font-size: 14px; color: {MUT}">{caption}</figcaption></figure>')


def rule(i, title, text, fig=""):
    return f'''<section id="regle-{i}" style="margin-top: 36px; padding-top: 24px; border-top: 1px solid {LINE}">
<h2 style="margin: 0; font-size: 22px; font-weight: 600"><span style="font-family: {MONO}; font-size: 15px; color: #FF7DBB; margin-right: 12px">{i:02d}</span>{title}</h2>
{text}{fig}
</section>'''


def regles():
    titles = ["Le plateau", "Objectif : aligner 4 cubes", "Alternance des tours", "Premier coup libre",
              "Règle de la frontière", "Coup valide en milieu de partie", "Règle de secours",
              "Menaces et blocages", "Pourquoi le centre domine", "Fin de partie"]
    toc = "".join(f'<a href="#regle-{i + 1}" style="display: flex; gap: 12px; align-items: baseline; min-height: 40px; font-size: 16px; text-decoration: none; color: {TX2}"><span style="font-family: {MONO}; font-size: 13px; color: {DIM}">{i + 1:02d}</span>{t}</a>' for i, t in enumerate(titles))
    win = empty()
    for (l, c) in [(3, 2), (4, 3), (5, 4), (6, 5)]: win[l - 1][c - 1] = 1
    for (l, c) in [(3, 3), (4, 4), (5, 3)]: win[l - 1][c - 1] = 2
    first = empty(); first[3][3] = 1
    mid = place(GAME[:3])
    full = place([(2, 2), (2, 1), (1, 2), (1, 1)])
    ghost = place([(4, 3), (3, 3), (4, 4), (3, 4), (4, 5), (5, 5)])
    p = lambda t: para(t, mt=12, maxw=680)
    secs = [
        rule(1, titles[0], p("Le plateau compte 7 lignes et 7 colonnes, soit 49 cases. Un joueur a les cubes roses, l’autre les cubes bleus. Les cases se notent (ligne, colonne) en partant du coin en haut à gauche.")),
        rule(2, titles[1], p("Le premier qui aligne quatre de ses cubes gagne : en ligne, en colonne ou en diagonale. Les quatre cubes doivent se suivre sans trou."),
             figure(board(win, win=[(2, 1), (3, 2), (4, 3), (5, 4)], maxw=320, label="Quatre cubes roses en diagonale"), "Rose gagne : quatre cubes en diagonale.")),
        rule(3, titles[2], p("Rose pose le premier cube, puis chacun joue à son tour, un cube à la fois. Un cube posé ne bouge plus.")),
        rule(4, titles[3], p("Le tout premier cube de la partie se pose sur n’importe quelle case.")),
        rule(5, titles[4], p("Ensuite, chaque cube doit toucher le dernier cube posé, par un côté ou par un coin. Les cases jouables sont donc les 8 cases voisines du dernier coup : c’est la frontière."),
             figure(board(first, last=(3, 3), play=neighbors(first, 4, 4), play_color=BLEU, maxw=320, label="Les huit cases voisines du premier cube"), "Rose a joué (4,4). Bleu choisit parmi les 8 cases encadrées.")),
        rule(6, titles[5], p("Seul le dernier cube compte. Une case qui touche un cube plus ancien, mais pas le dernier, est refusée."),
             figure(board(mid, last=(3, 2), play=neighbors(mid, 4, 3), play_color=BLEU, maxw=320, label="Cases jouables autour du dernier cube"), "Rose vient de jouer (4,3). La case (4,1) touche un cube rose plus ancien, pas le dernier : interdite.")),
        rule(7, titles[6], p("Si les 8 voisines du dernier cube sont toutes occupées, le joueur pose son cube sur n’importe quelle case vide qui touche un cube adverse. La règle normale reprend au coup suivant."),
             figure(board(full, last=(0, 0), play=[(2, 0), (2, 1)], play_color=ROSE, maxw=320, label="Dernier cube entièrement entouré"), "Le dernier cube, en (1,1), est entouré. Rose joue sur une case vide qui touche un cube bleu : (3,1) ou (3,2).")),
        rule(8, titles[7], p("Trois cubes alignés ne sont une vraie menace que si la case qui complète la ligne est sur la frontière. Sinon c’est une menace fantôme : l’adversaire n’a pas besoin d’y répondre tout de suite."),
             figure(board(ghost, last=(4, 4), star=(3, 5), maxw=320, label="Menace réelle et menace fantôme"), "Rose peut gagner en (4,6), voisine du dernier cube. La case (4,2) compléterait aussi la ligne, mais elle est hors frontière.")),
        rule(9, titles[8], p("Plus une case est centrale, plus elle appartient à des alignements possibles. Un cube au centre participe à bien plus de lignes de quatre qu’un cube dans un coin.")),
        rule(10, titles[9], p("La partie s’arrête dès qu’un joueur aligne quatre cubes. Si plus personne ne peut aligner quatre cubes, la partie est nulle.")),
    ]
    body = f'''<article style="max-width: 760px">
{back("Apprendre", "Apprendre.dc.html")}
{kicker("Apprendre", mt=8)}
{h1("RÈGLES DU JEU")}
{para("Comprendre le 4mation en quelques minutes, avec des schémas.", color=MUT)}
<nav aria-label="Sommaire des règles" style="margin-top: 24px; padding: 16px 20px; border: 1px solid {LINE}; border-radius: 10px; display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr)); column-gap: 32px">
{toc}
</nav>
{"".join(secs)}
<div style="margin-top: 40px; padding-top: 24px; border-top: 1px solid {LINE}; display: flex; flex-wrap: wrap; gap: 10px">
{btn("Jouer une partie", href="Jouer.dc.html")}{btn("Voir les leçons", "secondary", href="Lecons.dc.html")}
</div>
</article>'''
    html = page("Regles", "règles du jeu", "Apprendre", body, 3560)
    preview("Regles", html)


LESSONS = [
    ("débutant", "Les règles du 4mation", 3), ("débutant", "La règle du dernier coup", 4),
    ("intermédiaire", "Ouvertures : ce que dit le moteur", 8), ("intermédiaire", "Menaces et blocages", 6),
    ("intermédiaire", "La leçon n°1 : les menaces fantômes", 6), ("intermédiaire", "Fenêtres de 4", 7),
    ("intermédiaire", "Principes d’ouverture", 6), ("avancé", "Menaces doubles", 8),
    ("avancé", "Mobilité et frontière", 7), ("expert", "Finales parfaites", 9), ("tous", "Lire le coach", 5),
]


def lecons():
    minis = [place(GAME[:k]) for k in (1, 3, 2, 6, 6, 5, 2, 7, 4, 8, 8)]
    items = []
    for i, (lvl, title, mins) in enumerate(LESSONS):
        b = minis[i]
        lm = GAME[[1, 3, 2, 6, 6, 5, 2, 7, 4, 8, 8][i] - 1]
        mini = board(b, last=(lm[0] - 1, lm[1] - 1), maxw=96, small=True, label="Schéma de la leçon")
        items.append(f'''<a href="Lecon.dc.html" style="display: flex; gap: 18px; align-items: center; padding: 16px 18px; border: 1px solid {LINE}; border-radius: 10px; color: {TX}; text-decoration: none">
<div style="flex: 0 0 96px">{mini}</div>
<div style="min-width: 0"><span style="display: block; font-size: 13px; font-weight: 500; letter-spacing: 1.5px; text-transform: uppercase; color: {MUT}">{lvl}</span><span style="display: block; margin-top: 4px; font-size: 19px; font-weight: 600; line-height: 1.3">{title}</span><span style="display: block; margin-top: 6px; font-family: {MONO}; font-size: 13px; color: {DIM}">~{mins} min</span></div>
</a>''')
    body = f'''{back("Apprendre", "Apprendre.dc.html")}
{kicker("Apprendre", mt=8)}
{h1("LEÇONS")}
{para("Principes fondamentaux du 4mation, du débutant à l’expert.", color=MUT)}
<div style="margin-top: 28px; display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 14px">
{chr(10).join(items)}
</div>'''
    html = page("Lecons", "leçons", "Apprendre", body, 900)
    preview("Lecons", html)


def lecon():
    first = empty(); first[3][3] = 1
    mid = place(GAME[:3])
    p = lambda t: para(t, mt=12, maxw=680)
    sub = lambda t: f'<h2 style="margin: 32px 0 0; font-size: 22px; font-weight: 600">{t}</h2>'
    body = f'''<article style="max-width: 760px">
{back("Leçons", "Lecons.dc.html")}
{kicker("Débutant · environ 4 min", mt=8)}
{h1("LA RÈGLE DU DERNIER COUP")}
{sub("Le dernier cube commande")}
{p("Au 4mation, on ne joue pas où l’on veut. Chaque cube doit toucher le dernier cube posé, par un côté ou par un coin. C’est ce qui rend le jeu si différent d’un simple alignement.")}
{figure(board(first, last=(3, 3), play=neighbors(first, 4, 4), play_color=BLEU, maxw=340, label="Huit cases jouables autour du premier cube"), "Après (4,4), Bleu n’a que 8 réponses possibles.")}
{sub("Vous choisissez où l’adversaire jouera")}
{p("Chaque coup dessine la frontière du coup suivant. En posant votre cube, vous décidez donc aussi de la zone où l’adversaire devra répondre. Un bon coup construit votre ligne et éloigne l’adversaire de la sienne.")}
{figure(board(mid, last=(3, 2), play=neighbors(mid, 4, 3), play_color=BLEU, maxw=340, label="Frontière après trois coups"), "Rose a joué (4,3) : Bleu doit rester autour de ce cube.")}
{sub("À retenir")}
<ul style="margin: 12px 0 0; padding-left: 22px; font-size: 16px; line-height: 1.6; color: {TX2}; max-width: 680px">
<li>Seul le dernier cube compte pour savoir où jouer.</li>
<li>Près d’un bord ou d’un coin, la frontière rétrécit : l’adversaire a moins de choix.</li>
<li>Avant de poser un cube, regardez les cases que vous offrez en réponse.</li>
</ul>
<div style="margin-top: 40px; padding-top: 24px; border-top: 1px solid {LINE}; display: flex; flex-wrap: wrap; gap: 10px; justify-content: space-between">
{btn("← Les règles du 4mation", "secondary", href="Lecon.dc.html")}
{btn("Leçon suivante : Ouvertures →", href="Lecon.dc.html")}
</div>
</article>'''
    html = page("Lecon", "leçon", "Apprendre", body, 1760)
    preview("Lecon", html)


def strip(a_label, a_col, b_label, b_col):
    return f'''<div style="display: flex; align-items: center; justify-content: space-between; min-height: 40px; font-size: 15px">
<span style="display: flex; align-items: center; gap: 10px; color: {MUT}"><span style="width: 14px; height: 14px; border-radius: 3px; background: {a_col}"></span>{a_label}</span>
<span style="display: flex; align-items: center; gap: 10px; font-weight: 600">{b_label}<span style="width: 14px; height: 14px; border-radius: 3px; background: {b_col}"></span></span>
</div>'''


def status(t, sub=None, color=TX):
    s = f'<p aria-live="polite" style="margin: 16px 0 0; font-size: 18px; font-weight: 600; color: {color}">{t}</p>'
    if sub:
        s += f'<p style="margin: 2px 0 0; font-size: 14px; color: {DIM}">{sub}</p>'
    return s


def pick_list(rows):
    """rows : (texte, sous-texte, sélectionné, réussi)."""
    out = []
    for t, sub, on, done in rows:
        bg = f"background: {PANEL}; box-shadow: inset 2px 0 0 {ROSE}; " if on else ""
        mark = f'<span aria-label="réussi" style="color: {OK}; font-weight: 600">✓</span>' if done else '<span></span>'
        subl = f'<span style="display: block; font-size: 13px; color: {DIM}">{sub}</span>' if sub else ''
        out.append(f'<li><a href="#" style="display: flex; justify-content: space-between; align-items: center; gap: 12px; min-height: 44px; padding: 4px 12px; border-radius: 6px; {bg}color: {TX if on else TX2}; font-size: 15px; text-decoration: none"><span>{t}{subl}</span>{mark}</a></li>')
    return f'<ul style="margin: 10px 0 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 2px">{"".join(out)}</ul>'


def puzzles():
    P = place([(4, 3), (3, 3), (4, 4), (3, 4), (4, 5), (5, 5)])
    left = f'''{strip("Cerveau", BLEU, "Vous", ROSE)}
<div style="margin-top: 10px">{board(P, last=(4, 4), play=neighbors(P, 5, 5), play_color=ROSE, label="Position du puzzle")}</div>
{status("À vous : trouvez le coup gagnant", "Facile #1 · gain en 3 coups")}'''
    pill = lambda t, on: (f'<button type="button" aria-pressed="{"true" if on else "false"}" style="min-height: 44px; padding: 0 14px; border-radius: 6px; font: inherit; font-size: 15px; cursor: pointer; '
                          + (f'border: 1px solid {TX}; background: {TX}; color: {BG}; font-weight: 600' if on else f'border: 1px solid {NEUT}; background: transparent; color: {TX}; font-weight: 500') + f'">{t}</button>')
    right = f'''{back("Apprendre", "Apprendre.dc.html")}
{kicker("Apprendre", mt=4)}
{h1("PUZZLES")}
{para("Des positions à gain forcé. Jouez tous vos coups parfaitement : le cerveau répond entre chaque coup.", size=15, color=MUT)}
{section(f"""{h2("Difficulté")}
<div style="margin-top: 12px; display: flex; flex-wrap: wrap; gap: 8px">{pill("Facile (3 coups)", True)}{pill("Intermédiaire (5 coups)", False)}{pill("Difficile (8 coups)", False)}</div>""", mt=20)}
{section(f"""{h2("Sélection")}
{pick_list([("Facile #1", None, True, False), ("Facile #2", None, False, True), ("Facile #3", None, False, True), ("Facile #4", None, False, False), ("Facile #5", None, False, False)])}""", mt=20)}
{section(f"""{h2("Indice")}
{para("Une de vos lignes de trois peut être complétée sur une case qui touche le dernier cube.", size=15, color=TX2)}""", mt=20)}
<div style="margin-top: 22px; display: flex; flex-wrap: wrap; gap: 10px">{btn("Recommencer")}{btn("Puzzle suivant", "secondary")}</div>'''
    html = page("Puzzles", "puzzles", "Apprendre", two_cols(left, right, side=400), 900)
    preview("Puzzles", html)


def mes_erreurs():
    left = f'''{strip("Cerveau · Difficile", BLEU, "Vous", ROSE)}
<div style="margin-top: 10px">{board(G8, last=(4, 2), play=LEGAL8, play_color=ROSE, wrong=(5, 3), star=(5, 1), label="Position de votre partie")}</div>
{status("Ce n’est pas le bon coup", "Vous aviez joué (6,4) dans la partie.", color=BAD)}
<div style="margin-top: 16px; padding: 16px 18px; border: 1px solid {OK}; border-radius: 10px">
<p style="margin: 0; font-size: 14px; font-weight: 500; letter-spacing: 1.5px; text-transform: uppercase; color: {OK}">La solution · ★ (6,2)</p>
<ul style="margin: 8px 0 0; padding-left: 20px; font-size: 15px; line-height: 1.55; color: {TX2}">
<li>Bloque la diagonale de Bleu (5,3)–(4,4) avant qu’elle ne devienne une menace.</li>
<li>Oblige Bleu à répondre dans le coin, loin de ses cubes.</li>
</ul>
</div>
<div style="margin-top: 16px; display: flex; flex-wrap: wrap; gap: 10px">{btn("Réessayer")}{btn("Voir la solution", "secondary")}{btn("Puzzle suivant", "secondary")}</div>'''
    right = f'''{back("Apprendre", "Apprendre.dc.html")}
{kicker("Apprendre", mt=4)}
{h1("MES ERREURS")}
{para("Les positions de vos dernières parties où un coup nettement meilleur existait. Trouvez-le !", size=15, color=MUT)}
{section(f"""{h2("Dans votre partie")}
<ul style="margin: 10px 0 0; padding-left: 20px; font-size: 15px; line-height: 1.6; color: {TX2}">
<li>Coup 9, vous jouiez Rose.</li>
<li>Votre coup vous a coûté 11 points de chances (estimé).</li>
</ul>""", mt=20)}
{section(f"""{h2("Vos erreurs à rejouer")}
{pick_list([("Coup 9", "Contre Difficile, le 14/12/2026", True, False), ("Coup 14", "Contre Difficile, le 14/12/2026", False, True), ("Coup 6", "Contre Intermédiaire, le 13/12/2026", False, True), ("Coup 11", "Contre Hardcore, le 12/12/2026", False, False)])}
<p style="margin: 12px 0 0; font-size: 13px; color: {DIM}">Tirées de vos 10 dernières parties. Sans compte, seules les parties jouées sur cet appareil sont utilisées.</p>""", mt=20)}'''
    html = page("MesErreurs", "mes erreurs", "Apprendre", two_cols(left, right, side=400), 1000)
    preview("MesErreurs", html)


CURVE = [(50, 22), (51, 22), (49, 23), (53, 21), (52, 22), (55, 21), (54, 21), (46, 22), (52, 20)]


def moves_list(rows):
    """rows : (n, camp 1/2, qui, case, verdict, couleur, sélectionné)."""
    out = []
    for n, p, who, pos, verdict, col, on in rows:
        bg = f"background: {PANEL}; " if on else ""
        v = tag(verdict, col) if verdict else '<span></span>'
        out.append(f'<li style="display: grid; grid-template-columns: 34px 20px 72px 64px 1fr; align-items: center; min-height: 36px; padding: 0 10px; border-radius: 6px; {bg}font-size: 14px"><span style="font-family: {MONO}; color: {DIM}">{n}</span><span style="width: 12px; height: 12px; border-radius: 3px; background: {ROSE if p == 1 else BLEU}"></span><span>{who}</span><span style="font-family: {MONO}">{pos}</span>{v}</li>')
    return f'<ol style="margin: 10px 0 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 2px">{"".join(out)}</ol>'


def entraineur():
    pct = {LEGAL8[0]: ("41", TX), LEGAL8[1]: ("63", OK), LEGAL8[2]: ("47", TX), LEGAL8[3]: ("38", TX)}
    left = f'''{strip("Coach", BLEU, "Vous", ROSE)}
<div style="margin-top: 10px">{board(G8, last=(4, 2), play=LEGAL8, play_color=ROSE, pct=pct, star=LEGAL8[1], label="Plateau avec le pourcentage de victoire de chaque case jouable")}</div>
{status("À vous de jouer", "Le chiffre de chaque case est votre chance de gagner si vous y jouez.")}
<div style="margin-top: 18px">{bar3(52, 20, 28, "Vous", "Coach", title="Probabilité de victoire")}</div>
<div style="margin-top: 18px; padding: 16px 18px; border: 1px solid {OK}; border-radius: 10px">
<p style="margin: 0; font-size: 14px; font-weight: 500; letter-spacing: 1.5px; text-transform: uppercase; color: {OK}">Coup conseillé · ★ (6,2)</p>
<ul style="margin: 8px 0 0; padding-left: 20px; font-size: 15px; line-height: 1.55; color: {TX2}">
<li>Bloque la diagonale de Bleu (5,3)–(4,4).</li>
<li>Oblige le coach à répondre dans le coin, loin de ses cubes.</li>
</ul>
</div>
<div style="margin-top: 20px">{h2("Chances au fil des coups")}
<div style="margin-top: 10px">{curve(CURVE[:9], errors=[(7, WARN)])}</div>
<div style="margin-top: 8px; display: flex; flex-wrap: wrap; gap: 6px 18px">{tag("Vous", ROSE)}{tag("Nul", "#8E88C8")}{tag("Coach", BLEU)}{tag("Imprécision", WARN)}</div>
{navigator("coup 8 / 8")}
</div>'''
    rows = [(i + 1, 1 if i % 2 == 0 else 2, "Vous" if i % 2 == 0 else "Coach", f"({l},{c})", v, col, i == 7)
            for i, ((l, c), (v, col)) in enumerate(zip(GAME[:8], [("Meilleur coup", OK), (None, None), ("Bon coup", MUT), (None, None), ("Excellent", OK), (None, None), ("Imprécision", WARN), (None, None)]))]
    right = f'''{back("Apprendre", "Apprendre.dc.html")}
{kicker("Apprendre", mt=4)}
{h1("ENTRAÎNEUR")}
{para("Jouez contre le coach avec les chances de victoire affichées sur chaque case jouable.", size=15, color=MUT)}
{section(f"""{h2("Lire le plateau")}
<ul style="margin: 10px 0 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 8px; font-size: 15px; color: {TX2}">
<li><span style="font-family: {MONO}; color: {OK}">★ 63</span> : meilleur coup conseillé</li>
<li><span style="font-family: {MONO}; color: {TX}">47</span> : estimation du cerveau, en %</li>
<li><span style="display: inline-block; width: 26px; height: 8px; border-radius: 3px; box-shadow: 0 0 0 2px {OK}; vertical-align: middle; margin-right: 6px"></span>contour vert : résultat prouvé</li>
</ul>""", mt=20)}
{section(f"""{h2("Coups")}
{moves_list(rows)}""", mt=20)}
<div style="margin-top: 22px; display: flex; flex-wrap: wrap; gap: 10px">{btn("Nouvelle partie")}{btn("Annuler", "secondary")}</div>'''
    html = page("Entraineur", "entraîneur", "Apprendre", two_cols(left, right, side=400), 1280)
    preview("Entraineur", html)


def ouvertures():
    first = empty(); first[3][3] = 1
    vals = {(2, 2): "33", (2, 3): "29", (2, 4): "33", (3, 2): "29", (3, 4): "29", (4, 2): "33", (4, 3): "29", (4, 4): "33"}
    mark = {k: (v, OK if v == "33" else TX) for k, v in vals.items()}
    left = f'''{strip("Bleu", BLEU, "Rose", ROSE)}
<div style="margin-top: 10px">{board(first, last=(3, 3), play=list(vals.keys()), play_color=BLEU, mark=mark, label="Plateau avec le taux de victoire de chaque réponse")}</div>
{status("Coup 1 · à Bleu de jouer", "Chaque case affiche le taux de victoire de Bleu s’il y répond.")}
<div style="margin-top: 18px">{bar3(47, 22, 31, title="Position dans le livre")}</div>'''
    conts = "".join(f'<li><a href="#" style="display: flex; justify-content: space-between; align-items: center; min-height: 44px; padding: 0 12px; border-radius: 6px; background: {PANEL}; color: {TX}; text-decoration: none"><span style="font-family: {MONO}; font-size: 15px">{pos}</span><span style="font-family: {MONO}; font-size: 13px; color: {MUT}">{pc} % · livre</span></a></li>'
                    for pos, pc in [("(3,3)", 33), ("(3,5)", 33), ("(5,3)", 33), ("(5,5)", 33), ("(3,4)", 29), ("(4,3)", 29)])
    right = f'''{back("Apprendre", "Apprendre.dc.html")}
{kicker("Apprendre", mt=4)}
{h1("OUVERTURES")}
{para("Jouez des coups pour explorer le livre : chaque case affiche son taux de victoire.", size=15, color=MUT)}
<div style="margin-top: 20px; display: flex; flex-wrap: wrap; gap: 10px">{btn("Retour", "secondary")}{btn("Réinitialiser", "secondary")}</div>
{section(f"""{h2("Continuations")}
<ul style="margin: 10px 0 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 6px">{conts}</ul>
<p style="margin: 12px 0 0; font-size: 13px; color: {DIM}">Taux tirés du livre d’ouvertures du cerveau.</p>""", mt=20)}'''
    html = page("Ouvertures", "ouvertures", "Apprendre", two_cols(left, right, side=400), 920)
    preview("Ouvertures", html)


if __name__ == "__main__":
    regles(); lecons(); lecon(); puzzles(); mes_erreurs(); entraineur(); ouvertures()
