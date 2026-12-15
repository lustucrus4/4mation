# -*- coding: utf-8 -*-
from lib import *
from pages1 import GAME
from pages2 import strip, status, moves_list

GAMES = [
    ("Victoire", OK, "Contre Difficile", ROSE, "23 coups · 14/12/2026", "+14 Elo", "1540 Elo"),
    ("Défaite", BAD, "Contre Hardcore", BLEU, "31 coups · 14/12/2026", "−9 Elo", "1526 Elo"),
    ("Victoire", OK, "En ligne contre Camille", BLEU, "19 coups · 13/12/2026", "+11 Elo", "1480 Elo en ligne"),
    ("Nul", MUT, "Contre Difficile", ROSE, "49 coups · 13/12/2026", "+1 Elo", "1535 Elo"),
    ("Victoire", OK, "Contre Intermédiaire", ROSE, "15 coups · 12/12/2026", "+6 Elo", "1534 Elo"),
    ("Défaite", BAD, "Contre Extrême", BLEU, "27 coups · 12/12/2026", "−4 Elo", "1528 Elo"),
]


def history(rows):
    out = []
    for res, col, opp, side, meta, delta, elo in rows:
        dcol = OK if delta.startswith("+") else BAD
        out.append(f'''<li style="border-top: 1px solid {LINE}"><a href="Revue.dc.html" style="display: flex; flex-wrap: wrap; align-items: center; gap: 6px 20px; min-height: 64px; padding: 8px 4px; color: {TX}; text-decoration: none">
<span style="flex: 0 0 92px; font-size: 17px; font-weight: 600; color: {col}">{res}</span>
<span style="flex: 1 1 260px; min-width: 0"><span style="display: flex; align-items: center; gap: 8px; font-size: 16px"><span aria-hidden="true" style="width: 12px; height: 12px; border-radius: 3px; background: {side}"></span>{opp}</span><span style="display: block; margin-top: 2px; font-family: {MONO}; font-size: 13px; color: {DIM}">{meta}</span></span>
<span style="text-align: right"><span style="display: block; font-family: {MONO}; font-size: 15px; color: {dcol}">{delta}</span><span style="display: block; font-family: {MONO}; font-size: 13px; color: {DIM}">{elo}</span></span>
<span aria-hidden="true" style="color: {MUT}">→</span>
</a></li>''')
    return f'<ul style="margin: 12px 0 0; padding: 0; list-style: none; border-bottom: 1px solid {LINE}">{"".join(out)}</ul>'


def analyser():
    body = f'''<div style="max-width: 900px">
{kicker("Analyser")}
{h1("VOS PARTIES")}
{para("L’historique de vos parties enregistrées, contre l’IA et en ligne. Ouvrez une partie pour sa revue détaillée : précision, verdict coup par coup, relecture.", color=MUT, maxw=680)}
<div style="margin-top: 28px">{h2("Parties enregistrées")}
<p style="margin: 6px 0 0; font-size: 14px; color: {DIM}">Le carré indique la couleur que vous jouiez.</p>
{history(GAMES)}</div>
<div style="margin-top: 24px; display: flex; flex-wrap: wrap; gap: 10px">{btn("Jouer une partie", href="Jouer.dc.html")}{btn("Rejouer mes erreurs", "secondary", href="MesErreurs.dc.html")}</div>
</div>'''
    html = page("Analyser", "vos parties", "Analyser", body, 820)
    preview("Analyser", html)


CURVE23 = [(50, 22), (51, 22), (49, 23), (53, 21), (52, 22), (54, 21), (53, 21), (57, 20), (55, 20), (44, 22),
           (47, 22), (49, 21), (48, 22), (52, 21), (50, 21), (66, 16), (64, 16), (82, 8), (84, 7), (88, 5),
           (91, 4), (95, 2), (98, 1), (100, 0)]


def statbox(label, value, color=TX):
    return (f'<div style="padding: 12px 18px; border: 1px solid {LINE}; border-radius: 8px; min-width: 150px">'
            f'<p style="margin: 0; font-size: 13px; letter-spacing: 1px; text-transform: uppercase; color: {MUT}">{label}</p>'
            f'<p style="margin: 2px 0 0; font-family: {MONO}; font-size: 26px; font-weight: 500; color: {color}">{value}</p></div>')


def reason_card(title, color, lines):
    lis = "".join(f"<li>{t}</li>" for t in lines)
    return (f'<div style="flex: 1 1 240px; padding: 14px 16px; border: 1px solid {color}; border-radius: 10px">'
            f'<p style="margin: 0; font-size: 14px; font-weight: 500; letter-spacing: 1.5px; text-transform: uppercase; color: {color}">{title}</p>'
            f'<ul style="margin: 8px 0 0; padding-left: 20px; font-size: 15px; line-height: 1.5; color: {TX2}">{lis}</ul></div>')


def revue():
    G9 = place(GAME[:9])
    nav = navigator("coup 9 / 23")
    left = f'''{strip("Difficile", BLEU, "Vous", ROSE)}
<div style="margin-top: 10px">{board(G9, last=(5, 3), star=(5, 1), label="Position après le coup 9, meilleur coup marqué d’une étoile")}</div>
{nav}
<div style="margin-top: 16px; display: flex; flex-wrap: wrap; gap: 12px">
{reason_card("Votre coup · (6,4) · Erreur", ORA, ["Laisse à Bleu la diagonale (5,3)–(4,4).", "Vos chances passent de 55 % à 44 %."])}
{reason_card("Meilleur coup · ★ (6,2)", OK, ["Bloque la diagonale de Bleu.", "Oblige Bleu à répondre dans le coin."])}
</div>
<div style="margin-top: 20px">{bar3(44, 22, 34, "Vous", "Difficile", title="Chances dans cette position · estimé")}</div>
<div style="margin-top: 20px">{h2("Chances au fil des coups")}
<div style="margin-top: 10px">{curve(CURVE23, errors=[(9, ORA), (15, BAD)], proven_from=17, current=9)}</div>
<div style="margin-top: 8px; display: flex; flex-wrap: wrap; gap: 6px 18px">{tag("Vous", ROSE)}{tag("Nul", DIM)}{tag("Difficile", BLEU)}{tag("Erreur", ORA)}{tag("Gaffe", BAD)}{tag("Résultat prouvé", OK)}</div>
</div>'''
    verdicts = [("Meilleur coup", OK), ("Bon coup", MUT), ("Bon coup", MUT), ("Excellent", OK), ("Excellent", OK),
                ("Bon coup", MUT), ("Meilleur coup", OK), ("Imprécision", WARN), ("Erreur", ORA)]
    rows = [(i + 1, 1 if i % 2 == 0 else 2, "Vous" if i % 2 == 0 else "Difficile", f"({l},{c})", v, col, i == 8)
            for i, ((l, c), (v, col)) in enumerate(zip(GAME, verdicts))]
    more = [(10, 2, "Difficile", "(7,3)", "Bon coup", MUT, False), (11, 1, "Vous", "(6,2)", "Excellent", OK, False),
            (12, 2, "Difficile", "(5,2)", "Bon coup", MUT, False)]
    right = f'''{h2("Coups")}
{moves_list(rows + more)}
<p style="margin: 8px 0 0 10px; font-family: {MONO}; font-size: 13px; color: {DIM}">… 11 coups de plus</p>'''
    phase = lambda name, a, o: f'<tr><th scope="row" style="padding: 8px 0; text-align: left; font-weight: 400; color: {TX2}">{name}</th><td style="text-align: right; font-family: {MONO}">{a}</td><td style="text-align: right; font-family: {MONO}; color: {MUT}">{o}</td></tr>'
    key = lambda n, verdict, col, text: f'<li><a href="#" style="display: flex; gap: 12px; align-items: baseline; min-height: 44px; padding: 8px 12px; border: 1px solid {LINE}; border-radius: 8px; color: {TX2}; font-size: 15px; text-decoration: none"><span style="flex: 0 0 auto; font-family: {MONO}; font-size: 13px; color: {col}">Coup {n} · {verdict}</span><span>{text}</span></a></li>'
    bottom = f'''<div style="margin-top: 36px; padding-top: 24px; border-top: 1px solid {LINE}; display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr)); gap: 32px 48px">
<div>{h2("Précision par phase")}
<table style="margin-top: 10px; width: 100%; border-collapse: collapse; font-size: 15px">
<thead><tr style="font-size: 13px; color: {MUT}"><th scope="col" style="text-align: left; font-weight: 400; padding-bottom: 4px">Phase</th><th scope="col" style="text-align: right; font-weight: 400">Vous</th><th scope="col" style="text-align: right; font-weight: 400">Difficile</th></tr></thead>
<tbody>{phase("Ouverture", "94 %", "92 %")}{phase("Milieu de partie", "79 %", "88 %")}{phase("Finale", "97 %", "71 %")}</tbody>
</table></div>
<div>{h2("Résumé")}
{para("Bonne ouverture, puis une erreur au coup 9 qui rend l’avantage. Vous reprenez la main quand l’adversaire se trompe au coup 15, et la fin est jouée sans faute.", size=15)}
{para("L’adversaire a joué juste jusqu’au coup 15, où il manque le blocage.", size=15, color=MUT)}</div>
<div>{h2("Moments clés")}
<ul style="margin: 10px 0 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 8px">
{key(9, "Erreur", ORA, "(6,4) laisse une diagonale à Bleu.")}
{key(15, "Gaffe adverse", BAD, "Bleu ne bloque pas votre ligne.")}
{key(17, "Prouvé", OK, "Gain forcé à partir d’ici.")}
</ul></div>
</div>'''
    head = f'''<div style="display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: 16px 32px; margin-bottom: 24px">
<div>{back("Analyser", "Analyser.dc.html")}
{kicker("Contre Difficile · victoire · 14/12/2026", mt=4)}
{h1("REVUE DE PARTIE")}</div>
<div style="display: flex; flex-wrap: wrap; gap: 12px">{statbox("Précision · vous", "87 %")}{statbox("Précision · adversaire", "84 %", MUT)}</div>
</div>'''
    html = page("Revue", "revue de partie", "Analyser", head + two_cols(left, right, side=400) + bottom, 1560)
    preview("Revue", html)


def stat(label, value, strong=False):
    return (f'<div><p style="margin: 0; font-size: 13px; letter-spacing: 1px; text-transform: uppercase; color: {MUT}">{label}</p>'
            f'<p style="margin: 2px 0 0; font-family: {MONO}; font-size: {30 if strong else 24}px; font-weight: 500">{value}</p></div>')


def admin_tabs(active):
    def t(label, href, on):
        if on:
            return f'<a href="{href}" style="padding: 12px 4px; color: {TX}; font-weight: 600; text-decoration: none; box-shadow: inset 0 -2px 0 {ROSE}">{label}</a>'
        return f'<a href="{href}" style="padding: 12px 4px; font-weight: 500; text-decoration: none">{label}</a>'
    return (f'<nav aria-label="Pages d’administration" style="display: flex; flex-wrap: wrap; gap: 0 28px; margin-bottom: 24px; border-bottom: 1px solid {LINE}; font-size: 16px">'
            + t("Entraînement du cerveau", "Coulisses.dc.html", active == "cerveau")
            + t("Avancement du solveur", "Solveur.dc.html", active == "solveur") + '</nav>')


def admin_links():
    tile = lambda title, text, href: (f'<a href="{href}" style="flex: 1 1 260px; display: block; padding: 16px 18px; border: 1px solid {LINE2}; border-radius: 10px; color: {TX}; text-decoration: none">'
                                      f'<span style="display: block; font-size: 17px; font-weight: 600">{title}</span>'
                                      f'<span style="display: block; margin-top: 4px; font-size: 15px; color: {MUT}">{text}</span></a>')
    return (f'{h2("Administration")}'
            f'<p style="margin: 6px 0 0; font-size: 14px; color: {DIM}">Visible uniquement sur les comptes administrateurs.</p>'
            f'<div style="margin-top: 14px; display: flex; flex-wrap: wrap; gap: 12px">'
            + tile("Entraînement du cerveau", "Auto-jeu en cours, mesures contre les niveaux.", "Coulisses.dc.html")
            + tile("Avancement du solveur", "Positions résolues, vitesse, machines de calcul.", "Solveur.dc.html") + '</div>')


def profil(admin=False):
    who, mail = ("LUCIEN", "lucien@exemple.fr") if admin else ("PAUL", "paul@exemple.fr")
    grid = "margin-top: 14px; display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 18px 24px"
    body = f'''<div style="max-width: 900px">
<div style="display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: 16px">
<div>{kicker("Profil")}
{h1(who)}
<p style="margin: 6px 0 0; font-size: 15px; color: {MUT}">{mail}</p></div>
{btn("Se déconnecter", "secondary")}
</div>
{section(admin_links(), mt=28) if admin else ""}
{section(f"""{h2("Contre l’IA")}
<div style="{grid}">{stat("Elo", "1540", True)}{stat("Parties", "86")}{stat("Victoires", "50")}{stat("Défaites", "31")}{stat("Ratio victoires", "58 %")}</div>""", mt=28)}
{section(f"""{h2("En ligne")}
<div style="{grid}">{stat("Elo", "1480", True)}{stat("Parties", "24")}{stat("Victoires", "13")}{stat("Défaites", "11")}{stat("Ratio victoires", "54 %")}</div>""", mt=24)}
{section(f"""<div style="display: flex; justify-content: space-between; align-items: center">{h2("Dernières parties")}<a href="Analyser.dc.html" style="display: inline-flex; align-items: center; min-height: 44px; font-size: 15px">Tout voir →</a></div>
{history(GAMES[:4])}""", mt=24)}
</div>'''
    name = "ProfilAdmin" if admin else "Profil"
    html = page(name, "profil", "Profil", body, 900, admin=admin)
    preview(name, html)


def coulisses():
    grid = "margin-top: 14px; display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px"
    box = lambda label, value, col=TX: (f'<div style="padding: 14px 16px; border: 1px solid {LINE}; border-radius: 8px"><p style="margin: 0; font-size: 13px; letter-spacing: 1px; text-transform: uppercase; color: {MUT}">{label}</p>'
                                        f'<p style="margin: 4px 0 0; font-family: {MONO}; font-size: 22px; font-weight: 500; color: {col}">{value}</p></div>')
    row = lambda *v: "<tr>" + "".join(f'<td style="padding: 9px 12px 9px 0; border-top: 1px solid {LINE}; text-align: {"left" if i == 0 else "right"}">{x}</td>' for i, x in enumerate(v)) + "</tr>"
    th = lambda t, i: f'<th scope="col" style="padding: 0 12px 8px 0; text-align: {"left" if i == 0 else "right"}; font-weight: 400; font-size: 13px; color: {MUT}">{t}</th>'
    body = f'''{admin_tabs("cerveau")}
{kicker("Administration")}
{h1("ENTRAÎNEMENT DU CERVEAU")}
{para("Le cerveau apprend en jouant contre lui-même. Cette page suit l’entraînement en cours.", color=MUT)}
<div style="{grid}">
{box("Statut", "Actif", OK)}{box("Étape", "184 000")}{box("Parties jouées", "2 310 000")}{box("Débit", "412 part./s")}{box("Victoires en auto-jeu (J1)", "53 %")}
{box("Contre le niveau 3", "96 %", OK)}{box("Contre le niveau 5", "71 %")}{box("Cœurs", "16")}{box("Fin estimée", "3 h 40")}
</div>
{section(f"""{h2("Dernières mesures")}
<div style="overflow-x: auto"><table style="margin-top: 12px; width: 100%; min-width: 520px; border-collapse: collapse; font-family: {MONO}; font-size: 14px">
<thead><tr>{th("Étape", 0)}{th("Auto-jeu (J1)", 1)}{th("Contre niveau 3", 2)}{th("Contre niveau 5", 3)}{th("Parties/s", 4)}</tr></thead>
<tbody>{row("184 000", "53 %", "96 %", "71 %", "412")}{row("180 000", "52 %", "95 %", "69 %", "409")}{row("176 000", "54 %", "95 %", "66 %", "415")}{row("172 000", "53 %", "93 %", "64 %", "411")}{row("168 000", "55 %", "92 %", "61 %", "408")}</tbody>
</table></div>""", mt=28)}'''
    html = page("Coulisses", "entraînement du cerveau", "Admin", body, 760, admin=True)
    preview("Coulisses", html)


def solveur():
    grid = "margin-top: 14px; display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px"
    box = lambda label, value, col=TX: (f'<div style="padding: 14px 16px; border: 1px solid {LINE}; border-radius: 8px"><p style="margin: 0; font-size: 13px; letter-spacing: 1px; text-transform: uppercase; color: {MUT}">{label}</p>'
                                        f'<p style="margin: 4px 0 0; font-family: {MONO}; font-size: 22px; font-weight: 500; color: {col}">{value}</p></div>')
    recent = [
        ([(4, 4), (3, 3), (3, 4), (4, 3)], "Nul", DIM),
        ([(4, 4), (4, 5), (5, 5), (5, 4), (4, 3)], "Rose gagne en 9", ROSE),
        (GAME[:6], "Bleu gagne en 12", BLEU),
        ([(3, 4), (4, 4), (5, 5), (4, 5), (3, 5), (2, 4)], "Nul", DIM),
        (GAME[:8], "Rose gagne en 7", ROSE),
        ([(4, 4), (5, 3), (4, 2), (3, 3), (2, 4)], "Bleu gagne en 14", BLEU),
    ]
    minis = "".join(
        f'<li style="list-style: none">{board(place(m), last=(m[-1][0] - 1, m[-1][1] - 1), maxw=150, small=True, label="Position résolue")}'
        f'<p style="margin: 8px 0 0; font-family: {MONO}; font-size: 13px; color: {c}">{res}</p></li>' for m, res, c in recent)
    wrow = lambda name, n, last: (f'<li style="display: flex; flex-wrap: wrap; justify-content: space-between; gap: 4px 16px; padding: 10px 0; border-top: 1px solid {LINE}; font-family: {MONO}; font-size: 14px">'
                                  f'<span>{name}</span><span style="color: {MUT}">{n} positions · dernière prise à {last}</span></li>')
    body = f'''{admin_tabs("solveur")}
{kicker("Administration")}
{h1("AVANCEMENT DU SOLVEUR")}
{para("Résolution exhaustive, position par position, de la table des coups parfaits du plateau 7×7.", color=MUT)}
<div style="margin-top: 22px; max-width: 900px">
<div style="display: flex; justify-content: space-between; align-items: baseline; gap: 16px"><span style="font-family: {MONO}; font-size: 30px; font-weight: 500">62,4 %</span>{tag("En cours", OK)}</div>
<div role="progressbar" aria-label="Avancement du solveur" aria-valuemin="0" aria-valuemax="100" aria-valuenow="62" style="margin-top: 10px; height: 10px; border-radius: 5px; background: {PANEL}; box-shadow: inset 0 0 0 1px {LINE2}; overflow: hidden"><div style="width: 62.4%; height: 100%; background: {OK}"></div></div>
<p style="margin: 8px 0 0; font-family: {MONO}; font-size: 13px; color: {DIM}">Dernière mise à jour : 15/12/2026 à 20:42</p>
</div>
<div style="{grid}">
{box("Positions résolues", "18 720 000")}{box("Espace estimé", "30 000 000")}{box("Vitesse", "1 240 pos./s")}{box("Temps restant", "2 h 32")}{box("Durée écoulée", "4 h 11")}{box("Phase", "C")}
</div>
{section(f"""{h2("Machines de calcul")}
<div style="{grid}">{box("Positions en attente", "3 410")}{box("Positions en cours", "96")}{box("Machines actives", "3")}</div>
<ul style="margin: 16px 0 0; padding: 0; list-style: none; border-bottom: 1px solid {LINE}; max-width: 900px">{wrow("poste-1", 32, "20:41")}{wrow("serveur-a", 32, "20:42")}{wrow("serveur-b", 32, "20:42")}</ul>""", mt=28)}
{section(f"""{h2("Derniers coups calculés")}
<ul style="margin: 14px 0 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 20px">{minis}</ul>""", mt=28)}'''
    html = page("Solveur", "avancement du solveur", "Admin", body, 1200, admin=True)
    preview("Solveur", html)


if __name__ == "__main__":
    analyser(); revue(); profil(); profil(admin=True); coulisses(); solveur()
