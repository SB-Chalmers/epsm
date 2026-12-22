"""Draw the EPSM data model figure, shown on one catalogue wall.

Values: epsm_data archetype mf_se02 (apartment block, 1961-1975), states
"existing" and "standard". Usage: python draw_data_model.py OUTPUT.svg
"""

import sys

from isometric import (
    BLUE,
    BRICK,
    GLASS_D,
    INK,
    OCHRE,
    OCHRE_D,
    OCHRE_L,
    PANEL,
    RULE,
    SOFT,
    TEAL,
    TEAL_D,
    YELLOW,
    Canvas,
)

c = Canvas("EPSM data model")

# 1 Sources ---------------------------------------------------------------
c.step(1, 14, 24, "Sources")
for y, icon, head, lines in (
    (36, "t", "Thermal values", ("Product data, TABULA,", "standards, period sources")),
    (88, "c", "Climate factors", ("Boverket, EPDs,", "ÖKOBAUDAT")),
):
    c.rect(14, y, 142, 44, PANEL, rx=5)
    if icon == "t":
        c.path(
            f"M31,{y + 8} a3.5,3.5 0 0 1 7,0 v16 a6.5,6.5 0 1 1 -7,0 z",
            INK,
            1.1,
            "#FFFFFF",
        )
        c.circle(34.5, y + 30, 4, BRICK)
        c.path(f"M34.5,{y + 28} v-14", BRICK, 2.2)
    else:
        c.path(f"M23,{y + 7} h17 l7,7 v23 h-24 z", INK, 1.1, "#FFFFFF")
        c.text(35, y + 27, "CO₂e", 7.5, weight=700, anchor="middle")
    c.item(56, y + 16, head, lines)

# 2 Materials -------------------------------------------------------------
c.step(2, 14, 158, "Materials")


def block(x, y, front, top, right, name, kind):
    c.path(f"M{x},{y + 8} l10,-8 h44 l-10,8 z", "none", 0, top)
    c.path(f"M{x + 44},{y + 8} l10,-8 v18 l-10,8 z", "none", 0, right)
    c.path(f"M{x},{y + 8} h44 v18 h-44 z", "none", 0, front)
    if kind == "brick":
        c.path(
            f"M{x},{y + 17} h44 M{x + 15},{y + 8} v9 M{x + 33},{y + 8} v9 M{x + 8},{y + 17} v9 M{x + 25},{y + 17} v9",
            "#E9B9A5",
            0.9,
        )
    elif kind == "wood":
        c.path(
            f"M{x + 4},{y + 13} q10,-3 18,0 t18,0 M{x + 4},{y + 20} q10,-3 18,0 t18,0",
            "#A97D4E",
            0.9,
        )
    elif kind == "wool":
        c.path(
            f"M{x + 4},{y + 15} q4,-5 9,0 t9,0 t9,0 t9,0 M{x + 4},{y + 22} q4,-5 9,0 t9,0 t9,0 t9,0",
            "#D3A12F",
            0.9,
        )
    else:
        for dx, dy in ((8, 13), (19, 20), (28, 12), (37, 19), (13, 22)):
            c.circle(x + dx, y + dy, 1, "#8E9BA2")
    c.text(x + 25, y + 36, name, 7.5, anchor="middle")


block(18, 168, "#C46B4D", "#DB8E72", "#A9553A", "Brick", "brick")
block(92, 168, "#D2A877", "#E4C49D", "#B2875A", "Timber", "wood")
block(18, 212, YELLOW, "#F8DA8D", "#D3A12F", "Stone wool", "wool")
block(92, 212, "#C3CDD1", "#DDE3E5", "#A9B6BC", "Concrete", "concrete")
c.text(14, 264, "Conductivity, density, heat", 7.5, SOFT)
c.text(14, 273, "capacity and climate factor", 7.5, SOFT)

# 3 Layers and 4 components: one real wall, pulled apart -------------------
c.step(3, 178, 24, "Layers")
c.text(198, 35, "Multi-family wall, 1961–1975, outside to inside", 7.5, SOFT)
c.view(246, 138, 9.2)
D, ZH = 4.6, 9.4  # slab width and height
slabs = (
    ("Brick facing", "120 mm", 1.2, "new brick"),
    ("Stone wool", "50 mm", 0.5, "wool"),
    ("Brick and mortar", "125 mm", 1.25, "brick"),
    ("Gypsum board", "9.5 mm", 0.14, "gypsum"),
    ("Stone wool, timber studs", "95 mm", 0.95, "studs"),
    ("Plasterboard", "22 mm", 0.24, "plaster"),
)
x, edges = 0, []
for name, size, t, kind in slabs:
    top, left, right = {
        "new brick": ("#E9A98F", "#B65F42", "#CF7D5F"),
        "brick": ("#DB8E72", "#A9553A", "#C46B4D"),
        "wool": ("#F8DA8D", "#D3A12F", YELLOW),
        "studs": ("#F8DA8D", "#D3A12F", YELLOW),
        "gypsum": ("#DDE3E5", "#A9B6BC", "#C3CDD1"),
        "plaster": ("#FFFFFF", "#CFC9BB", "#EFEAE0"),
    }[kind]
    c.box(x, x + t, 0, D, 0, ZH, top, left, right)
    f = x + t
    if "brick" in kind:
        for i in range(1, 12):
            z = i * ZH / 12
            c.face([(f, 0, z), (f, D, z)], "none", "#F0CDBF", 0.6)
        for i in range(12):
            for y in (0.8, 2.3, 3.8) if i % 2 else (1.55, 3.05):
                c.face(
                    [(f, y, i * ZH / 12), (f, y, (i + 1) * ZH / 12)],
                    "none",
                    "#F0CDBF",
                    0.6,
                )
    if kind in ("wool", "studs"):
        for i in range(9):
            a, b = c.P(f, D - 0.4, 0.7 + i)
            c.path(f"M{a:.1f},{b:.1f} q3.5,-7 8,-4.6 t8,-4.6 t8,-4.6", "#D3A12F", 0.8)
    if kind == "studs":
        for y in (0, 2.0, 4.0):
            c.side(f, y, y + 0.6, 0, ZH, "#C99C6B")
            c.flat(ZH, x, f, y, y + 0.6, "#DDB98F")
        c.front(D, x, f, 0, ZH, "#A97D4E")
    a, b = c.P(x + t / 2, 0.5, ZH)
    c.path(f"M{a:.1f},{b:.1f} V{b - 11:.1f} h4", INK, 0.6)
    c.text(
        a + 6,
        b - 8.6,
        f'<tspan font-weight="700">{name}</tspan> <tspan fill="{SOFT}">{size}</tspan>',
        8,
    )
    edges.append((x, f))
    x = f + (3.0 - t if t < 1 else 2.55)


# Components run along the foot of the wall
def bracket(i, j, name, colour):
    p, q = c.P(edges[i][0], D + 0.9), c.P(edges[j][1] + (0.5 if i == j else 0), D + 0.9)
    c.path(f"M{p[0]:.1f},{p[1]:.1f} L{q[0]:.1f},{q[1]:.1f}", colour, 4)
    c.text((p[0] + q[0]) / 2 - 7, (p[1] + q[1]) / 2 + 11, name, 8, INK, 700, "end")


bracket(0, 1, "New skin", TEAL)
bracket(2, 3, "Skin", OCHRE_D)
bracket(4, 4, "Structure", GLASS_D)
bracket(5, 5, "Space", BRICK)
c.step(4, 178, 264, "Components")
c.text(198, 275, "Layers grouped by how", 7.5, SOFT)
c.text(198, 284, "often they change", 7.5, SOFT)

# 5 Elements --------------------------------------------------------------
c.step(5, 486, 24, "Elements")
c.text(506, 35, "U-value, W/(m²K)", 7.5, SOFT)
c.view(572, 101, 5.9)
c.box(-1, 11, -1, 9.4, -2.9, 0, "#E6EDDF", "#C7D3BF", "#B4C3AC")
c.box(0.5, 9.5, 0.5, 8, -2.4, 9.6, "#A9937A", OCHRE, OCHRE_D)
c.front(9.4, -1, 11, -2.9, 0, "#C7D3BF")
c.side(11, -1, 9.4, -2.9, 0, "#B4C3AC")
c.face(
    [(-1, 8, 0), (9.5, 8, 0), (9.5, -1, 0), (11, -1, 0), (11, 9.4, 0), (-1, 9.4, 0)],
    "#E6EDDF",
)
for f in range(3):
    for i in range(3):
        z = f * 3.1 + 1.0
        xx = 1.2 + i * 2.8
        c.front(8, xx, xx + 1.6, z, z + 1.6, "#FFFFFF")
        c.front(8, xx + 0.2, xx + 1.4, z + 0.2, z + 1.4, GLASS_D)
    for y in (1.6, 5.0):
        c.side(9.5, y, y + 1.7, z, z + 1.6, "#FFFFFF")
        c.side(9.5, y + 0.2, y + 1.5, z + 0.2, z + 1.4, GLASS_D)
rows = (
    ("Attic", "0.20", "0.10", (5, 4, 9.6)),
    ("Walls", "0.42", "0.24", (3.5, 8, 3.6)),
    ("Windows", "2.22", "0.90", (7.6, 8, 5.0)),
    ("Ground floor", "0.63", "0.37", (9.5, 8, 0)),
)
for i, (name, old, new, _) in enumerate(rows):
    y = 208 + i * 13
    c.text(490, y, name, 8, weight=700)
    c.text(577, y, old, 8, anchor="end")
    c.path(f"M583,{y - 2.8} h13", INK, 0.8, arrow=True)
    c.text(619, y, new, 8, TEAL_D, 700, "end")
    c.path(f"M490,{y + 3.6} H640", RULE, 0.5)
c.text(577, 195, "Existing", 7.5, SOFT, anchor="end")
c.text(600, 186, "Standard", 7.5, TEAL_D)
c.text(600, 195, "renovation", 7.5, TEAL_D)

# 6 Archetypes ------------------------------------------------------------
T = 296
c.rect(14, T, 652, 146, PANEL, rx=6)
c.step(6, 24, T + 20, "Building archetypes")
c.text(162, T + 20, "76 configurations, used across three climate zones", 7.5, SOFT)
gx, gy, cw, ch = 96, T + 46, 44, 20
for i, era in enumerate(
    (
        "to 1960",
        "1961–1975",
        "1976–1985",
        "1986–1995",
        "1996–2005",
        "2006–2021",
        "from 2022",
    )
):
    c.text(
        gx + i * cw + 18,
        gy - 6,
        era,
        7.5,
        INK if i == 1 else SOFT,
        700 if i == 1 else 400,
        "middle",
    )
for r, kind in enumerate(("Single-family", "Multi-family", "Office", "School")):
    y = gy + r * ch
    c.text(gx - 8, y + 11, kind, 8, INK, 700 if r == 1 else 400, "end")
    for i in range(7):
        xx = gx + i * cw
        for k, colour in enumerate(
            (OCHRE_L, "#5FA39C", TEAL_D) if i < 6 else (GLASS_D,)
        ):
            c.rect(
                xx + k * 12.4 + (0 if i < 6 else 12.4), y + 2, 11, 11, colour, rx=1.5
            )
        if (r, i) == (1, 1):
            c.rect(xx - 3, y - 1, 41.5, 17, "none", INK, 1.4, 3)
for px, colour, s in (
    (96, OCHRE_L, "Existing"),
    (148, "#5FA39C", "Standard renovation"),
    (238, TEAL_D, "Advanced renovation"),
    (330, GLASS_D, "New build"),
):
    c.rect(px, T + 128, 7, 7, colour, rx=1)
    c.text(px + 10, T + 134.5, s, 7.5, SOFT)
c.path(f"M414,{T + 14} V{T + 132}", RULE, 0.8)
c.text(428, T + 20, "Each one also carries", 8.5, weight=700)
c.path(f"M430,{T + 52} h6 v-12 h7 v6 h8 v-10 h8 v16 h5", GLASS_D, 1.4)
c.path(f"M430,{T + 56} h36", RULE, 1)
c.item(476, T + 42, "Operating profile", ["People, setpoints, gains, hot water"])
c.fan(434, T + 64, 0.85)
c.item(476, T + 74, "Ventilation template", ["S, F, FT or FTX, with heat recovery"])
c.path(
    f"M430,{T + 102} h20 q6,0 6,-4 t-5,-3 M434,{T + 107} h26 M430,{T + 112} h15 q6,0 6,4 t-5,3",
    BLUE,
    1.4,
)
c.item(
    476,
    T + 105,
    "Airtightness and window share",
    ["Leakage and glazing by type and era"],
)

# Flow between the steps
c.path("M85,136 V145", INK, 1.1, arrow=True)
c.path("M160,200 H186", INK, 1.1, arrow=True)
c.path("M440,150 H478", INK, 1.1, arrow=True)
c.path(f"M577,256 V{T - 2}", INK, 1.1, arrow=True)
c.save(sys.argv[1])
