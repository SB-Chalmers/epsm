"""Draw the EPSM platform figure as an editable SVG. Usage: python draw_platform.py OUTPUT.svg"""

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
    SKY,
    SOFT,
    TEAL,
    TEAL_D,
    TEAL_L,
    YELLOW,
    Canvas,
)

c = Canvas("EPSM simulation platform")

# Scene -------------------------------------------------------------------
c.view(308, 84, 7.9)
c.box(0, 25, 3, 19, -0.9, 0, "#E6EDDF", "#C7D3BF", "#B4C3AC")
c.flat(0, 0, 25, 15.6, 17.8, "#F7F5EF")
a, b = c.P(0, 16.7), c.P(25, 16.7)
c.path(
    f"M{a[0]:.1f},{a[1]:.1f} L{b[0]:.1f},{b[1]:.1f}",
    "#C9C5B8",
    0.8,
    extra='stroke-dasharray="5 4"',
)
X0, X1, Y0, Y1, F, N = 3.5, 19.5, 5, 13, 3.7, 3
TOP, E_ = F * N, Y1 + 0.5
c.tree(1.7, 13.4, 0.75)
c.flat(0, X0 - 0.6, X1 + 0.6, Y0, Y1 + 0.8, "#CBD6C2")
c.side(X1, Y0, Y1, 0, TOP, "#F4F1EA")
c.o.append("<defs>")
for f in range(N):
    p = [
        (X1, Y0 + 0.35, f * F + 0.35),
        (X1, Y1 - 0.35, f * F + 0.35),
        (X1, Y1 - 0.35, (f + 1) * F),
        (X1, Y0 + 0.35, (f + 1) * F),
    ]
    c.o.append(f'<clipPath id="room{f}"><polygon points="{c.pts(p)}"/></clipPath>')
c.o.append("</defs>")
B = X1 - 1.5
for f, (wall, end) in enumerate(
    (("#F3DDB9", "#E9CB9B"), ("#D5E6E3", "#BFD8D4"), ("#F1D8CD", "#E6C2B3"))
):
    z, zt = f * F + 0.35, (f + 1) * F
    c.o.append(f'<g clip-path="url(#room{f})">')
    c.side(B, Y0, Y1, z, zt, wall)
    c.front(Y0 + 0.35, B, X1, z, zt, end)
    c.flat(z, B, X1, Y0, Y1, "#C99C6B")
    if f == 0:  # people and a radiator
        for i in range(7):
            c.side(
                B + 0.12,
                6.4 + i * 0.36,
                6.66 + i * 0.36,
                z + 0.4,
                z + 1.7,
                "#FFFFFF",
                stroke="#8E9BA2",
                sw=0.4,
            )
        c.box(18.4, 19.1, 9.8, 12.2, z, z + 0.7, "#5D8FA8", "#3F6F88", "#4A7C95")
        c.box(18.3, 18.5, 9.8, 12.2, z + 0.7, z + 1.5, "#6FA0B8", "#3F6F88", "#5D8FA8")
        c.person(19.1, 9.2, z, BRICK, 0.95)
        c.person(19.1, 11.4, z + 0.3, TEAL_D, 0.85)
    elif f == 1:  # hot water
        c.box(18.4, 19.4, 6.0, 8.6, z, z + 0.25, "#FFFFFF", "#D8E1E4", "#C3CDD1")
        a, b = c.P(18.9, 7.2, z + 3.0)
        c.path(f"M{a + 7:.1f},{b + 21:.1f} V{b:.1f} q0,-3 -4,-2.2 l-3,1.6", INK, 1.1)
        c.path(f"M{a - 4:.1f},{b + 2.4:.1f} l5,-3.4 l1.6,3 z", "none", 0, INK)
        for i in range(3):
            c.path(
                f"M{a - 3.4 + i * 2.6:.1f},{b + 6 - i:.1f} l-1,4 m-0.6,3 l-1,4", BLUE, 1
            )
        c.box(18.5, 19.2, 10.2, 11.6, z + 0.9, z + 1.2, "#FFFFFF", "#D8E1E4", "#C3CDD1")
    else:  # lights and appliances
        a, b = c.P(18.8, 8.6, zt)
        c.path(f"M{a:.1f},{b:.1f} v6", INK, 0.9)
        c.path(
            f"M{a - 6:.1f},{b + 18:.1f} L{a - 3:.1f},{b + 9:.1f} h6 L{a + 6:.1f},{b + 18:.1f} z",
            "none",
            0,
            "#FBE9B7",
        )
        c.circle(a, b + 8.4, 2.9, YELLOW, OCHRE_D, 0.6)
        c.box(
            18.3, 19.3, 10.2, 12.2, z + 0.9, z + 1.05, "#F6EFE2", "#D9C9A8", "#C9B78F"
        )
        for q in (10.3, 11.9):
            c.side(19.2, q, q + 0.14, z, z + 0.9, "#A88F63")
        c.side(18.6, 10.7, 11.8, z + 1.15, z + 1.95, GLASS_D)
        c.person(19.2, 9.6, z, "#5D6E9E", 0.95)
    c.end()
for f in range(N + 1):
    c.side(X1, Y0, Y1, max(f * F - 0.05, 0), min(f * F + 0.35, TOP + 0.35), "#8E9BA2")
for q in (Y0, Y1 - 0.35):
    c.side(X1, q, q + 0.35, 0, TOP + 0.35, "#8E9BA2")
# One building: the old wall runs the full length, and the new skin is going on.
# On each floor the insulation is one window ahead of the finished facade.
BAY, INS, INS_COLOUR = 2.6, Y1 + 0.28, "#F8E2A0"
c.front(Y1, X0, X1, 0, TOP + 0.35, OCHRE)
for x, z, w in ((3.8, 6.4, 1.1), (6.2, 7.2, 0.8), (6.0, 3.2, 1.3), (10.1, 10.6, 0.9)):
    c.front(Y1, x, x + w, z, z + 0.25, "#D39F50")
for f in range(N):
    z, zt = f * F, (f + 1) * F + (0.35 if f == N - 1 else 0)
    bare, clad = X0 + (f + 2) * BAY, X0 + (f + 3) * BAY
    c.front(INS, bare, X1, z, zt, INS_COLOUR)
    c.flat(zt, bare, X1, Y1, INS, "#FCF1CC")
    c.side(X1, Y1, INS, z, zt, YELLOW)
    c.front(E_, clad, X1, z, zt, TEAL)
    c.flat(zt, clad, X1, INS, E_, "#8FC2BC")
    c.side(X1, INS, E_, z, zt, TEAL_D)
for f in range(N):
    for i in range(6):
        z, x = f * F + 1.3, X0 + 0.55 + i * BAY
        if i < f + 2:
            if f or i != 1:
                c.front(Y1, x, x + 1.5, z, z + 1.7, "#F8EBD2")
                c.front(Y1, x + 0.14, x + 0.69, z + 0.14, z + 1.56, GLASS_D)
                c.front(Y1, x + 0.81, x + 1.36, z + 0.14, z + 1.56, GLASS_D)
            continue
        y = INS if i == f + 2 else E_
        c.front(y, x, x + 1.5, z, z + 1.7, "#FFFFFF")
        c.front(y, x + 0.14, x + 1.36, z + 0.14, z + 1.56, "#8CC3D6")
        c.face(
            [
                (x + 0.35, y, z + 0.14),
                (x + 0.65, y, z + 0.14),
                (x + 1.15, y, z + 1.56),
                (x + 0.85, y, z + 1.56),
            ],
            "#BFE0EA",
        )
c.front(Y1, X0 + BAY + 0.6, X0 + BAY + 2.0, 0, 2.6, "#7A4B2F")
c.flat(TOP + 0.35, X0, X1, Y0, Y1, "#C2B5A3")
# Dotted line between today and renovated: up the steps, then across the roof
line = []
for f in range(N):
    x = X0 + (f + 2) * BAY
    line += [(x, INS, f * F), (x, INS, (f + 1) * F)]
line[-1] = (x, INS, TOP + 0.35)
line.append((x, Y0, TOP + 0.35))
c.path(
    "M" + " L".join("{:.1f},{:.1f}".format(*c.P(*q)) for q in line),
    INK,
    1.5,
    extra='stroke-dasharray="0.1 3.2"',
)
c.box(4.8, 5.8, 7.0, 8.0, TOP + 0.35, TOP + 1.9, "#C98B6B", "#A7593B", "#8F4A30")
c.box(16.2, 18.6, 7.4, 9.2, TOP + 0.35, TOP + 1.7, "#F4F6F6", "#C3CDD1", "#A9B6BC")
for x, y in ((4.6, 10.8), (7.4, 10.8), (9.8, 9.8)):
    a, b = c.P(x, y, TOP + 0.9)
    c.path(f"M{a:.1f},{b:.1f} c-4,-4 4,-7 0,-11 c-3,-3 2,-6 1,-8", BRICK, 1.7)
c.box(15.8, 17.9, 14.2, 15.0, 0, 1.7, "#FFFFFF", "#EDF1F2", "#C3CDD1")
a, b = c.P(16.5, 15.0, 0.85)
c.o.append(f'<ellipse cx="{a:.1f}" cy="{b:.1f}" rx="4" ry="5.2" fill="{GLASS_D}"/>')
c.tree(22.8, 10.5, 0.8)
c.tree(9.5, 18.4, 0.7)
c.tree(23.2, 18.2, 0.8)
c.person(5.2, 14.6, 0, "#5D6E9E", 0.85)
# Air leaking at the old facade
a, b = c.P(X0, Y1, 5.3)
c.path(
    f"M{a - 28:.1f},{b - 4:.1f} h15 q5,0 5,-4 t-4,-3 M{a - 24:.1f},{b + 1:.1f} h19 M{a - 28:.1f},{b + 6:.1f} h12 q5,0 5,4 t-4,3",
    BLUE,
    1.3,
)
c.text(a - 6, b - 16, "Air leakage", 8, weight=700, anchor="end")

# What happens indoors
for f, head, sub in (
    (2, "Internal gains", ("Heat from lights", "and appliances")),
    (1, "Hot water", ("Heated too, but", "not counted here")),
    (0, "Use profiles", ("When people are", "home and active")),
):
    a, b = c.P(X1, Y0 + 0.9, f * F + 2.2)
    c.leader(438, b - 1, a, b)
    c.text(441, b - 3, head, 8, weight=700)
    for i, words in enumerate(sub):
        c.text(441, b + 6 + 9 * i, words, 7.5, SOFT)
a, b = c.P(15.5, 8.4, TOP + 1.7)
c.leader(a + 22, 28, *c.P(17.4, 8.0, TOP + 1.7))
c.text(a + 25, 27, "Ventilation", 8, weight=700)
for i, words in enumerate(
    ("How fresh air gets in: through vents,", "or by fans that can also save heat")
):
    c.text(a + 25, 36 + 9 * i, words, 7.5, SOFT)
for i, s in enumerate(("S", "F", "FT", "FTX")):
    c.rect(a + 25 + i * 21, 51, 19, 11, (OCHRE_L, OCHRE_L, SKY, TEAL_L)[i], rx=5.5)
    c.text(a + 34.5 + i * 21, 59.2, s, 7.5, weight=700, anchor="middle")

# Today and Renovated match the bars in step 6
for y, words, colour in (
    (248, "Today", OCHRE),
    (263, "New insulation", INS_COLOUR),
    (278, "Renovated", TEAL),
):
    c.rect(188, y, 9, 9, colour, rx=1.5)
    c.text(201, y + 7.8, words, 8, weight=700)

# All six boxes share one grid: equal widths, equal gaps, equal outer margins
GAP = 12
WIDE = (680.3 - 5 * GAP) / 4
COLUMNS = [GAP + i * (WIDE + GAP) for i in range(4)]
T, LOW = 310, 453.5 - 310 - GAP
for px, top, tall in [(COLUMNS[i], GAP, T - 2 * GAP) for i in (0, 3)] + [
    (px, T, LOW) for px in COLUMNS
]:
    c.rect(px, top, WIDE, tall, PANEL, rx=6)

# 1 Inputs ----------------------------------------------------------------
c.step(1, 20, 31, "Describe the building")
c.at(20, 49, 1)
c.path("M2,6 L32,0 L37,20 L23,22 L25,30 L6,33 z", INK, 1.1, SKY)
c.end()
c.item(
    64,
    59,
    "Shape",
    [
        "The outline and height of",
        "the building. They decide",
        "how much heat can escape",
    ],
)
c.layers(20, 115, 0.95)
c.item(
    64,
    125,
    "Constructions",
    [
        "What the walls, roof and",
        "floors are made of, and how",
        "well they keep heat in",
    ],
)
c.rect(20, 183, 38, 25, SKY, INK, 1)
c.rect(28, 190, 22, 11, TEAL_L, INK, 0.8)
c.path("M20,183 l8,7 M58,183 l-8,7 M20,208 l8,-7 M58,208 l-8,-7", INK, 0.7)
c.item(
    64, 191, "Thermal zones", ["Parts of the building that", "share one temperature"]
)
c.weather(21, 248, 1)
c.item(
    64,
    257,
    "Weather",
    ["Sun, wind and outdoor", "temperature for every", "hour of a year"],
)

# 2 Renovations -----------------------------------------------------------
x = 523
c.step(2, COLUMNS[3] + 8, 31, "Choose renovations")
c.layers(x, 45, 0.85)
c.item(x + 44, 55, "Envelope", ["Insulation in walls,", "attic and floors"])
c.window(x + 3, 86, 0.9)
c.item(x + 44, 97, "Windows", ["New windows that let", "less heat out"])
c.fan(x + 2, 128, 0.9)
c.item(x + 44, 139, "Ventilation", ["Reuses heat from the", "air going out"])
c.heat_pump(x - 2, 170, 0.92)
c.item(x + 44, 181, "Heat pump", ["Draws heat from the", "outdoor air"])
c.text(x, 220, "All at once, or in stages", 8, weight=700)
# Two alternative plans branch from the same building
for y, stages in (
    (232, ((0, "2027", "Envelope and heat pump"),)),
    (269, ((0, "2027", "Envelope"), (56, "2035", "Heat pump"))),
):
    c.path(
        f"M{x + 5},250 C{x + 17},250 {x + 13},{y} {x + 27},{y} H{x + 135}",
        INK,
        1.2,
        arrow=True,
    )
    for dx, year, what in stages:
        c.circle(x + 36 + dx, y, 4.2, TEAL, INK, 0.9)
        c.text(x + 31 + dx, y + 13, year, 8, weight=700)
        c.text(x + 31 + dx, y + 22, what, 7.5, SOFT)
c.circle(x + 5, 250, 4.2, OCHRE, INK, 0.9)

# Lower band --------------------------------------------------------------
c.step(3, 20, T + 19, "Simulate the year")
for px, head, sub in (
    (20, "RC model", ("Simplified and", "fast, for many", "buildings")),
    (95.1, "EnergyPlus", ("Detailed, for", "a closer look")),
):
    c.rect(px, T + 30, 64, 90, "#FFFFFF", INK if px == 20 else RULE, 1, 4)
    c.text(px + 32, T + 86, head, 8.5, weight=700, anchor="middle")
    for i, s in enumerate(sub):
        c.text(px + 32, T + 97 + 9 * i, s, 7.5, SOFT, anchor="middle")
c.text(89.5, T + 76, "or", 7.5, SOFT, 700, "middle")
c.path(
    f"M27,{T + 50} h7 l2.5,-6 l5,12 l5,-12 l5,12 l2.5,-6 h23 M66,{T + 50} v7 M66,{T + 61} v9",
    GLASS_D,
    1.4,
)
c.path(f"M60,{T + 57} h12 M60,{T + 61} h12 M62,{T + 70} h8", GLASS_D, 1.4)
c.path(f"M111,{T + 71} v-20 l16,-11 l16,11 v20 z", GLASS_D, 1.4)
c.bolt(120, T + 47, 0.75)

c.step(4, COLUMNS[1] + 8, T + 19, "Get the energy use")
c.radiator(189, T + 32, 0.85)
c.item(
    227,
    T + 40,
    "Heating",
    ["The energy it takes to", "keep rooms warm all", "through the year"],
)
c.fan(189, T + 82, 0.85)
c.item(227, T + 90, "Fans", ["Electricity that moves", "air through the building"])

c.step(5, COLUMNS[2] + 8, T + 19, "Add impact and cost")
c.at(357, T + 32, 1)
c.path("M0,0 h20 l9,9 v25 h-29 z", INK, 1.1, "#FFFFFF")
c.path("M20,0 v9 h9", INK, 1.1)
c.text(14.5, 23, "CO₂e", 8.5, weight=700, anchor="middle")
c.end()
c.item(
    395,
    T + 40,
    "Climate impact",
    ["Emissions from energy,", "and from materials from", "production to disposal"],
)
c.coins(358, T + 87, 1)
c.item(
    395, T + 90, "Life-cycle cost", ["What it costs to buy,", "run and replace things"]
)

c.step(6, COLUMNS[3] + 8, T + 19, "Compare")
# Sample building multi-family-1950s: baseline and "Envelope, then heat pump"
for i, (name, unit, old, new, form) in enumerate(
    (
        ("Energy", "kWh/m², yr", 98.1, 29.0, "%.0f"),
        ("Climate", "t CO₂e", 927.4, 470.3, "%.0f"),
        ("Cost", "MSEK", 12.38, 17.22, "%.1f"),
    )
):
    y = T + 28 + i * 22
    c.text(523, y + 7, name, 8, weight=700)
    c.text(523, y + 16, unit, 7.5, SOFT)
    for k, (value, colour) in enumerate(((old, OCHRE), (new, TEAL))):
        width = 74 * value / max(old, new)
        c.rect(567, y + k * 9, width, 7.5, colour, rx=1)
        c.text(567 + width + 3, y + k * 9 + 6.4, form % value, 7.5, weight=700)
for px, s, colour in ((567, "Today", OCHRE), (602, "Renovated", TEAL)):
    c.rect(px, T + 94, 6.5, 6.5, colour, rx=1)
    c.text(px + 9, T + 100, s, 7.5, SOFT)
c.text(523, T + 113, "Climate and cost: 2027 to 2076", 7.5, SOFT)
c.text(523, T + 122, "Inputs are saved with every run", 7.5, SOFT)

c.save(sys.argv[1])
