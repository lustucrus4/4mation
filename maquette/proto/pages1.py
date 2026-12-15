# -*- coding: utf-8 -*-
from lib import *
from jouer import tabs

# Partie d'exemple (règle du dernier cube respectée), rose commence.
GAME = [(4, 2), (3, 3), (4, 3), (4, 4), (3, 4), (4, 5), (5, 4), (5, 3), (6, 4)]


def accueil():
    B = [[0, 0, 0, 0, 1], [0, 2, 0, 1, 0], [0, 2, 1, 2, 0], [0, 1, 1, 2, 0], [0, 0, 0, 0, 0]]
    cells = []
    for r in range(5):
        for c in range(5):
            v = B[r][c]; parts = ""
            if v == 1:
                parts += '<span style="position: absolute; inset: 7%; border-radius: 16%; background: linear-gradient(150deg, #FFA6D0 0%, #FF3D9A 42%, #D81B7A 100%); box-shadow: inset 0 2px 1px rgba(255,255,255,.65), inset 0 -5px 8px rgba(120,0,70,.45), 0 0 26px rgba(255,61,154,.5), 0 4px 0 #8E0F52"></span>'
            if v == 2:
                parts += '<span style="position: absolute; inset: 7%; border-radius: 16%; background: linear-gradient(150deg, #CFF3FF 0%, #46C6FF 42%, #1593D6 100%); box-shadow: inset 0 2px 1px rgba(255,255,255,.75), inset 0 -5px 8px rgba(0,60,110,.45), 0 0 26px rgba(70,198,255,.45), 0 4px 0 #0B5F8F"></span>'
            if v == 1 and r + c == 4:
                parts += '<span style="position: absolute; inset: 1%; border-radius: 18%; box-shadow: 0 0 0 3px #FFFFFF, 0 0 30px rgba(255,61,154,.9)"></span>'
            cells.append(f'<div style="position: relative; aspect-ratio: 1; border-radius: 9px; background: #0D0B1F; box-shadow: inset 0 0 0 1px #24214C, inset 0 3px 8px rgba(0,0,0,.7)">{parts}</div>')
    hero_board = ('<div role="img" aria-label="Plateau : quatre cubes roses alignés en diagonale" style="flex: 0 1 440px; min-width: 240px; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 6px; padding: 14px; box-sizing: border-box; background: #06050F; border-radius: 16px; box-shadow: inset 0 0 0 1px #2A2658">'
                  + "".join(cells) + '</div>')

    def rub(n, title, desc, href, first=False):
        bl = "" if first else f"border-left: 1px solid {LINE}; "
        pad = "24px 28px 24px 0" if first else "24px 28px"
        return f'''<a href="{href}" style="flex: 1 1 260px; display: flex; flex-direction: column; gap: 6px; padding: {pad}; {bl}color: {TX}; text-decoration: none">
<span style="font-family: {MONO}; font-size: 13px; color: #FF7DBB">{n}</span>
<span style="font-size: 24px; font-weight: 600">{title}</span>
<span style="font-size: 16px; line-height: 1.45; color: {MUT}">{desc}</span>
</a>'''

    body = f'''<section style="display: flex; flex-wrap: wrap; align-items: center; gap: 40px 64px; padding: 20px 0 44px">
<div style="flex: 1 1 420px; min-width: 0">
{kicker("Deux joueurs · plateau 7×7")}
<h1 style="margin: 16px 0 0; font-family: {DISP}; font-weight: 400; font-size: clamp(26px, 2.6vw + 9px, 42px); line-height: 1.25; letter-spacing: 1px">ALIGNEZ QUATRE CUBES</h1>
<p style="margin: 20px 0 0; font-size: 19px; line-height: 1.5; color: {TX2}; max-width: 520px">Une seule contrainte : chaque cube doit toucher le dernier cube posé. Simple à apprendre, et bien plus retors qu’il n’y paraît.</p>
<div style="margin-top: 32px; display: flex; flex-wrap: wrap; gap: 12px">
<a href="Jouer.dc.html" style="display: inline-flex; align-items: center; min-height: 52px; padding: 0 30px; border-radius: 6px; background: {TX}; color: {BG}; font-size: 17px; font-weight: 600; text-decoration: none">Jouer maintenant</a>
<a href="Regles.dc.html" style="display: inline-flex; align-items: center; min-height: 52px; padding: 0 26px; border: 1px solid {NEUT}; border-radius: 6px; color: {TX}; font-size: 17px; font-weight: 500; text-decoration: none">Apprendre les règles</a>
</div>
</div>
{hero_board}
</section>
<section aria-label="Rubriques" style="display: flex; flex-wrap: wrap; border-top: 1px solid {LINE}">
{rub("01", "Jouer", "Contre le cerveau, du niveau Facile au niveau Extrême, contre un ami ou en ligne.", "Jouer.dc.html", True)}
{rub("02", "Apprendre", "Les règles en schémas, des puzzles, les ouvertures et un entraîneur qui commente vos coups.", "Apprendre.dc.html")}
{rub("03", "Analyser", "Rejouez vos parties coup par coup : chances de chaque camp, erreurs et meilleur coup.", "Analyser.dc.html")}
</section>'''
    html = page("Accueil", "page d'accueil", None, body, 860)
    preview("Accueil", html)


def en_ligne():
    left = f'''<div style="display: flex; align-items: center; justify-content: space-between; min-height: 40px; font-size: 15px">
<span style="display: flex; align-items: center; gap: 10px; color: {MUT}"><span style="width: 14px; height: 14px; border-radius: 3px; background: {NEUT}"></span>Adversaire à trouver</span>
<span style="display: flex; align-items: center; gap: 10px; font-weight: 600">Paul<span style="width: 14px; height: 14px; border-radius: 3px; background: {NEUT}"></span></span>
</div>
<div style="margin-top: 10px">{board(empty(), label="Plateau vide")}</div>
<p aria-live="polite" style="margin: 16px 0 0; font-size: 18px; font-weight: 600">Recherchez une partie pour commencer</p>
<p style="margin: 2px 0 0; font-size: 14px; color: {DIM}">Votre couleur s’affiche au début de la partie.</p>'''

    right = f'''{kicker("En ligne")}
{h1("JOUER EN LIGNE")}
<div style="margin-top: 20px; display: flex; align-items: baseline; justify-content: space-between; padding: 16px 18px; background: {PANEL}; border-radius: 8px">
<span style="font-size: 15px; color: {MUT}">Votre Elo en ligne</span>
<span style="font-family: {MONO}; font-size: 26px; font-weight: 500">1480</span>
</div>
{section(f"""{h2("Matchmaking")}
{para("Affrontez un joueur de votre niveau. La partie compte pour votre Elo en ligne.", size=15, color=MUT)}
<div style="margin-top: 14px; display: flex; flex-wrap: wrap; gap: 10px">{btn("Rechercher une partie")}</div>""")}
{section(f"""{h2("Partie privée")}
{para("Créez une salle et partagez le code avec un ami (autre navigateur ou appareil).", size=15, color=MUT)}
<div style="margin-top: 14px; display: flex; flex-wrap: wrap; gap: 10px">{btn("Créer une salle", "secondary")}</div>
<div style="margin-top: 14px; display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-end">
<div style="flex: 1 1 160px"><label for="code" style="display: block; margin-bottom: 6px; font-size: 14px; color: {MUT}">Code de la salle d’un ami</label>
<input id="code" type="text" placeholder="ABCD" style="width: 100%; min-height: 46px; box-sizing: border-box; padding: 0 14px; border: 1px solid {NEUT}; border-radius: 6px; background: {TRAY}; color: {TX}; font-family: {MONO}; font-size: 16px; letter-spacing: 2px"></div>
{btn("Rejoindre", "secondary")}
</div>""")}
{section(f"""{h2("Sans compte")}
{para("En invité, vous jouez sous un pseudo et vos résultats ne sont pas enregistrés.", size=15, color=MUT)}""")}'''
    body = tabs("ligne") + two_cols(left, right, side=400)
    html = page("EnLigne", "jouer en ligne", "Jouer", body, 900)
    preview("EnLigne", html)


def apprendre():
    G = place(GAME[:8])
    win = [[0] * 7 for _ in range(7)]
    for (l, c) in [(3, 2), (4, 3), (5, 4), (6, 5)]:
        win[l - 1][c - 1] = 1
    for (l, c) in [(3, 3), (4, 4), (5, 3)]:
        win[l - 1][c - 1] = 2
    heat = {}
    for r in range(7):
        for c in range(7):
            d = max(abs(r - 3), abs(c - 3))
            heat[(r, c)] = ("", TX)
    first = empty(); first[3][3] = 1
    threat = place([(4, 3), (3, 3), (4, 4), (3, 4), (4, 5), (5, 5)])
    tiles = [
        ("Règles", "Les règles expliquées pas à pas, avec des schémas.", "Regles.dc.html",
         board(win, win=[(2, 1), (3, 2), (4, 3), (5, 4)], maxw=132, small=True, label="Alignement de quatre cubes")),
        ("Ouvertures", "Explorez l’arbre des ouvertures et leurs taux de victoire.", "Ouvertures.dc.html",
         board(first, play=neighbors(first, 4, 4), play_color=BLEU, maxw=132, small=True, label="Premier coup au centre")),
        ("Puzzles", "Des positions à gain forcé : trouvez la suite gagnante.", "Puzzles.dc.html",
         board(threat, star=(3, 5), maxw=132, small=True, label="Position de puzzle")),
        ("Mes erreurs", "Rejouez les positions où vous vous êtes trompé : trouvez le bon coup.", "MesErreurs.dc.html",
         board(G, wrong=(5, 3), star=(5, 1), maxw=132, small=True, label="Erreur à corriger")),
        ("Entraîneur", "Jouez avec des indices et le % de victoire sur chaque case.", "Entraineur.dc.html",
         board(G, last=(4, 2), play=neighbors(G, 5, 3), play_color=ROSE, maxw=132, small=True, label="Partie guidée")),
        ("Leçons", "Les principes du jeu, du débutant à l’expert.", "Lecons.dc.html",
         board(place(GAME[:3]), last=(3, 2), play=neighbors(place(GAME[:3]), 4, 3), play_color=BLEU, maxw=132, small=True, label="Schéma de leçon")),
    ]
    items = []
    for title, desc, href, mini in tiles:
        items.append(f'''<a href="{href}" style="display: flex; gap: 20px; align-items: center; padding: 20px; border: 1px solid {LINE}; border-radius: 10px; color: {TX}; text-decoration: none">
<div style="flex: 0 0 132px">{mini}</div>
<div style="min-width: 0"><span style="display: block; font-size: 22px; font-weight: 600">{title}</span><span style="display: block; margin-top: 6px; font-size: 15px; line-height: 1.45; color: {MUT}">{desc}</span></div>
</a>''')
    body = f'''{kicker("Apprendre")}
{h1("PROGRESSER")}
{para("Règles illustrées, ouvertures, puzzles, entraînement guidé et leçons.", color=MUT)}
<div style="margin-top: 28px; display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 16px">
{chr(10).join(items)}
</div>'''
    html = page("Apprendre", "apprendre", "Apprendre", body, 760)
    preview("Apprendre", html)


def introuvable():
    body = f'''<div style="padding: 80px 0; max-width: 560px">
{kicker("Erreur 404")}
{h1("PAGE INTROUVABLE")}
{para("Cette page n’existe pas ou a été déplacée.", color=MUT)}
<div style="margin-top: 28px; display: flex; flex-wrap: wrap; gap: 10px">{btn("Retour à l’accueil", href="Accueil.dc.html")}{btn("Jouer", "secondary", href="Jouer.dc.html")}</div>
</div>'''
    html = page("Introuvable", "page introuvable", None, body, 560)
    preview("Introuvable", html)


if __name__ == "__main__":
    accueil(); en_ligne(); apprendre(); introuvable()
