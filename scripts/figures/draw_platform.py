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
c.view(318, 84, 7.9)
c.box(0, 25, 3, 19, -0.9, 0, "#E6EDDF", "#C7D3BF", "#B4C3AC")
c.flat(0, 0, 25, 15.6, 17.8, "#F7F5EF")
a, b = c.P(0, 16.7), c.P(25, 16.7)
c.path(
    f"M{a[0]:.1f},{a[1]:.1f} L{b[0]:.1f},{b[1]:.1f}",
    "#C9C5B8",
    0.8,
    extra='stroke-dasharray="5 4"',
)
X0, XM, X1, Y0, Y1, F, N = 3.5, 11.5, 19.5, 5, 13, 3.7, 3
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
c.front(Y1, X0, XM, 0, TOP + 0.35, OCHRE)
for x, z, w in ((3.8, 6.4, 1.1), (6.2, 7.2, 0.8), (9.0, 3.2, 1.3), (10.1, 10.6, 0.9)):
    c.front(Y1, x, x + w, z, z + 0.25, "#D39F50")
c.flat(TOP + 0.35, XM, X1, Y1, E_, "#8FC2BC")
c.front(E_, XM, X1, 0, TOP + 0.35, TEAL)
c.side(X1, Y1, E_, 0, TOP + 0.35, YELLOW)
for f in range(N):
    for i in range(3):
        z, x = f * F + 1.3, X0 + 0.7 + i * 2.5
        if f or i != 1:
            c.front(Y1, x, x + 1.4, z, z + 1.7, "#F8EBD2")
            c.front(Y1, x + 0.14, x + 0.64, z + 0.14, z + 1.56, GLASS_D)
            c.front(Y1, x + 0.76, x + 1.26, z + 0.14, z + 1.56, GLASS_D)
        x = XM + 0.65 + i * 2.5
        c.front(E_, x, x + 1.7, z - 0.15, z + 1.85, "#FFFFFF")
        c.front(E_, x + 0.14, x + 1.56, z - 0.01, z + 1.71, "#8CC3D6")
        c.face(
            [
                (x + 0.4, E_, z),
                (x + 0.75, E_, z),
                (x + 1.35, E_, z + 1.7),
                (x + 1.0, E_, z + 1.7),
            ],
            "#BFE0EA",
        )
c.front(Y1, X0 + 3.2, X0 + 4.6, 0, 2.6, "#7A4B2F")
c.flat(TOP + 0.35, X0, XM, Y0, Y1, "#A9937A")
c.flat(TOP + 0.35, XM, X1, Y0, Y1, "#DCE6E5")
c.box(4.8, 5.8, 7.0, 8.0, TOP + 0.35, TOP + 1.9, "#C98B6B", "#A7593B", "#8F4A30")
c.box(14.2, 16.8, 8.0, 9.8, TOP + 0.35, TOP + 1.7, "#F4F6F6", "#C3CDD1", "#A9B6BC")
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
    (2, "Internal gains", ("Heat given off by", "lights and appliances")),
    (1, "Hot water", ("Heated too, but", "counted separately")),
    (0, "Use profiles", ("How people use the", "building, hour by hour")),
):
    a, b = c.P(X1, Y0 + 0.9, f * F + 2.2)
    c.leader(448, b - 1, a, b)
    c.text(451, b - 3, head, 8, weight=700)
    for i, words in enumerate(sub):
        c.text(451, b + 6 + 9 * i, words, 7.5, SOFT)
a, b = c.P(15.5, 8.4, TOP + 1.7)
c.leader(a + 22, 28, a + 4, b)
c.text(a + 25, 27, "Ventilation", 8, weight=700)
c.text(a + 25, 53, "How fresh air gets in. FTX", 7.5, SOFT)
c.text(a + 25, 62, "also recovers heat from the old air", 7.5, SOFT)
for i, s in enumerate(("S", "F", "FT", "FTX")):
    c.rect(a + 25 + i * 21, 32, 19, 11, (OCHRE_L, OCHRE_L, SKY, TEAL_L)[i], rx=5.5)
    c.text(a + 34.5 + i * 21, 40.2, s, 7.5, weight=700, anchor="middle")

# 1 Inputs ----------------------------------------------------------------
c.step(1, 14, 24, "Describe the building")
c.at(16, 42, 1)
c.path("M2,6 L32,0 L37,20 L23,22 L25,30 L6,33 z", INK, 1.1, SKY)
c.end()
c.item(
    62,
    52,
    "Shape",
    [
        "The outline and height of the",
        "building. They decide how much",
        "surface can lose heat",
    ],
)
c.layers(17, 98, 0.95)
c.item(
    62,
    110,
    "Constructions",
    [
        "What the walls, roof and",
        "floors are made of, and how",
        "well they keep heat in",
    ],
)
c.rect(16, 158, 38, 25, SKY, INK, 1)
c.rect(24, 165, 22, 11, TEAL_L, INK, 0.8)
c.path("M16,158 l8,7 M54,158 l-8,7 M16,183 l8,-7 M54,183 l-8,-7", INK, 0.7)
c.item(
    62, 166, "Thermal zones", ["Parts of the building that", "share one temperature"]
)
c.weather(18, 218, 1)
c.item(
    62,
    228,
    "Weather",
    ["Sun, wind and outdoor", "temperature for every", "hour of a year"],
)

# 2 Renovations -----------------------------------------------------------
x = 540
c.step(2, x - 6, 24, "Choose renovations")
c.layers(x, 42, 0.85)
c.item(x + 44, 54, "Envelope", ["Insulation in walls,", "attic and floors"])
c.window(x + 3, 84, 0.9)
c.item(x + 44, 96, "Windows", ["New windows that let", "less heat out"])
c.fan(x + 2, 124, 0.9)
c.item(x + 44, 136, "Ventilation", ["Reuses heat from the", "air going out"])
c.heat_pump(x - 2, 167, 0.92)
c.item(x + 44, 178, "Heat pump", ["Draws heat from the", "outdoor air"])
c.text(x, 222, "All at once, or in stages", 8, weight=700)
c.path(f"M{x},236 H{x + 122}", INK, 1, arrow=True)
for dx, year, what in ((20, "2027", "Envelope"), (88, "2035", "Heat pump")):
    c.circle(x + dx, 236, 4.2, TEAL, INK, 0.9)
    c.text(x + dx, 250, year, 8, weight=700, anchor="middle")
    c.text(x + dx, 259, what, 7.5, SOFT, anchor="middle")

# Lower band --------------------------------------------------------------
T, HH = 312, 133
panels = ((14, 176), (202, 146), (360, 158), (530, 136))
for px, pw in panels:
    c.rect(px, T, pw, HH, PANEL, rx=6)
for (px, pw), (nx, _) in zip(panels, panels[1:]):
    c.path(f"M{px + pw + 1},{T + 72} H{nx - 1}", INK, 1.2, arrow=True)
c.step(3, 22, T + 19, "Simulate the year")
for px, head, sub in (
    (22, "RC model", ("A simplified model,", "fast enough for", "many buildings")),
    (110, "EnergyPlus", ("A detailed model", "for a closer look")),
):
    c.rect(px, T + 30, 72, 90, "#FFFFFF", INK if px == 22 else RULE, 1, 4)
    c.text(px + 36, T + 86, head, 8.5, weight=700, anchor="middle")
    for i, s in enumerate(sub):
        c.text(px + 36, T + 97 + 9 * i, s, 7.5, SOFT, anchor="middle")
c.text(102, T + 76, "or", 8, SOFT, 700, "middle")
c.path(
    f"M33,{T + 50} h7 l2.5,-6 l5,12 l5,-12 l5,12 l2.5,-6 h23 M72,{T + 50} v7 M72,{T + 61} v9",
    GLASS_D,
    1.4,
)
c.path(f"M66,{T + 57} h12 M66,{T + 61} h12 M68,{T + 70} h8", GLASS_D, 1.4)
c.path(f"M130,{T + 71} v-20 l16,-11 l16,11 v20 z", GLASS_D, 1.4)
c.bolt(139, T + 47, 0.75)

c.step(4, 210, T + 19, "Energy")
c.radiator(214, T + 38, 0.85)
c.fan(303, T + 38, 0.85)
c.text(227, T + 76, "Heating", 8, weight=700, anchor="middle")
c.text(316, T + 76, "Fans", 8, weight=700, anchor="middle")
c.path(f"M227,{T + 81} v11", INK, 1, arrow=True)
c.path(f"M316,{T + 81} v11", INK, 1, arrow=True)
c.path(
    f"M244,{T + 81} L300,{T + 92}",
    INK,
    0.8,
    arrow=True,
    extra='stroke-dasharray="2.5 2"',
)
c.rect(208, T + 95, 72, 25, "#F3D5CB", rx=4)
c.text(244, T + 106, "District heat", 7.5, weight=700, anchor="middle")
c.text(244, T + 115, "or fuel", 7.5, SOFT, anchor="middle")
c.rect(286, T + 95, 56, 25, "#FBE9B7", rx=4)
c.text(314, T + 110, "Electricity", 7.5, weight=700, anchor="middle")

c.step(5, 368, T + 19, "Climate and cost")
c.at(372, T + 32, 1)
c.path("M0,0 h20 l9,9 v25 h-29 z", INK, 1.1, "#FFFFFF")
c.path("M20,0 v9 h9", INK, 1.1)
c.text(14.5, 23, "CO₂e", 8.5, weight=700, anchor="middle")
c.end()
c.item(
    410,
    T + 40,
    "Climate impact",
    ["Emissions from energy,", "and from materials from", "production to disposal"],
)
c.coins(374, T + 87, 1)
c.item(
    410, T + 90, "Life-cycle cost", ["What it costs to buy,", "run and replace things"]
)

c.step(6, 538, T + 19, "Compare")
# Sample building multi-family-1950s: baseline and "Envelope, then heat pump"
for i, (name, unit, old, new, form) in enumerate(
    (
        ("Energy", "kWh/m², yr", 98.1, 29.0, "%.0f"),
        ("Climate", "t CO₂e", 927.4, 470.3, "%.0f"),
        ("Cost", "MSEK", 12.38, 17.22, "%.1f"),
    )
):
    y = T + 29 + i * 23
    c.text(540, y + 7, name, 8, weight=700)
    c.text(540, y + 16, unit, 7.5, SOFT)
    for k, (value, colour) in enumerate(((old, OCHRE), (new, TEAL))):
        width = 55 * value / max(old, new)
        c.rect(582, y + k * 9, width, 7.5, colour, rx=1)
        c.text(582 + width + 3, y + k * 9 + 6.4, form % value, 7.5, weight=700)
for px, s, colour in ((582, "Today", OCHRE), (616, "Renovated", TEAL)):
    c.rect(px, T + 97.5, 6.5, 6.5, colour, rx=1)
    c.text(px + 9, T + 103.5, s, 7.5, SOFT)
c.text(540, T + 118, "Climate and cost: 2027 to 2076", 7.5, SOFT)
c.text(540, T + 128, "Inputs are saved with every run", 7.5, SOFT)

# Materials reach the climate and cost step without passing the simulation
c.path(f"M{x + 61},266 V290 H439 V{T - 2}", TEAL_D, 1.4, arrow="green")
c.rect(462, 284, 74, 12, "#FFFFFF")
c.text(499, 293, "Material quantities", 7.5, TEAL_D, 700, "middle")
# Inputs and renovations act on the building; building and weather enter the simulation
c.path("M160,176 H203", INK, 1.2, arrow=True)
c.path("M528,222 H440", INK, 1.2, arrow=True)
c.path(f"M36,262 V{T - 2}", INK, 1.2, arrow=True)
c.path(f"M262,212 V284 H130 V{T - 2}", INK, 1.2, arrow=True)
c.save(sys.argv[1])
