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


def draw(scene, *, azimuth, elevation, ax):
    """Draw the outside of ``scene`` into a matplotlib axis."""
    from matplotlib.patches import Patch, Polygon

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
    parts = []
    for _, is_window, _, item in sorted(visible, key=lambda entry: entry[:3]):
        part = _part(item)
        parts.append(part)
        # Light from the upper left of the viewer tells the walls apart.
        light = _dot(item["normal"], [v - 0.5 * r for v, r in zip(viewer, right)])
        ax.add_patch(
            Polygon(
                [(_dot(p, right), _dot(p, up)) for p in item["vertices"]],
                facecolor=_shade(
                    COLOURS[part], 0.78 + 0.22 * max(0.0, min(1.0, light))
                ),
                edgecolor="#4a4a4a",
                linewidth=0.4 if is_window else 0.7,
                joinstyle="round",
            )
        )
    ax.autoscale_view()
    ax.set_aspect("equal")
    ax.set_axis_off()
    ax.legend(
        handles=[
            Patch(facecolor=COLOURS[part], edgecolor="#4a4a4a", label=part)
            for part in COLOURS
            if part in parts
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, 0.0),
        ncols=len(COLOURS),
        frameon=False,
    )
