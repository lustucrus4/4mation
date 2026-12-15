import sys; sys.path.insert(0,'.')
import lib, jouer, pages1, pages2, pages3
lib.preview_dyn('Jouer', jouer.build())
pages1.accueil(); pages1.en_ligne(); pages1.apprendre(); pages1.introuvable()
pages2.regles(); pages2.lecons(); pages2.lecon(); pages2.puzzles(); pages2.mes_erreurs(); pages2.entraineur(); pages2.ouvertures()
pages3.analyser(); pages3.revue(); pages3.profil(); pages3.profil(admin=True); pages3.coulisses(); pages3.solveur()
print('ok')

# Hauteurs mesurées à 1280 px de large, puis index du canevas.
import json, os, re
H = {"Accueil": 910, "Jouer": 1160, "EnLigne": 990, "Apprendre": 760, "Regles": 4150, "Lecons": 960, "Lecon": 1660,
     "Puzzles": 1030, "MesErreurs": 1100, "Entraineur": 1380, "Ouvertures": 1000, "Analyser": 990, "Revue": 1790,
     "Profil": 1030, "Introuvable": 560, "ProfilAdmin": 1230, "Coulisses": 950, "Solveur": 1230}
T = {"Accueil": "Accueil", "Jouer": "Jouer contre l'IA", "EnLigne": "Jouer en ligne", "Apprendre": "Apprendre",
     "Regles": "Règles", "Lecons": "Leçons", "Lecon": "Une leçon", "Puzzles": "Puzzles", "MesErreurs": "Mes erreurs",
     "Entraineur": "Entraîneur", "Ouvertures": "Ouvertures", "Analyser": "Analyser", "Revue": "Revue de partie",
     "Profil": "Profil", "Introuvable": "Page introuvable", "ProfilAdmin": "Profil d'un compte administrateur",
     "Coulisses": "Admin · entraînement du cerveau", "Solveur": "Admin · avancement du solveur"}
for n, h in H.items():
    p = os.path.join(lib.OUT, n + '.dc.html')
    s = open(p, encoding='utf-8').read()
    s2 = re.sub(r'"\$preview":\{"width":1280,"height":\d+\}', '"$preview":{"width":1280,"height":%d}' % h, s)
    assert s2.count('"height":%d' % h) == 1, n
    open(p, 'w', encoding='utf-8', newline='\n').write(s2)

rows = [(0, ["Accueil", "Jouer", "EnLigne"], "Accueil et Jouer"),
        (1540, ["Apprendre", "Regles", "Lecons", "Lecon", "Puzzles", "MesErreurs", "Entraineur", "Ouvertures"], "Apprendre"),
        (6070, ["Analyser", "Revue", "Profil", "Introuvable"], "Analyser, Profil et le reste"),
        (8240, ["ProfilAdmin", "Coulisses", "Solveur"], "Réservé aux comptes administrateurs (invisible pour les autres joueurs)")]
idx = json.loads('''{"v":3,"createdOnFiles":{"v":1,"at":"2026-12-15T19:05:00Z"},"title":"4mation — trois directions visuelles","launch":{"view":"canvas","page":"v2"},"pages":[{"id":"v2","name":"Fidèle au jeu"},{"id":"v1","name":"Première proposition (écartée)"}],"boards":{"Cubes.dc.html":{"x":0,"y":0,"w":1280,"h":860,"title":"1 · Jeu, cubes lumineux","page":"v2"},"Main.dc.html":{"x":0,"y":0,"w":1280,"h":860,"title":"A · Papier et encre","page":"v1"},"Atelier.dc.html":{"x":1360,"y":0,"w":1280,"h":860,"title":"B · Atelier","page":"v1"},"Nuit.dc.html":{"x":2720,"y":0,"w":1280,"h":860,"title":"C · Nuit sobre","page":"v1"},"Accueil.dc.html":{"x":1360,"y":0,"w":1280,"h":860,"title":"2 · Accueil","page":"v2"},"Mat.dc.html":{"x":2720,"y":0,"w":1280,"h":860,"title":"3 · Jeu, variante cubes mats","page":"v2"}},"order":["Main.dc.html","Atelier.dc.html","Nuit.dc.html","Cubes.dc.html","Accueil.dc.html","Mat.dc.html"],"notes":{"titre":{"x":0,"y":-260,"text":"4mation : trois directions pour l'écran de jeu","kind":"title1","maxW":4000,"page":"v1"},"titre2":{"x":0,"y":-260,"text":"4mation : dans l'univers du jeu d'origine","kind":"title1","maxW":4000,"page":"v2"}},"designSystems":[]}''')
idx["pages"] = [{"id": "site", "name": "Maquette du site"}] + idx["pages"]
idx["launch"] = {"view": "canvas", "page": "site"}
for y, names, title in rows:
    for i, n in enumerate(names):
        f = n + ".dc.html"
        idx["boards"][f] = {"x": i * 1360, "y": y, "w": 1280, "h": H[n], "title": T[n], "page": "site",
                            "expand": "fill", "is_interactive": True}
        if f not in idx["order"]:
            idx["order"].append(f)
    idx["notes"]["site-" + names[0]] = {"x": 0, "y": y - 260, "text": title, "kind": "title1",
                                        "maxW": len(names) * 1360 - 80, "page": "site"}
json.dump(idx, open(os.path.join(lib.OUT, 'canvas.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('index ok', len(idx["boards"]))
