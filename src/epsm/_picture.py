"""A still picture of a building's scene, drawn with matplotlib alone.

Surfaces that face away are left out and the rest are drawn from back to front, seen
from far away (parallel projection). That is enough for a figure; use the 3D view to
inspect a model.
"""

from __future__ import annotations

from math import cos, radians, sin

COLOURS = {
    "Wall": "#d9cfc1",
    "Roof": "#a8574a",
    "Window": "#4d7ea8",
    "Floor": "#b8b8b8",
}
LINE = "#4a4a4a"


def _camera(azimuth, elevation):
    """Unit vectors to the viewer, to the right and up in the picture."""
    a, e = radians(azimuth), radians(elevation)
    # Azimuth is a compass direction: 0 is north (+y) and 90 is east (+x).
    viewer = (sin(a) * cos(e), cos(a) * cos(e), sin(e))
    right = (-cos(a), sin(a), 0.0)
    up = (-sin(a) * sin(e), -cos(a) * sin(e), cos(e))
    return viewer, right, up


def _dot(one, other):
    return sum(a * b for a, b in zip(one, other, strict=True))


def _part(item):
    if item["kind"] == "opening":
        return "Window"
    if item["normal"][2] > 0.1:
        return "Roof"
    return "Floor" if item["normal"][2] < -0.9 else "Wall"


def _shade(colour, brightness):
    red, green, blue = (int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return tuple(min(1.0, value * brightness) for value in (red, green, blue))


def _plane(item):
    """Roof faces with the same key are pieces of one flat or sloping roof."""
    normal = tuple(round(value, 3) for value in item["normal"])
    return (*normal, round(_dot(item["normal"], item["vertices"][0]), 2))


def _roof_outlines(items, project):
    """The outline of each roof plane, without the lines between its pieces."""
    from shapely import Polygon, union_all

    planes = {}
    for item in items:
        if _part(item) == "Roof":
            planes.setdefault(_plane(item), []).append(Polygon(project(item)))
    return {
        plane: union_all(pieces, grid_size=1e-4).boundary.buffer(1e-3)
        for plane, pieces in planes.items()
    }


def draw(scene, *, azimuth, elevation, ax, title=None, legend=True):
    """Draw the outside of ``scene`` into a matplotlib axis."""
    from matplotlib.patches import Patch, Polygon
    from shapely import LinearRing, get_coordinates, get_parts

    if ax.name == "3d":
        raise ValueError(
            "plot() draws a flat picture, so give it an ordinary axis, without "
            "projection='3d'; azimuth= and elevation= turn the building"
        )

    viewer, right, up = _camera(azimuth, elevation)
    outside = {
        item["id"]: item
        for item in scene["objects"]
        if item["kind"] == "surface" and item["boundary"] == "Outdoors"
    }
    visible = []
    for item in scene["objects"]:
        # A window is drawn right after the wall it is in.
        wall = outside.get(item["parent"] if item["kind"] == "opening" else item["id"])
        if wall is None or _dot(item["normal"], viewer) <= 1e-6:
            continue
        corners = wall["vertices"]
        depth = sum(_dot(corner, viewer) for corner in corners) / len(corners)
        visible.append((depth, item["kind"] == "opening", item["id"], item))

    def project(item):
        return [(_dot(p, right), _dot(p, up)) for p in item["vertices"]]

    outlines = _roof_outlines([item for *_, item in visible], project)
    parts = []
    for _, is_window, _, item in sorted(visible, key=lambda entry: entry[:3]):
        part = _part(item)
        parts.append(part)
        # Light from the upper left of the viewer tells the walls apart.
        light = _dot(item["normal"], [v - 0.5 * r for v, r in zip(viewer, right)])
        face = _shade(COLOURS[part], 0.78 + 0.22 * max(0.0, min(1.0, light)))
        corners = project(item)
        # One order for faces and lines, so a nearer wall covers a roof's outline.
        order = 1 + len(parts) / 1000
        ax.add_patch(
            Polygon(
                corners,
                facecolor=face,
                edgecolor=face if part == "Roof" else LINE,
                linewidth=0.4 if is_window else 0.7,
                joinstyle="round",
                zorder=order,
            )
        )
        if part == "Roof":
            edges = LinearRing(corners).intersection(outlines[_plane(item)])
            for edge in get_parts(edges):
                x, y = get_coordinates(edge).T
                ax.plot(x, y, color=LINE, linewidth=0.7, zorder=order)
    ax.autoscale_view()
    ax.set_aspect("equal")
    ax.set_axis_off()
    if title:
        ax.set_title(title)
    if not legend:
        return
    ax.legend(
        handles=[
            Patch(facecolor=COLOURS[part], edgecolor=LINE, label=part)
            for part in COLOURS
            if part in parts
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, 0.0),
        ncols=len(COLOURS),
        frameon=False,
    )
