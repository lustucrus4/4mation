# -*- coding: utf-8 -*-
"""Socle commun de la maquette cliquable 4mation (style cubes mats)."""
import os, re, json

OUT = os.path.join(os.path.dirname(__file__), '..', 'canvas', 'project')
PREV = os.path.join(os.path.dirname(__file__), '..', 'preview')

BG = "#120F2B"; PANEL = "#17143A"; LINE = "#2A2658"; LINE2 = "#2F2B66"; TRAY = "#0C0A1F"
ROSE = "#FF3D9A"; BLEU = "#46C6FF"; NEUT = "#4A4590"
TX = "#F4F2FF"; TX2 = "#D5D1F2"; MUT = "#B4AFE0"; DIM = "#8E88C8"
OK = "#5EE0A0"; WARN = "#FFC857"; ORA = "#FF9F43"; BAD = "#FF6B5E"
MONO = "'JetBrains Mono', monospace"
DISP = "'Michroma', sans-serif"

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
         '<link href="https://fonts.googleapis.com/css2?family=Michroma&amp;family=Saira:wght@400;500;600&amp;'
         'family=JetBrains+Mono:wght@400;500&amp;display=swap" rel="stylesheet">')

NAV = [("Jouer", "Jouer.dc.html"), ("Apprendre", "Apprendre.dc.html"), ("Analyser", "Analyser.dc.html")]
HOVER = "#221E52"


def account_menu(admin=False):
    """Menu du compte : le pseudo ouvre une liste (profil, raccourcis, administration, déconnexion)."""
    name = "Lucien" if admin else "Paul"
    prof = "ProfilAdmin.dc.html" if admin else "Profil.dc.html"
    row = f"display: flex; align-items: center; min-height: 44px; padding: 0 12px; border-radius: 6px; color: {TX}; font-size: 15px; font-weight: 400"
    item = lambda label, href: f'<a href="{href}" style="{row}; text-decoration: none">{label}</a>'
    sep = f'<div aria-hidden="true" style="height: 1px; margin: 6px 0; background: {LINE2}"></div>'
    adm = ""
    if admin:
        adm = (sep + f'<p style="margin: 0; padding: 8px 12px 2px; font-family: {MONO}; font-size: 12px; letter-spacing: 1px; color: {WARN}">ADMINISTRATION</p>'
               + item("Entraînement du cerveau", "Coulisses.dc.html") + item("Avancement du solveur", "Solveur.dc.html"))
    badge = (f'<span style="font-family: {MONO}; font-size: 13px; color: {WARN}">admin</span>' if admin
             else f'<span style="font-family: {MONO}; font-size: 13px; color: {MUT}">1540 Elo</span>')
    chevron = ('<svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true" style="flex: 0 0 auto">'
               '<path d="M2 4l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"></path></svg>')
    return f'''<details style="position: relative; margin-left: auto">
<summary style="display: flex; align-items: center; gap: 10px; min-height: 44px; box-sizing: border-box; padding: 0 12px 0 14px; border: 1px solid {NEUT}; border-radius: 6px; color: {TX}; font-size: 15px; font-weight: 500; list-style: none; cursor: pointer; user-select: none"><span>{name}</span>{badge}{chevron}</summary>
<div style="position: absolute; right: 0; top: calc(100% + 8px); z-index: 20; width: 264px; max-width: calc(100vw - 32px); box-sizing: border-box; padding: 6px; border: 1px solid {LINE2}; border-radius: 10px; background: {PANEL}; box-shadow: 0 16px 40px rgba(5, 4, 16, 0.6)">
<div style="padding: 8px 12px 10px"><p style="margin: 0; font-size: 16px; font-weight: 600">{name}</p>
<p style="margin: 6px 0 0; display: flex; justify-content: space-between; font-size: 14px; color: {MUT}"><span>Elo contre l’IA</span><span style="font-family: {MONO}; color: {TX2}">1540</span></p>
<p style="margin: 2px 0 0; display: flex; justify-content: space-between; font-size: 14px; color: {MUT}"><span>Elo en ligne</span><span style="font-family: {MONO}; color: {TX2}">1480</span></p></div>
{sep}
{item("Profil", prof)}{item("Mes parties", "Analyser.dc.html")}{item("Mes erreurs à rejouer", "MesErreurs.dc.html")}
{adm}
{sep}
<button type="button" style="{row}; width: 100%; border: 0; background: transparent; font-family: inherit; text-align: left; cursor: pointer">Se déconnecter</button>
</div>
</details>'''


def header(active=None, admin=False):
    """En-tête commun. admin=True : vue d'un compte administrateur (entrées en plus dans le menu du compte)."""
    links = []
    for label, href in NAV:
        if label == active:
            links.append(f'<a href="{href}" style="padding: 12px 12px; color: {TX}; text-decoration: none; '
                         f'box-shadow: inset 0 -2px 0 {TX}">{label}</a>')
        else:
            links.append(f'<a href="{href}" style="padding: 12px 12px; text-decoration: none">{label}</a>')
    return f'''<header style="border-bottom: 1px solid {LINE}">
<div style="max-width: 1280px; margin: 0 auto; box-sizing: border-box; padding: 8px clamp(16px, 3vw, 40px); display: flex; flex-wrap: wrap; align-items: center; gap: 4px 40px">
<a href="Accueil.dc.html" style="display: flex; align-items: center; gap: 12px; min-height: 44px; color: {TX}; text-decoration: none">
<span aria-hidden="true" style="display: grid; grid-template-columns: repeat(2, 11px); gap: 3px"><span style="height: 11px; border-radius: 3px; background: {ROSE}"></span><span style="height: 11px"></span><span style="height: 11px"></span><span style="height: 11px; border-radius: 3px; background: {BLEU}"></span></span>
<span style="font-family: {DISP}; font-size: 17px; letter-spacing: 2px">4MATION</span>
</a>
<nav aria-label="Navigation principale" style="display: flex; flex-wrap: wrap; gap: 8px; font-size: 16px; font-weight: 500">
{chr(10).join(links)}
</nav>
{account_menu(admin)}
</div>
</header>'''


def admin_band():
    """Bandeau affiché sous l'en-tête des pages réservées aux administrateurs."""
    return (f'<div style="border-bottom: 1px solid {LINE}; background: {PANEL}">'
            f'<p style="max-width: 1280px; margin: 0 auto; box-sizing: border-box; padding: 8px clamp(16px, 3vw, 40px); font-size: 14px; color: {MUT}">'
            f'<span style="margin-right: 10px; font-family: {MONO}; font-size: 13px; letter-spacing: 1px; color: {WARN}">ADMIN</span>'
            f'Page réservée aux comptes administrateurs. Les autres joueurs ne voient ni cette page ni ses liens.</p></div>')


def footer():
    return f'''<footer style="border-top: 1px solid {LINE}">
<div style="max-width: 1280px; margin: 0 auto; box-sizing: border-box; padding: 14px clamp(16px, 3vw, 40px); display: flex; flex-wrap: wrap; gap: 4px 28px; align-items: center; font-size: 14px; color: {MUT}">
<span>4mation · solveur exact 7×7</span>
<a href="Regles.dc.html" style="margin-left: auto; padding: 10px 0">Règles du jeu</a>
</div>
</footer>'''


def page(name, title, active, body, h, script=None, extra_css="", admin=False, band=None):
    """Écrit project/<name>.dc.html et l'aperçu statique."""
    script = script or "class Component extends DCLogic {\n  renderVals() { return {}; }\n}"
    props = json.dumps({"$preview": {"width": 1280, "height": h}}, separators=(',', ':'))
    html = f'''<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>4mation, {title}</title>
<script src="./support.js"></script>
</head>
<body>
<x-dc>
<helmet>
{FONTS}
<style>
body{{margin:0;background:{BG}}}
a{{color:{MUT}}}a:hover{{color:{TX}}}
summary::-webkit-details-marker{{display:none}}
details[open]>summary{{border-color:{TX} !important}}
details>div a:hover,details>div button:hover{{background:{HOVER} !important}}
{extra_css}</style>
</helmet>
<div style="min-height: 100vh; box-sizing: border-box; background: {BG}; color: {TX}; font-family: 'Saira', sans-serif; display: flex; flex-direction: column">
{header(active, admin)}
{admin_band() if (admin if band is None else band) else ""}
<main style="flex: 1; width: 100%; max-width: 1280px; margin: 0 auto; box-sizing: border-box; padding: 28px clamp(16px, 3vw, 40px) 48px">
{body}
</main>
{footer()}
</div>
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{props}'>
{script}
</script>
</body>
</html>
'''
    os.makedirs(OUT, exist_ok=True); os.makedirs(PREV, exist_ok=True)
    with open(os.path.join(OUT, f'{name}.dc.html'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(html)
    return html


# ---------- Plateau ----------

def cell_style(small=False):
    rad = "3px" if small else "9px"
    return f"position: relative; aspect-ratio: 1; border-radius: {rad}; background: {PANEL}; box-shadow: inset 0 0 0 1px {LINE2}"


def cube(color, last=False, dim=False):
    op = "; opacity: .35" if dim else ""
    inner = (f'<span style="width: 20%; height: 20%; border-radius: 3px; background: {BG}"></span>' if last else '')
    return (f'<span style="position: absolute; inset: 7%; border-radius: 16%; display: grid; place-items: center; '
            f'background: {color}{op}">{inner}</span>')


def board(B, last=None, play=(), play_color=BLEU, pct=None, star=None, win=(), wrong=None,
          mark=None, maxw=572, small=False, label="Plateau"):
    """B : matrice 7x7 (0 vide, 1 rose, 2 bleu). Coordonnées (ligne, colonne) à partir de 0."""
    pct = pct or {}; mark = mark or {}
    n = len(B[0])
    gap, pad, rad, crad = (2, 5, 8, "3px") if small else (6, 14, 16, "9px")
    cells = []
    for r in range(len(B)):
        for c in range(n):
            v = B[r][c]; parts = []
            if v:
                parts.append(cube(ROSE if v == 1 else BLEU, last=(last == (r, c))))
            if (r, c) in win:
                parts.append(f'<span style="position: absolute; inset: 1%; border-radius: 18%; box-shadow: 0 0 0 {2 if small else 3}px #FFFFFF"></span>')
            if (r, c) in play:
                parts.append(f'<span style="position: absolute; inset: 0; border-radius: {crad}; box-shadow: inset 0 0 0 {1 if small else 2}px {play_color}"></span>')
            if wrong == (r, c):
                parts.append(f'<span style="position: absolute; inset: 0; border-radius: {crad}; box-shadow: inset 0 0 0 {1 if small else 2}px {BAD}"></span>'
                             f'<span style="position: absolute; inset: 0; display: grid; place-items: center; font-size: {11 if small else 22}px; font-weight: 600; color: {BAD}">×</span>')
            if (r, c) in pct:
                val, col = pct[(r, c)]
                st = '★ ' if star == (r, c) else ''
                parts.append(f'<span style="position: absolute; inset: 0; display: grid; place-items: center; font-family: {MONO}; font-size: 15px; font-weight: 500; color: {col}">{st}{val}</span>')
            elif star == (r, c):
                parts.append(f'<span style="position: absolute; inset: 0; display: grid; place-items: center; font-size: {12 if small else 26}px; color: {OK}">★</span>')
            if (r, c) in mark:
                txt, col = mark[(r, c)]
                parts.append(f'<span style="position: absolute; inset: 0; display: grid; place-items: center; font-family: {MONO}; font-size: {9 if small else 15}px; font-weight: 500; color: {col}">{txt}</span>')
            cells.append(f'<div style="{cell_style(small)}">{"".join(parts)}</div>')
    return (f'<div role="img" aria-label="{label}" style="width: min(100%, {maxw}px); display: grid; grid-template-columns: repeat({n}, minmax(0, 1fr)); '
            f'gap: {gap}px; padding: {pad}px; box-sizing: border-box; background: {TRAY}; border-radius: {rad}px; box-shadow: inset 0 0 0 1px {LINE}">\n'
            + "\n".join(cells) + '\n</div>')


def empty():
    return [[0] * 7 for _ in range(7)]


def place(moves):
    """moves : liste de (ligne, colonne) 1..7, rose commence. Renvoie la matrice."""
    B = empty()
    for i, (l, c) in enumerate(moves):
        B[l - 1][c - 1] = 1 if i % 2 == 0 else 2
    return B


def neighbors(B, l, c):
    """Cases vides voisines de (l, c) en 1..7, renvoyées en indices 0..6."""
    out = []
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            r, k = l - 1 + dr, c - 1 + dc
            if (dr or dc) and 0 <= r < 7 and 0 <= k < 7 and B[r][k] == 0:
                out.append((r, k))
    return out


# ---------- Petits éléments ----------

def kicker(t, color=MUT, mt=0):
    return f'<p style="margin: {mt}px 0 0; font-size: 14px; font-weight: 500; letter-spacing: 1.5px; text-transform: uppercase; color: {color}">{t}</p>'


def h1(t, mt=8):
    return f'<h1 style="margin: {mt}px 0 0; font-family: {DISP}; font-weight: 400; font-size: 28px; line-height: 1.25; letter-spacing: 1px">{t}</h1>'


def h2(t, mt=0):
    return f'<h2 style="margin: {mt}px 0 0; font-size: 14px; font-weight: 500; letter-spacing: 1.5px; text-transform: uppercase; color: {MUT}">{t}</h2>'


def para(t, mt=10, color=TX2, size=16, maxw=None):
    mw = f"; max-width: {maxw}px" if maxw else ""
    return f'<p style="margin: {mt}px 0 0; font-size: {size}px; line-height: 1.5; color: {color}{mw}">{t}</p>'


def back(label, href):
    return f'<a href="{href}" style="display: inline-flex; align-items: center; min-height: 44px; font-size: 15px; text-decoration: none">← {label}</a>'


def btn(label, kind="primary", href=None, attrs=""):
    base = "display: inline-flex; align-items: center; justify-content: center; white-space: nowrap; min-height: 46px; padding: 0 22px; border-radius: 6px; font: inherit; font-size: 16px; cursor: pointer; text-decoration: none; box-sizing: border-box"
    if kind == "primary":
        st = f"{base}; border: 0; background: {TX}; color: {BG}; font-weight: 600"
    elif kind == "secondary":
        st = f"{base}; border: 1px solid {NEUT}; background: transparent; color: {TX}; font-weight: 500"
    else:
        st = f"{base}; border: 0; background: transparent; color: {MUT}; font-weight: 500; padding: 0 12px"
    if href:
        return f'<a href="{href}" style="{st}" {attrs}>{label}</a>'
    return f'<button type="button" style="{st}" {attrs}>{label}</button>'


def section(inner, mt=24):
    return f'<div style="margin-top: {mt}px; padding-top: 18px; border-top: 1px solid {LINE}">{inner}</div>'


def bar3(a, n, b, la="Rose", lb="Bleu", proven=False, title=None):
    ring = f"; box-shadow: 0 0 0 2px {OK}; border-radius: 4px; padding: 2px" if proven else ""
    t = h2(title) if title else ""
    return f'''<div style="display: flex; flex-direction: column; gap: 8px">{t}
<div style="display: flex; justify-content: space-between; font-family: {MONO}; font-size: 13px; color: {MUT}">
<span>{la} {a} %</span><span>nul {n} %</span><span>{lb} {b} %</span>
</div>
<div role="img" aria-label="Chances : {la} {a} pour cent, nul {n}, {lb} {b}" style="display: flex; gap: 3px; height: 10px{ring}">
<span style="flex: {a}; border-radius: 3px; background: {ROSE}"></span>
<span style="flex: {n}; border-radius: 3px; background: {NEUT}"></span>
<span style="flex: {b}; border-radius: 3px; background: {BLEU}"></span>
</div>
</div>'''


def curve(pts, errors=(), proven_from=None, current=None, h=120):
    """pts : liste de (rose, nul) en % par coup ; aires empilées rose / nul / bleu."""
    W, H = 600, h
    n = len(pts)
    xs = [round(i * W / (n - 1), 1) for i in range(n)]
    y1 = [round(H * p[0] / 100, 1) for p in pts]
    y2 = [round(H * (p[0] + p[1]) / 100, 1) for p in pts]
    top = " ".join(f"{x},{y}" for x, y in zip(xs, y1))
    mid = " ".join(f"{x},{y}" for x, y in zip(xs, y2))
    rose = f"0,0 {W},0 " + " ".join(f"{x},{y}" for x, y in reversed(list(zip(xs, y1))))
    neut = top + " " + " ".join(f"{x},{y}" for x, y in reversed(list(zip(xs, y2))))
    bleu = mid + f" {W},{H} 0,{H}"
    extra = ""
    if proven_from is not None:
        extra += f'<line x1="{xs[proven_from]}" y1="{H - 2}" x2="{W}" y2="{H - 2}" stroke="{OK}" stroke-width="4"></line>'
    if current is not None:
        extra += f'<line x1="{xs[current]}" y1="0" x2="{xs[current]}" y2="{H}" stroke="#FFFFFF" stroke-width="2"></line>'
    for i, col in errors:
        extra += f'<circle cx="{xs[i]}" cy="{y1[i]}" r="6" fill="{col}" stroke="{BG}" stroke-width="2"></circle>'
    return (f'<svg role="img" aria-label="Courbe des chances au fil des coups" viewBox="0 0 {W} {H}" preserveAspectRatio="none" '
            f'style="display: block; width: 100%; height: {h}px; border-radius: 6px">'
            f'<polygon points="{rose}" fill="{ROSE}"></polygon><polygon points="{neut}" fill="{NEUT}"></polygon>'
            f'<polygon points="{bleu}" fill="{BLEU}"></polygon>{extra}</svg>')


def tag(label, color):
    return (f'<span style="display: inline-flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 500; color: {color}">'
            f'<span style="width: 8px; height: 8px; border-radius: 2px; background: {color}"></span>{label}</span>')


def two_cols(left, right, side=380, gap=56):
    return f'''<div style="display: flex; flex-wrap: wrap; gap: 32px {gap}px; align-items: flex-start">
<div style="flex: 999 1 480px; min-width: 0; max-width: 600px">
{left}
</div>
<div style="flex: 1 1 {side}px; min-width: 0">
{right}
</div>
</div>'''


def preview(name, html):
    """Aperçu statique : retire l'enveloppe x-dc pour un rendu direct dans un navigateur."""
    s = re.sub(r'<script type="text/x-dc".*?</script>', '', html, flags=re.S)
    for t in ('<x-dc>', '</x-dc>', '<helmet>', '</helmet>'):
        s = s.replace(t, '')
    s = s.replace('.dc.html"', '.html"')
    with open(os.path.join(PREV, f'{name}.html'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(s)


def navigator(text):
    """Boutons de relecture (début, précédent, suivant, fin) avec le numéro du coup au milieu."""
    svg = lambda inner: f'<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" style="display: block; margin: 0 auto">{inner}</svg>'
    icons = [
        ("Premier coup", svg('<rect x="2" y="3" width="2" height="10" fill="currentColor"></rect><path d="M14 3v10L6 8z" fill="currentColor"></path>')),
        ("Coup précédent", svg('<path d="M12 3v10L4 8z" fill="currentColor"></path>')),
        ("Coup suivant", svg('<path d="M4 3v10l8-5z" fill="currentColor"></path>')),
        ("Dernier coup", svg('<path d="M2 3v10l8-5z" fill="currentColor"></path><rect x="12" y="3" width="2" height="10" fill="currentColor"></rect>')),
    ]
    b = lambda i: f'<button type="button" aria-label="{icons[i][0]}" style="width: 48px; min-height: 44px; padding: 0; border: 1px solid {NEUT}; border-radius: 6px; background: transparent; color: {TX}; cursor: pointer">{icons[i][1]}</button>'
    return (f'<div style="margin-top: 14px; display: flex; align-items: center; gap: 8px">{b(0)}{b(1)}'
            f'<span style="flex: 1; text-align: center; font-family: {MONO}; font-size: 14px; color: {MUT}">{text}</span>{b(2)}{b(3)}</div>')


RUNTIME = r"""
(function(){
 class DCLogic { constructor(){ this.props={}; this.state=null; } setState(p){ this.state=Object.assign({}, this.state||{}, typeof p==='function'?p(this.state):p); window.__dcRender(); } forceUpdate(){ window.__dcRender(); } }
 function get(scope, path){ path=path.trim(); if(path==='true')return true; if(path==='false')return false; return path.split('.').reduce(function(o,k){return o==null?undefined:o[k];}, scope); }
 function txt(s, scope){ return s.replace(/\{\{([^}]+)\}\}/g,function(m,p){var v=get(scope,p); return v==null?'':v;}); }
 function fill(node, scope){
   if(node.nodeType===3){ return [document.createTextNode(txt(node.textContent, scope))]; }
   if(node.nodeType!==1) return [];
   var tag=node.tagName.toLowerCase(), out=[], m;
   if(tag==='sc-if'){ m=/^\{\{([^}]+)\}\}$/.exec(node.getAttribute('value')||''); if(!(m&&get(scope,m[1]))) return []; Array.from(node.childNodes).forEach(function(n){ out=out.concat(fill(n,scope)); }); return out; }
   if(tag==='sc-for'){ m=/^\{\{([^}]+)\}\}$/.exec(node.getAttribute('list')); var list=get(scope,m[1])||[], as=node.getAttribute('as'); list.forEach(function(it,i){ var sc=Object.assign({},scope); sc[as]=it; sc.$index=i; Array.from(node.childNodes).forEach(function(n){ out=out.concat(fill(n,sc)); }); }); return out; }
   var el=node.cloneNode(false);
   Array.from(node.attributes).forEach(function(a){ var whole=/^\{\{([^}]+)\}\}$/.exec(a.value);
     if(a.name.toLowerCase()==='onclick'){ el.removeAttribute(a.name); if(whole){ var fn=get(scope,whole[1]); if(typeof fn==='function') el.addEventListener('click',fn); else console.error('handler manquant', a.value); } return; }
     if(a.value.indexOf('{{')>=0){ el.setAttribute(a.name, txt(a.value, scope)); } });
   Array.from(node.childNodes).forEach(function(n){ fill(n,scope).forEach(function(c){ el.appendChild(c); }); });
   return [el];
 }
 var src=document.getElementById('logic').textContent;
 var Component=(new Function('DCLogic', src+'; return Component;'))(DCLogic);
 var inst=new Component(); window.__inst=inst;
 window.__dcRender=function(){ var vals=inst.renderVals(); var root=document.getElementById('root'); root.innerHTML=''; Array.from(document.getElementById('tpl').content.childNodes).forEach(function(n){ fill(n,vals).forEach(function(c){ root.appendChild(c); }); }); var left=root.innerHTML.match(/\{\{[^}]*\}\}/g); if(left) console.error('trous non remplis', left); };
 window.__dcRender();
})();
"""


def preview_dyn(name, html):
    """Aperçu des écrans interactifs : petit moteur local qui imite gabarit + logique."""
    inner = re.search(r'<x-dc>(.*?)</x-dc>', html, re.S).group(1)
    helmet = re.search(r'<helmet>(.*?)</helmet>', inner, re.S).group(1)
    tpl = re.sub(r'<helmet>.*?</helmet>', '', inner, flags=re.S).replace('.dc.html"', '.html"')
    logic = re.search(r'<script type="text/x-dc"[^>]*>(.*?)</script>', html, re.S).group(1)
    title = re.search(r'<title>(.*?)</title>', html).group(1)
    s = ('<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>' + title + '</title>' + helmet +
         '</head><body><div id="root"></div><template id="tpl">' + tpl + '</template>'
         '<script type="text/plain" id="logic">' + logic + '</script><script>' + RUNTIME + '</script></body></html>')
    with open(os.path.join(PREV, f'{name}.html'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(s)
