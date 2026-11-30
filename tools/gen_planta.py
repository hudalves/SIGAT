"""Gera a planta vetorial do cartório (SVG) a partir do desenho original: mesmas paredes, portas e cômodos,
com piso, mobília e cadeiras em vista de cima. Coordenadas em % da planta (grade inteira), como os ambientes do sistema."""
import math, sys

W, H = 428, 558
KX, KY = W / 100, H / 100
def X(p): return round(p * KX, 2)
def Y(p): return round(p * KY, 2)

out = []
def add(s): out.append(s)

# ---------- cômodos (x, y, largura, altura em %) -> piso
PISOS = [
    ("escrituras", 3, 2, 94, 20, "wood", "#ead3a6"),
    ("ceo", 3, 15, 19, 7, "carpet", "#a9dcc6"),
    ("admin", 3, 22, 13, 23, "carpet", "#c3d6f4"),
    ("servico", 3, 45, 13, 24, "tile", "#b9bec7"),
    ("lav1", 3, 69, 7, 7, "tile", "#dfe4f0"),
    ("lav2", 10, 69, 6, 7, "tile", "#dfe4f0"),
    ("firmas", 16, 22, 25, 40, "tile", "#d9dde3"),
    ("lobby", 41, 22, 40, 19, "tile", "#f4d56c"),
    ("recepcao", 41, 41, 17, 21, "tile", "#f4d56c"),
    ("reuniao", 81, 22, 16, 10, "carpet", "#fbdcc2"),
    ("servidores", 81, 32, 16, 9, "tile", "#e7eaee"),
    ("registro", 58, 41, 39, 21, "wood", "#ead3a6"),
    ("corredor", 41, 62, 9, 14, "tile", "#f6dc84"),
    ("arquivo", 50, 62, 47, 14, "wood", "#e7d2ad"),
    ("salati", 50, 76, 47, 22, "wood", "#ead3a6"),
]

add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">')
add('''<defs>
<pattern id="wood" width="46" height="8" patternUnits="userSpaceOnUse"><path d="M0 7.5h46" stroke="#000" stroke-opacity=".07" stroke-width=".8"/><path d="M11 0v7.5M33 0v7.5" stroke="#000" stroke-opacity=".05" stroke-width=".6"/></pattern>
<pattern id="tile" width="14" height="14" patternUnits="userSpaceOnUse"><path d="M14 0v14M0 14h14" stroke="#000" stroke-opacity=".07" stroke-width=".7"/></pattern>
<pattern id="carpet" width="4" height="4" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".5" fill="#000" fill-opacity=".06"/><circle cx="3" cy="3" r=".5" fill="#000" fill-opacity=".06"/></pattern>
<filter id="sombra" x="-10%" y="-10%" width="125%" height="125%"><feDropShadow dx="0.8" dy="1.4" stdDeviation="1.1" flood-color="#1e293b" flood-opacity=".32"/></filter>
<filter id="sombraP" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="0.8" stdDeviation=".7" flood-color="#1e293b" flood-opacity=".35"/></filter>
<linearGradient id="luz" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".22"/><stop offset="1" stop-color="#000" stop-opacity=".05"/></linearGradient>
</defs>''')
# pisos
for nome, x, y, w, h, tex, cor in PISOS:
    add(f'<g id="piso-{nome}"><rect x="{X(x)}" y="{Y(y)}" width="{X(w)}" height="{Y(h)}" fill="{cor}"/>'
        f'<rect x="{X(x)}" y="{Y(y)}" width="{X(w)}" height="{Y(h)}" fill="url(#{tex})"/></g>')

# ---------- mobília
WOOD, WOODL, WOODD = "#b98a5c", "#cfa577", "#7d5634"
def desk(x, y, w, h, fill=WOOD):
    return (f'<g filter="url(#sombra)"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="1.6" fill="{fill}" stroke="{WOODD}" stroke-width=".9"/>'
            f'<rect x="{x+1}" y="{y+1}" width="{w-2}" height="{h-2}" rx="1" fill="url(#luz)"/></g>')
def chair(cx, cy, ang=0, s=1.0, cor="#46536a"):
    return (f'<g transform="translate({cx} {cy}) rotate({ang}) scale({s})" filter="url(#sombraP)">'
            f'<rect x="-4.6" y="-4.2" width="9.2" height="8.6" rx="3" fill="{cor}"/>'
            f'<rect x="-3.4" y="-3" width="6.8" height="6" rx="2.4" fill="#fff" fill-opacity=".14"/>'
            f'<rect x="-5" y="-5.2" width="10" height="2.6" rx="1.3" fill="#2b3647"/></g>')
def stool(cx, cy, r=3.4, cor="#46536a"):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{cor}" filter="url(#sombraP)"/><circle cx="{cx}" cy="{cy}" r="{r-1.2}" fill="#fff" fill-opacity=".15"/>'
def monitor(cx, cy, w=11):
    return (f'<g filter="url(#sombraP)"><rect x="{cx-w/2}" y="{cy-1.4}" width="{w}" height="2.8" rx=".8" fill="#1f2937"/>'
            f'<rect x="{cx-w/2+.8}" y="{cy-.9}" width="{w-1.6}" height="1" rx=".4" fill="#60a5fa" fill-opacity=".8"/></g>')
def teclado(cx, cy, w=9):
    return f'<rect x="{cx-w/2}" y="{cy-1.6}" width="{w}" height="3.2" rx=".8" fill="#e5e7eb" stroke="#9ca3af" stroke-width=".5"/>'
def estacao(cx, cy, facing="s"):
    # monitor no fundo da mesa e teclado na frente; facing: lado onde a pessoa senta
    if facing == "s":
        return monitor(cx, cy) + teclado(cx, cy + 5.2)
    return monitor(cx, cy) + teclado(cx, cy - 5.2)
def monitor_v(cx, cy, l=11):
    # monitor "deitado" na vertical (mesa encostada na parede, pessoa sentada à esquerda olhando para a direita)
    return (f'<g filter="url(#sombraP)"><rect x="{cx-1.4}" y="{cy-l/2}" width="2.8" height="{l}" rx=".8" fill="#1f2937"/>'
            f'<rect x="{cx-1.4}" y="{cy-l/2+.8}" width="1" height="{l-1.6}" rx=".4" fill="#60a5fa" fill-opacity=".8"/></g>')
def teclado_v(cx, cy, l=9):
    return f'<rect x="{cx-1.6}" y="{cy-l/2}" width="3.2" height="{l}" rx=".8" fill="#e5e7eb" stroke="#9ca3af" stroke-width=".5"/>'
def impressora(cx, cy, w=11, h=8):
    return (f'<g filter="url(#sombraP)"><rect x="{cx-w/2}" y="{cy-h/2}" width="{w}" height="{h}" rx="1.2" fill="#e5e7eb" stroke="#8b95a5" stroke-width=".7"/>'
            f'<rect x="{cx-w/2+1.4}" y="{cy-h/2+1.1}" width="{w-2.8}" height="{h*.36:.1f}" rx=".6" fill="#fff" stroke="#c3cad4" stroke-width=".4"/>'
            f'<rect x="{cx-w/2+1.4}" y="{cy+h/2-2.5}" width="{w-2.8}" height="1.3" rx=".4" fill="#6b7280"/>'
            f'<circle cx="{cx+w/2-2}" cy="{cy-h/2+2}" r=".55" fill="#22c55e"/></g>')
def pilar(x, y, w, h):
    # pilar de concreto (símbolo de pilar: quadrado com as duas diagonais)
    return (f'<g filter="url(#sombra)"><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#b4bac4" stroke="#4b5563" stroke-width="1.4"/>'
            f'<rect x="{x+2}" y="{y+2}" width="{w-4}" height="{h-4}" fill="#cfd4dc"/>'
            f'<path d="M{x} {y}L{x+w} {y+h}M{x+w} {y}L{x} {y+h}" stroke="#7b8494" stroke-width=".9"/></g>')
def sofa(x, y, w, h, cor="#4b6a9b"):
    return (f'<g filter="url(#sombra)"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{cor}"/>'
            f'<rect x="{x+1.5}" y="{y+1.5}" width="{w-3}" height="{h-3}" rx="2" fill="#fff" fill-opacity=".16"/></g>')
def rack(x, y, w, h):
    s = f'<g filter="url(#sombra)"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="1.2" fill="#2b3340" stroke="#111827" stroke-width=".6"/>'
    n = int(h // 3.4)
    for i in range(n):
        s += f'<rect x="{x+1}" y="{y+1+i*3.4:.1f}" width="{w-2}" height="2.4" rx=".5" fill="#475569"/><circle cx="{x+w-2.2}" cy="{y+2.2+i*3.4:.1f}" r=".5" fill="#4ade80"/>'
    return s + '</g>'
def estante(x, y, w, h):
    s = f'<g filter="url(#sombra)"><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#8b5e3c" stroke="#5b3a22" stroke-width=".8"/>'
    if w >= h:
        for i in range(1, int(w // 8)):
            s += f'<path d="M{x+i*8} {y}v{h}" stroke="#5b3a22" stroke-width=".6"/>'
    else:
        for i in range(1, int(h // 8)):
            s += f'<path d="M{x} {y+i*8}h{w}" stroke="#5b3a22" stroke-width=".6"/>'
    return s + f'<rect x="{x+.8}" y="{y+.8}" width="{w-1.6}" height="{h-1.6}" fill="url(#luz)"/></g>'
def vaso_sanitario(cx, cy, ang=0):
    return (f'<g transform="translate({cx} {cy}) rotate({ang})" filter="url(#sombraP)"><rect x="-4" y="-7" width="8" height="4" rx="1" fill="#fff" stroke="#9ca3af" stroke-width=".6"/>'
            f'<ellipse cx="0" cy="-.5" rx="3.6" ry="4.6" fill="#fff" stroke="#9ca3af" stroke-width=".6"/><ellipse cx="0" cy="-.2" rx="2.2" ry="3" fill="#e5e7eb"/></g>')
def pia(cx, cy, ang=0, w=9):
    return (f'<g transform="translate({cx} {cy}) rotate({ang})" filter="url(#sombraP)"><rect x="{-w/2}" y="-3.5" width="{w}" height="7" rx="1.6" fill="#fff" stroke="#9ca3af" stroke-width=".6"/>'
            f'<ellipse cx="0" cy="0" rx="{w/2-1.6}" ry="2.2" fill="#dbe4ee" stroke="#9ca3af" stroke-width=".4"/><circle cx="0" cy="-2.6" r=".6" fill="#6b7280"/></g>')
def mesa_redonda(cx, cy, r):
    return f'<g filter="url(#sombra)"><circle cx="{cx}" cy="{cy}" r="{r}" fill="{WOODL}" stroke="{WOODD}" stroke-width=".9"/><circle cx="{tx(cx)}" cy="{cy}" r="{r-2}" fill="url(#luz)"/></g>'
def tx(v): return v
def tapete(x, y, w, h, cor="#5a6f8f"):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{cor}" fill-opacity=".28" stroke="{cor}" stroke-opacity=".5" stroke-width=".8"/>'

# ---------- paredes
WALL = "#27303d"
walls = []
def wall(x1, y1, x2, y2):  # em %
    walls.append((X(x1), Y(y1), X(x2), Y(y2)))
def wallpx(x1, y1, x2, y2):
    walls.append((x1, y1, x2, y2))
# horizontais
wall(3, 2, 97, 2)
wall(3, 15, 16, 15); wall(20, 15, 22, 15)
wall(3, 22, 47, 22); wall(55, 22, 97, 22)
wall(81, 32, 97, 32)
wall(58, 41, 76, 41); wall(80, 41, 97, 41)
wall(3, 45, 16, 45)
wall(16, 62, 41, 62); wall(50, 62, 83, 62); wall(87, 62, 97, 62)  # sem parede entre a Recepção e o Corredor
wallpx(X(3), Y(69), 32, Y(69)) if False else None
wallpx(32, Y(69), 50, Y(69))
wall(3, 76, 16, 76)
wall(50, 76, 97, 76)
wall(50, 98, 97, 98)
# verticais
wall(3, 2, 3, 76)
wall(97, 2, 97, 98)
wall(16, 22, 16, 42); wall(16, 45, 16, 53); wall(16, 56, 16, 76)
wall(22, 15, 22, 22)
wall(41, 26, 41, 76)
wall(50, 62, 50, 90); wall(50, 94, 50, 98)
wall(58, 41, 58, 62)
wall(81, 22, 81, 26); wall(81, 30, 81, 35); wall(81, 39, 81, 41)
wall(46, 2, 46, 12)
wall(10, 69, 10, 76)
sw = 3.0
add(f'<g id="paredes" stroke="{WALL}" stroke-width="{sw}" stroke-linecap="square" fill="none" filter="url(#sombra)">')
for x1, y1, x2, y2 in walls:
    add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"/>')
add('</g>')
# ---------- portas (vista de cima: folha + arco de giro)
def _arc(cx, cy, sx, sy, ex, ey, r):
    cross = (sx - cx) * (ey - cy) - (sy - cy) * (ex - cx)
    sweep = 1 if cross > 0 else 0
    return f'M{sx:.2f} {sy:.2f} A{r:.2f} {r:.2f} 0 0 {sweep} {ex:.2f} {ey:.2f}'
def porta_h(xa, xb, y, hinge="a", d=1):
    r = abs(xb - xa)
    hx, ox = (xa, xb) if hinge == "a" else (xb, xa)
    ex, ey = hx, y + d * r
    s = f'<g class="porta"><line x1="{xa}" y1="{y}" x2="{xb}" y2="{y}" stroke="#f8fafc" stroke-width="3.4"/>'
    s += f'<path d="{_arc(hx, y, ex, ey, ox, y, r)} L{hx} {y} Z" fill="#fff" fill-opacity=".38" stroke="none"/>'
    s += f'<path d="{_arc(hx, y, ex, ey, ox, y, r)}" fill="none" stroke="#7b8798" stroke-width=".8" stroke-dasharray="2 1.6"/>'
    s += f'<line x1="{hx}" y1="{y}" x2="{ex}" y2="{ey}" stroke="#4b5563" stroke-width="1.6" stroke-linecap="round"/>'
    s += f'<line x1="{xa}" y1="{y}" x2="{xb}" y2="{y}" stroke="#94a3b8" stroke-width=".7"/></g>'
    return s
def porta_v(x, ya, yb, hinge="a", d=1):
    r = abs(yb - ya)
    hy, oy = (ya, yb) if hinge == "a" else (yb, ya)
    ex, ey = x + d * r, hy
    s = f'<g class="porta"><line x1="{x}" y1="{ya}" x2="{x}" y2="{yb}" stroke="#f8fafc" stroke-width="3.4"/>'
    s += f'<path d="{_arc(x, hy, ex, ey, x, oy, r)} L{x} {hy} Z" fill="#fff" fill-opacity=".38" stroke="none"/>'
    s += f'<path d="{_arc(x, hy, ex, ey, x, oy, r)}" fill="none" stroke="#7b8798" stroke-width=".8" stroke-dasharray="2 1.6"/>'
    s += f'<line x1="{x}" y1="{hy}" x2="{ex}" y2="{ey}" stroke="#4b5563" stroke-width="1.6" stroke-linecap="round"/>'
    s += f'<line x1="{x}" y1="{ya}" x2="{x}" y2="{yb}" stroke="#94a3b8" stroke-width=".7"/></g>'
    return s

BARRAS_FIRMAS = (146, 161, 176, 188, 203, 237, 252, 270, 288, 306, 327)
BARRAS_REGISTRO = (252, 285, 317)
furn = []
F = furn.append

# ===== Escrituras: mesas de trabalho com estação e cadeira
for (x0, x1) in ((13, 66), (84, 137), (144, 195.4), (198.4, 250), (267, 321), (363, 416)):  # a parede (x=196,9) fica entre as duas do meio
    F(desk(x0, 33, x1 - x0, 12))
for cx in (28, 40, 52, 98, 110, 122, 156, 172, 188, 205, 222, 238, 280, 294, 308, 376, 389, 402):
    pass
for cx in (40, 110, 165, 230, 294, 390):
    F(estacao(cx, 37))
    F(chair(cx, 54, 180))
F(chair(105, 54, 180, .0001)) if False else None

# mesas das impressoras: ficam atrás (lado da parede) das mesas do meio
for (xa, xb) in ((92, 130), (276, 314)):
    F(desk(xa, 16, xb - xa, 11, WOODL)); F(impressora((xa + xb) / 2, 21.5, 12, 8))
# área de espera: tapete com duas fileiras de cadeiras viradas para o balcão
F(tapete(250, 78, 152, 44, "#4f7fc4")); F(tapete(98, 78, 104, 44, "#4f7fc4"))
for cy in (91, 107):
    for cx in list(range(262, 383, 20)) + list(range(110, 191, 20)):
        F(chair(cx, cy, 180, 1.0, "#7a8aa5"))


# ===== CEO: mesa em L, poltrona e cadeiras de visita
F(desk(13, 108, 33, 14)); F(desk(35, 90, 11, 32))
F(monitor(40.5, 100, 8)); F(teclado(40.5, 108, 7) if False else '')
F(chair(26, 101, 270, 1.1))
F(chair(18, 92, 0, .8, "#7a8aa5")) if False else None


# ===== Administrativo
F(desk(58, 126, 10, 96, WOODD))
for cy in (141, 166, 191):
    F(monitor_v(64.5, cy)); F(teclado_v(60.2, cy)); F(chair(51, cy, 270))
# mesa da impressora, atrás de quem senta na mesa da equipe
F(desk(14.4, 146, 12, 40, WOODL)); F(impressora(20.4, 166, 9, 10))  # colada na parede de trás


# ===== Área de serviço
F(desk(14, 258, 11, 60, "#d8dde5")); F(pia(19.5, 276, 90, 9)); F(pia(19.5, 300, 90, 9))
F(estante(14, 330, 11, 40)); F('<g filter="url(#sombra)"><rect x="42" y="262" width="22" height="22" rx="2" fill="#e8ebf0" stroke="#9aa3b2" stroke-width=".8"/><path d="M42 273h22" stroke="#9aa3b2" stroke-width=".8"/><circle cx="60" cy="268" r="1" fill="#6b7280"/></g>')
F(mesa_redonda(50, 350, 9)); F(stool(50, 336, 3)); F(stool(50, 364, 3)); F(stool(36, 350, 3)); F(stool(64, 350, 3))

# ===== Lavabos
F(vaso_sanitario(23, 413, 0)); F(pia(22, 395, 0, 9) if False else ''); F(pia(30, 398, 0, 8))
F(vaso_sanitario(56, 413, 0)); F(pia(54, 398, 0, 8))

# ===== Firmas: balcão de guichês, mesas em L e copiadora
F(desk(87, 126, 30, 15, WOODL)); F(desk(117, 126, 9, 47, WOODL))
F(estacao(100, 131)); F(chair(100, 149, 180)); F(chair(110, 160, 90) if False else '')
# cada guichê é um cubículo entre duas divisórias; a mesa fica afastada da parede e a cadeira dentro do cubículo
for ya, yb in ((146, 161), (161, 176), (176, 188), (188, 203), (237, 252), (252, 270), (270, 288), (288, 306), (306, 327), (327, 344.5), (203, 218)):  # (203,218) fica ao lado do pilar
    cy = (ya + yb) / 2
    F(desk(159.5, ya + 2.6, 12.5, yb - ya - 5.2, WOODL))
    F(monitor_v(168.6, cy, min(8, yb - ya - 7))); F(teclado_v(163.6, cy, 6.5))
    F(chair(152.5, cy, 270, .9))
F(pilar(145.5, 218, 28.5, 18.5))
# mesa no meio do Firmas, em frente à porta do Administrativo, com as 3 impressoras
F(desk(99, 233, 16, 60, WOODL))
for cy in (244, 263, 282):
    F(impressora(107, cy, 12, 9))
F(desk(113, 307, 17, 38, WOODL)); F(desk(81, 335, 49, 10, WOODL))
F(estacao(121, 312)); F(chair(103, 326, 90, 1.0))
F(chair(138, 322, 270, 1.0) if False else '')


# ===== Lobby: totem, bancos de espera, sofá e plantas
F('<g filter="url(#sombra)"><rect x="196" y="171" width="12" height="9" rx="1.6" fill="#334155" stroke="#0f172a" stroke-width=".6"/><rect x="198" y="173" width="8" height="4" rx=".8" fill="#60a5fa"/></g>')
for cy in (150, 161, 172, 183, 194, 205):
    F(chair(324, cy, 90, .95, "#7a8aa5")); F(chair(309, cy, 90, .95, "#7a8aa5")); F(chair(294, cy, 90, .95, "#7a8aa5"))
F(tapete(222, 150, 66, 40, "#b7791f"))

# ===== Recepção
F(desk(192, 309, 30, 20, WOODD))
F(monitor(201, 314, 8)); F(monitor(217, 314, 8)); F(teclado(209, 323, 12)); F(chair(209, 337, 180))
F(chair(190, 260, 0, .001) if False else '')
F(sofa(184, 262, 12, 36, "#7a8aa5") if False else '')

# ===== Sala de reunião
# mesa na vertical: o arco da porta (lado esquerdo, y 145–167) fica livre
F(desk(378, 128, 18, 46, WOODL))
F('<rect x="383" y="134" width="8" height="34" rx="1" fill="#fff" fill-opacity=".35"/>')
for cy in (136, 170):
    F(chair(371, cy, 270, .95))
for cy in (136, 151, 166):
    F(chair(403, cy, 90, .95))
# ===== Sala de servidores
F(rack(396, 187, 16, 21)); F(rack(396, 211, 16, 21) if False else '')
F(rack(396, 205, 16, 18) if False else '')
F(rack(396, 190, 14, 17)); F(rack(396, 209, 14, 14))
F(desk(352, 219, 26, 8, "#9aa3b2"))
# ===== Registro civil: guichês e mesa em T
for ya, yb in ((230.5, 252), (252, 285), (285, 317), (317, 344.5)):
    cy = (ya + yb) / 2; h = min(22, yb - ya - 6)
    F(desk(252.5, cy - h / 2, 18, h, WOODL))
    F(monitor_v(257.5, cy, min(8, h - 5))); F(teclado_v(264.5, cy, min(7, h - 6)))
    F(chair(277.5, cy, 90, .95))
F(desk(325, 257, 15, 62, WOODL)); F(impressora(332.5, 288, 12, 9))
F(desk(250, 232, 9.5, 14, WOODL) if False else '')
F(desk(381, 272, 10, 49, WOODD)); F(desk(391, 288, 25, 16, WOODD))
F(estacao(386, 280) if False else '')
F(f'<g>{monitor(386, 283, 8)}</g>')
F(chair(371, 297, 90, 1.05)); F(chair(371, 276, 90, .95))

F(estante(300, 230, 70, 7) if False else '')
F(sofa(300, 332, 50, 10, "#7a8aa5"))

# ===== Arquivo: estantes de arquivo
F(estante(222, 352, 120, 9)); F(estante(222, 372, 74, 9)); F(estante(306, 372, 66, 9))
F(estante(222, 391, 74, 9)); F(estante(306, 391, 66, 9))
F(desk(402.7, 362, 11, 54, WOODD)); F(desk(384, 380, 10, 33, WOODD)); F(estante(396, 352, 20, 6) if False else '')
F(desk(230, 409, 40, 11, WOODL)); F(chair(250, 413, 0, .001) if False else '')
# ===== Corredor
F('<rect x="182" y="404" width="28" height="12" rx="2" fill="#475569" fill-opacity=".25"/>')
# ===== Sala TI: bancadas, mesa de testes, rack
F(desk(226, 432, 58, 15, "#c3ccd8")); F(desk(290, 432, 58, 15, "#c3ccd8"))
for cx in (240, 262, 304, 330):
    F(estacao(cx, 437)); F(chair(cx, 454, 180, .95))
F(desk(240, 500, 70, 22, WOODL))
for cx in (252, 275, 298):
    F(chair(cx, 495, 0, .95)); F(chair(cx, 527, 180, .95))
F(estacao(262, 508)); F(rack(398, 440, 14, 40)); F(rack(398, 484, 14, 40))
F(estante(224, 486, 9, 42) if False else '')


# ===== portas
D = []
D.append(porta_h(X(16), X(20), Y(15), "a", -1))                 # CEO -> Escrituras
D.append(porta_h(X(47), (X(47)+X(55))/2, Y(22), "a", 1)); D.append(porta_h((X(47)+X(55))/2, X(55), Y(22), "b", 1))  # Escrituras -> Lobby (dupla)
D.append(porta_v(X(41), Y(22.6), Y(25.8), "a", -1))             # Firmas -> Lobby
D.append(porta_v(X(81), Y(26), Y(30), "a", 1))                  # Sala de reunião
D.append(porta_v(X(81), Y(35), Y(39), "a", 1))                  # Servidores
D.append(porta_h(X(76), X(80), Y(41), "a", 1))                  # Registro civil
D.append(porta_v(X(16), Y(42), Y(45), "a", 1))                  # Administrativo -> Firmas
D.append(porta_v(X(16), Y(53), Y(56), "a", 1))                  # Área de serviço -> Firmas
D.append(porta_h(13.5, 32, Y(69), "a", -1)); D.append(porta_h(50, 68, Y(69), "b", -1))  # Lavabos
D.append(porta_h(X(83), X(87), Y(62), "a", 1))                  # Arquivo
D.append(porta_h(X(41), (X(41)+X(50))/2, Y(76), "a", 1)); D.append(porta_h((X(41)+X(50))/2, X(50), Y(76), "b", 1))  # Corredor (dupla)
D.append(porta_v(X(50), Y(90), Y(94), "a", -1))                 # Sala de TI

add('<g id="mobilia">' + "".join(furn) + '</g>')
add(f'<g id="divisoria-escrituras" stroke="{WALL}" stroke-width="{sw}" stroke-linecap="square" fill="none" filter="url(#sombra)"><line x1="{X(46)}" y1="{Y(2)}" x2="{X(46)}" y2="{Y(12)}"/></g>')
# divisórias de guichê: grossas como as paredes e compridas como no desenho original (ficam por cima das mesas)
add(f'<g id="guiches" stroke="{WALL}" stroke-width="3.4" stroke-linecap="butt" filter="url(#sombraP)">')
for ypx in BARRAS_FIRMAS:
    add(f'<line x1="146" y1="{ypx}" x2="{X(41)-1.5}" y2="{ypx}"/>')
for ypx in BARRAS_REGISTRO:
    add(f'<line x1="{X(58)+1.5}" y1="{ypx}" x2="281" y2="{ypx}"/>')
add('</g>')
add('<g id="portas">' + "".join(D) + '</g>')
add('</svg>')
open(sys.argv[1] if len(sys.argv) > 1 else "planta.svg", "w").write("\n".join(out))
print("ok", len("\n".join(out)))
