"""Shared drawing helpers: isometric solids, icons and text. One unit is one point."""

INK, SOFT, RULE, PANEL = "#22313A", "#55646D", "#C9D1D5", "#F3F6F5"
OCHRE, OCHRE_D, OCHRE_L = "#E3B062", "#BE8A3E", "#F1D3A0"
TEAL, TEAL_D, TEAL_L = "#3E8E88", "#2B6B67", "#CFE4E0"
BRICK, YELLOW, GLASS_D, SKY, BLUE = (
    "#C5573B",
    "#F2C14E",
    "#33505E",
    "#C4DAE3",
    "#5D9BB5",
)


class Canvas:
    def __init__(self, title, w=680.3, h=453.5):
        self.w, self.h, self.o = w, h, []
        self.view(0, 0, 10)
        self.o.append(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w * 25.4 / 72:.1f}mm" height="{h * 25.4 / 72:.1f}mm" '
            f'viewBox="0 0 {w} {h}" font-family="Arial, Helvetica, sans-serif"><title>{title}</title>'
        )
        for name, colour in (("ink", INK), ("green", TEAL_D)):
            self.o.append(
                f'<defs><marker id="arrow-{name}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" '
                f'markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="{colour}"/></marker></defs>'
            )
        self.o.append(f'<rect width="{w}" height="{h}" fill="#FFFFFF"/>')

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(self.o + ["</svg>"]) + "\n")

    # Isometric view: x runs right and down, y runs left and down, z runs up
    def view(self, ox, oy, s):
        self.ox, self.oy, self.s = ox, oy, s

    def P(self, x, y, z=0):
        return self.ox + (x - y) * 0.866 * self.s, self.oy + (
            x + y
        ) * 0.5 * self.s - z * self.s

    def pts(self, points):
        return " ".join("%.1f,%.1f" % self.P(*p) for p in points)

    def face(self, points, fill, stroke="none", sw=0.5):
        self.o.append(
            f'<polygon points="{self.pts(points)}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"/>'
        )

    def front(self, y, x0, x1, z0, z1, fill, **k):
        self.face([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], fill, **k)

    def side(self, x, y0, y1, z0, z1, fill, **k):
        self.face([(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)], fill, **k)

    def flat(self, z, x0, x1, y0, y1, fill, **k):
        self.face([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], fill, **k)

    def box(self, x0, x1, y0, y1, z0, z1, top, left, right, **k):
        self.flat(z1, x0, x1, y0, y1, top, **k)
        self.front(y1, x0, x1, z0, z1, left, **k)
        self.side(x1, y0, y1, z0, z1, right, **k)

    # Flat shapes
    def path(self, d, stroke=INK, sw=1, fill="none", arrow=False, extra=""):
        end = (
            f' marker-end="url(#arrow-{"ink" if arrow is True else arrow})"'
            if arrow
            else ""
        )
        self.o.append(
            f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"{end} {extra}/>'
        )

    def circle(self, x, y, r, fill, stroke="none", sw=1):
        self.o.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
        )

    def rect(self, x, y, w, h, fill, stroke="none", sw=0.8, rx=0):
        self.o.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
        )

    def text(self, x, y, s, size=7.5, fill=INK, weight=400, anchor="start"):
        self.o.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{s}</text>'
        )

    def step(self, n, x, y, s):
        self.circle(x + 7.5, y - 4, 7.5, INK)
        self.text(x + 7.5, y - 0.7, n, 9.5, "#FFFFFF", 700, "middle")
        self.text(x + 20, y, s, 11, weight=700)

    def item(self, x, y, head, lines=(), size=8.5):
        self.text(x, y, head, size, weight=700)
        for i, s in enumerate(lines):
            self.text(x, y + 10 + 9 * i, s, 7.5, SOFT)

    def leader(self, x0, y0, x1, y1):
        self.path(f"M{x0:.1f},{y0:.1f} L{x1:.1f},{y1:.1f}", INK, 0.6)
        self.circle(x1, y1, 1.7, "#FFFFFF", INK, 0.8)

    # Icons, placed by their upper left corner
    def at(self, x, y, k=1):
        self.o.append(f'<g transform="translate({x:.1f},{y:.1f}) scale({k})">')

    def end(self):
        self.o.append("</g>")

    def layers(self, x, y, k=1):
        self.at(x, y, k)
        for t, a, b, c in (
            (24, "#C3CDD1", "#A9B6BC", "#DDE3E5"),
            (16, YELLOW, "#D3A12F", "#F8DA8D"),
            (8, "#C99C6B", "#A97D4E", "#DDB98F"),
            (0, TEAL, TEAL_D, "#8FC2BC"),
        ):
            self.path(f"M0,{t + 8} h26 l12,-7 h-26 z", "none", 0, c)
            self.path(f"M0,{t + 8} h26 v6 h-26 z", "none", 0, a)
            self.path(f"M26,{t + 8} l12,-7 v6 l-12,7 z", "none", 0, b)
        self.end()

    def fan(self, x, y, k=1):
        self.at(x, y, k)
        self.rect(0, 0, 30, 30, "#FFFFFF", INK, 1.1, 4)
        self.circle(15, 15, 11.5, SKY)
        for a in (0, 90, 180, 270):
            self.o.append(
                f'<path transform="rotate({a} 15 15)" d="M15,14 C11,11 9,5 12.5,5 C17,5 20,9 17,13 Z" fill="{GLASS_D}"/>'
            )
        self.circle(15, 15, 2.4, "#FFFFFF")
        self.end()

    def radiator(self, x, y, k=1):
        self.at(x, y, k)
        for i in range(5):
            self.rect(i * 6.4, 9, 4.8, 20, "#FFFFFF", INK, 1.1, 1.8)
        self.path(
            "M6,5 c-3,-3 3,-4 0,-7 M15,5 c-3,-3 3,-4 0,-7 M24,5 c-3,-3 3,-4 0,-7",
            BRICK,
            1.5,
        )
        self.end()

    def weather(self, x, y, k=1):
        self.at(x, y, k)
        self.circle(13, 11, 8, YELLOW)
        self.path("M13,-1 v-3 M4,2 l-2,-2 M1,11 h-3 M22,2 l2,-2", YELLOW, 1.6)
        self.path(
            "M9,28 a6,6 0 0 1 0.5,-12 a9.5,9.5 0 0 1 18,-1.6 a7,7 0 0 1 1.7,13.6 z",
            "none",
            0,
            SKY,
        )
        self.path("M12,32 l-1.5,4 M20,32 l-1.5,4 M28,32 l-1.5,4", BLUE, 1.4)
        self.end()

    def window(self, x, y, k=1):
        self.at(x, y, k)
        self.rect(0, 0, 28, 30, "#FFFFFF", INK, 1.1, 1)
        self.rect(3, 3, 22, 24, "#8CC3D6")
        self.path("M7,27 L15,3 h5 L12,27 z", "none", 0, "#BFE0EA")
        self.path("M14,3 v24", "#FFFFFF", 1.8)
        self.end()

    def heat_pump(self, x, y, k=1):
        self.at(x, y, k)
        self.rect(0, 0, 38, 26, "#FFFFFF", INK, 1.1, 2)
        self.circle(13, 13, 9, GLASS_D)
        self.circle(13, 13, 2, "#FFFFFF")
        self.path("M27,8 h6 M27,12 h6 M27,16 h6 M27,20 h6", "#9AA7AE", 1.3)
        self.path("M5,26 v3 M33,26 v3", INK, 1.3)
        self.end()

    def bolt(self, x, y, k=1):
        self.at(x, y, k)
        self.path("M11,0 L0,15 h8 L5,27 L19,10 h-8 L15,0 z", OCHRE_D, 0.8, YELLOW)
        self.end()

    def coins(self, x, y, k=1):
        self.at(x, y, k)
        for t in (16, 10, 4):
            self.path(f"M0,{t} v5 a13,4 0 0 0 26,0 v-5", OCHRE_D, 0.8, YELLOW)
            self.o.append(
                f'<ellipse cx="13" cy="{t}" rx="13" ry="4" fill="#F8DA8D" stroke="{OCHRE_D}" stroke-width="0.8"/>'
            )
        self.end()

    def person(self, x, y, z, colour, k=1.0):
        a, b = self.P(x, y, z)
        self.path(
            f"M{a - 2.8 * k:.1f},{b:.1f} v{-7.5 * k} a{2.8 * k},{2.8 * k} 0 0 1 {5.6 * k},0 v{7.5 * k} z",
            "none",
            0,
            colour,
        )
        self.circle(a, b - 13 * k, 2.5 * k, "#8A5A3C")

    def tree(self, x, y, r=1.0):
        a, b = self.P(x, y)
        self.o.append(
            f'<ellipse cx="{a:.1f}" cy="{b:.1f}" rx="{8 * r}" ry="{4 * r}" fill="#B9CDB4"/>'
        )
        self.path(f"M{a:.1f},{b:.1f} v{-9 * r}", "#8B6B4A", 1.8 * r)
        self.circle(a, b - 15 * r, 8 * r, "#7FA88A")
        self.circle(a - 2.2 * r, b - 17.5 * r, 5 * r, "#98BC9F")
