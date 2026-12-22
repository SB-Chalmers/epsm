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

# The boxes share the platform figure's grid: four columns, equal gaps and margins
GAP = 12
WIDE = (680.3 - 5 * GAP) / 4
COLUMNS = [GAP + i * (WIDE + GAP) for i in range(4)]
T, LOW = 310, 453.5 - 310 - GAP
HALF = (T - 3 * GAP) / 2
for px, top, wide, tall in (
    (COLUMNS[0], GAP, WIDE, HALF),
    (COLUMNS[0], 2 * GAP + HALF, WIDE, HALF),
    (COLUMNS[3], GAP, WIDE, T - 2 * GAP),
    (COLUMNS[0], T, 3 * WIDE + 2 * GAP, LOW),
    (COLUMNS[3], T, WIDE, LOW),
):
    c.rect(px, top, wide, tall, PANEL, rx=6)

# 1 Data ------------------------------------------------------------------
c.step(1, 20, 31, "Gather the data")
c.path("M34,47 a3.5,3.5 0 0 1 7,0 v14 a6.5,6.5 0 1 1 -7,0 z", INK, 1.1, "#FFFFFF")
c.circle(37.5, 67, 4, BRICK)
c.path("M37.5,65 v-12", BRICK, 2.2)
c.item(62, 54, "Heat values", ["How easily heat passes", "through a material"])
c.path("M25,84 h17 l7,7 v23 h-24 z", INK, 1.1, "#FFFFFF")
c.text(37, 104, "CO₂e", 7.5, weight=700, anchor="middle")
c.item(62, 93, "Climate values", ["Emissions caused by", "using a material"])
c.text(20, 129, "From Boverket, TABULA, standards", 7.5, SOFT)
c.text(20, 138, "and product declarations", 7.5, SOFT)

# 2 Materials -------------------------------------------------------------
c.step(2, 20, 180, "Describe materials")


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


block(24, 189, "#C46B4D", "#DB8E72", "#A9553A", "Brick", "brick")
block(98, 189, "#D2A877", "#E4C49D", "#B2875A", "Timber", "wood")
block(24, 231, YELLOW, "#F8DA8D", "#D3A12F", "Stone wool", "wool")
block(98, 231, "#C3CDD1", "#DDE3E5", "#A9B6BC", "Concrete", "concrete")
c.text(20, 281, "How well each one insulates, stores", 7.5, SOFT)
c.text(20, 290, "heat and affects the climate", 7.5, SOFT)

# 3 One real wall, pulled apart -------------------------------------------
c.step(3, 187, 31, "Build up the wall")
c.text(
    207, 42, "A renovated apartment block from 1961–1975, outside to inside", 7.5, SOFT
)
c.view(262, 147, 9.2)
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

# Shearing layers: coloured bars along the foot of the wall, explained in a key
c.text(187, 235, "Shearing layers", 8.5, weight=700)
c.text(187, 244.5, "Parts that age at different speeds", 7.5, SOFT)
for k, (i, j, colour, name, words) in enumerate(
    (
        (0, 1, TEAL, "New skin", "added in the renovation"),
        (2, 3, OCHRE_D, "Old skin", "the original outside"),
        (4, 4, GLASS_D, "Structure", "the frame, lasts longest"),
        (5, 5, BRICK, "Space", "indoors, changes most often"),
    )
):
    p = c.P(edges[i][0], D + 0.9)
    q = c.P(edges[j][1] + (0.5 if i == j else 0), D + 0.9)
    c.path(f"M{p[0]:.1f},{p[1]:.1f} L{q[0]:.1f},{q[1]:.1f}", colour, 4)
    y = 259 + 12 * k
    c.rect(187, y - 7.5, 9, 9, colour, rx=1.5)
    c.text(200, y, name, 8, weight=700)
    c.text(242, y, words, 7.5, SOFT)

# 4 Parts -----------------------------------------------------------------
c.step(4, COLUMNS[3] + 8, 31, "Assemble the building")
c.text(521, 47, "The U-value shows how fast heat", 7.5, SOFT)
c.text(521, 56, "leaks through. Lower is better", 7.5, SOFT)
c.view(587, 122, 5.6)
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
for px, name, colour in ((571, "Today", OCHRE), (609, "Renovated", TEAL)):
    c.rect(px, 217, 6.5, 6.5, colour, rx=1)
    c.text(px + 9, 223, name, 7.5, SOFT)
for i, (name, old, new) in enumerate(
    (
        ("Attic", "0.20", "0.10"),
        ("Walls", "0.42", "0.24"),
        ("Windows", "2.22", "0.90"),
        ("Ground floor", "0.63", "0.37"),
    )
):
    y = 237 + i * 13.5
    c.text(521, y, name, 8, weight=700)
    c.text(597, y, old, 8, anchor="end")
    c.text(637, y, new, 8, TEAL_D, 700, "end")
    c.path(f"M521,{y + 4} H660", RULE, 0.5)
c.text(521, 291, "U-values in W/(m²K)", 7.5, SOFT)

# 5 Archetypes ------------------------------------------------------------
c.step(5, 20, T + 19, "Sort into typical buildings")
c.text(
    202, T + 15, "An archetype is a typical building of its kind and age.", 7.5, SOFT
)
c.text(202, T + 24, "EPSM has 76 to start from", 7.5, SOFT)
gx, gy, cw, ch = 96, T + 47, 57, 17.5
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
        gx + i * cw + 20,
        gy - 6,
        era,
        7.5,
        SOFT,
        anchor="middle",
    )
for r, kind in enumerate(("Houses", "Apartments", "Offices", "Schools")):
    y = gy + r * ch
    c.text(20, y + 10, kind, 8, INK)
    for i in range(7):
        xx = gx + i * cw
        colours = (OCHRE_L, "#5FA39C", TEAL_D) if i < 6 else (GLASS_D,)
        for k, colour in enumerate(colours):
            dx = k * 13.5 if i < 6 else 13.5
            c.rect(xx + dx, y + 1.5, 12, 11, colour, rx=1.5)
for px, colour, s in (
    (20, OCHRE_L, "Today"),
    (62, "#5FA39C", "Standard renovation"),
    (152, TEAL_D, "Advanced renovation"),
    (244, GLASS_D, "New build"),
):
    c.rect(px, T + 118.5, 7, 7, colour, rx=1)
    c.text(px + 10, T + 125, s, 7.5, SOFT)

# 6 Use, ventilation and airtightness -------------------------------------
c.step(6, COLUMNS[3] + 8, T + 19, "Add people and air")
c.path(f"M521,{T + 53} h5 v-11 h6 v5 h7 v-9 h7 v15 h5", GLASS_D, 1.4)
c.path(f"M521,{T + 57} h30", RULE, 1)
c.item(563, T + 42, "Daily use", ["When people are home", "and how warm they like it"])
c.fan(524, T + 68, 0.8)
c.item(563, T + 76, "Ventilation", ["How fresh air gets in"])
c.path(
    f"M521,{T + 109} h18 q6,0 6,-4 t-5,-3 M524,{T + 114} h25"
    f" M521,{T + 119} h13 q6,0 6,4 t-5,3",
    BLUE,
    1.4,
)
c.item(563, T + 106, "Air leakage", ["How draughty it is, by", "building type and age"])
c.save(sys.argv[1])
