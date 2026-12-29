"""Renovation options: see what the catalogue holds, pick one, or insulate with your own layers."""

from __future__ import annotations

from .portfolio_results import Table

__all__ = ["RenovationOptions", "renovation_options"]

_PARTS = {
    "replace_window": "window",
    "upgrade_window": "window",
    "upgrade_ventilation": "ventilation",
    "install_heat_pump": "heating",
    "install_pv": "solar_panels",
    "reduce_dhw": "hot_water",
}
_ELEMENTS = {
    "EXT_WALL": "wall",
    "TOP_FLOOR": "attic",
    "ROOF": "roof",
    "BASEMENT_WALL": "basement_wall",
    "GROUND_FLOOR": "floor",
}
_COLUMNS = (
    "part",
    "name",
    "side",
    "insulation_mm",
    "u_value",
    "heat_recovery",
    "has_cost",
    "candidate_id",
)


def renovation_options(renovations=None):
    """The renovation measures you can choose from.

    Parameters
    ----------
    renovations : epsm_data.RenovationCatalogue, optional
        Your own loaded catalogue. Data's bundled catalogue otherwise.

    Returns
    -------
    RenovationOptions
        ``.table("wall")`` lists options, ``.pick("wall", ...)`` returns one for a
        ``RenovationPackage`` and ``.insulate("wall", layers)`` makes your own.

    Examples
    --------
    >>> options = renovation_options()
    >>> windows = options.pick("window", u_value=0.90)
    >>> windows.candidate_id
    'replace_window.u_0_90'
    """
    if renovations is None:
        from .evaluate import _catalogues

        renovations = _catalogues()[1]
    return RenovationOptions(renovations)


def _part(candidate):
    if candidate.measure_type in _PARTS:
        return _PARTS[candidate.measure_type]
    if "Internal" in candidate.payload.target_boundaries and (
        candidate.role.value == "GROUND_FLOOR"
    ):
        return "basement_ceiling"
    return _ELEMENTS[candidate.role.value]


def _row(candidate):
    thickness = candidate.performance.get("nominal_added_insulation_m")
    side = getattr(candidate.payload, "side", None)
    window = getattr(candidate.payload, "window", None)
    return {
        "part": _part(candidate),
        "name": candidate.name,
        "side": {"exterior": "outside", "interior": "inside"}.get(side),
        "insulation_mm": None if thickness is None else round(thickness * 1000),
        "u_value": None if window is None else window.u_value,
        "heat_recovery": candidate.performance.get("sensible_recovery_effectiveness"),
        "has_cost": "yes" if candidate.cost is not None else "no",
        "candidate_id": candidate.candidate_id,
    }


def _near(value, wanted):
    return wanted is None or (value is not None and abs(value - wanted) <= 0.005)


def _words(text):
    return text.casefold().replace("-", " ").split()


class RenovationOptions:
    """The measures of a renovation catalogue; make it with ``epsm.renovation_options()``."""

    def __init__(self, renovations):
        # Tighter joints come with the measure that makes them, never alone.
        self._candidates = tuple(c for c in renovations if c.kind.standalone)

    @property
    def parts(self):
        """The building parts and systems that have options."""
        return tuple(dict.fromkeys(_part(c) for c in self._candidates))

    def _of(self, part):
        if part is None:
            return self._candidates
        if part not in self.parts:
            raise ValueError(
                f"No options for {part!r}; choose one of {', '.join(self.parts)}"
            )
        return tuple(c for c in self._candidates if _part(c) == part)

    def table(self, part=None):
        """List the options, for one part such as ``"wall"`` or for all of them.

        Parameters
        ----------
        part : str, optional
            One of ``options.parts``.

        Returns
        -------
        Table
            One row per option. ``has_cost`` is "no" when the catalogue has no
            price, so the cost of a package with it stays incomplete.
        """
        return _table(self._of(part))

    def pick(
        self,
        part,
        *,
        material=None,
        thickness_mm=None,
        u_value=None,
        side=None,
        heat_recovery=None,
    ):
        """Pick one option for a ``RenovationPackage``.

        Parameters
        ----------
        part : str
            One of ``options.parts``, such as ``"wall"``, ``"attic"`` or ``"window"``.
        material : str, optional
            Words from the option's name, such as ``"stone wool"`` or ``"cellulose"``.
            For a system, words such as ``"exhaust"``.
        thickness_mm : float, optional
            Thickness of the added insulation.
        u_value : float, optional
            U-value of the new window, in W/(m² K).
        side : {'outside', 'inside'}, optional
            Side of the wall that is insulated.
        heat_recovery : float, optional
            Share of the heat in the exhaust air that new ventilation recovers, such
            as ``0.80``.

        Returns
        -------
        epsm_data.renovation.RenovationCandidate
            The option, to put in a package.

        Raises
        ------
        ValueError
            No option matches, or several do. The message lists them.
        """
        if side not in (None, "outside", "inside"):
            raise ValueError(f"side is 'outside' or 'inside', not {side!r}")
        if heat_recovery is not None and not 0 < heat_recovery <= 1:
            raise ValueError(
                f"heat_recovery is a share such as 0.80, not {heat_recovery!r}"
            )
        available = self._of(part)
        found = []
        for candidate in available:
            row = _row(candidate)
            names = " ".join(_words(row["name"]))
            if material is not None and any(w not in names for w in _words(material)):
                continue
            if thickness_mm is not None and row["insulation_mm"] != thickness_mm:
                continue
            if not _near(row["u_value"], u_value):
                continue
            if not _near(row["heat_recovery"], heat_recovery):
                continue
            if side is not None and row["side"] != side:
                continue
            found.append(candidate)
        if len(found) == 1:
            return found[0]
        if found:
            raise ValueError(
                f"{len(found)} options match; add material, thickness_mm, u_value, "
                f"side or heat_recovery to choose one:\n{_lines(found)}"
            )
        own = ""
        if part in _ELEMENTS.values() or part == "basement_ceiling":
            own = "\nFor another material or thickness, use options.insulate(...)."
        raise ValueError(
            f"No {part} option matches. These exist:\n{_lines(available)}{own}"
        )

    def insulate(
        self,
        part,
        layers,
        *,
        side=None,
        name=None,
        service_life_years=None,
        cost=None,
    ):
        """Insulate a part with your own layers.

        Parameters
        ----------
        part : str
            ``"wall"``, ``"attic"``, ``"roof"``, ``"basement_wall"``, ``"floor"`` or
            ``"basement_ceiling"``.
        layers : epsm_data.Layer or list of Layer
            The added layers from the outside to the inside of the building, made with
            ``material.layer(thickness_mm=...)``.
        side : {'outside', 'inside'}, optional
            Walls and roofs are insulated on the outside by default.
        name : str, optional
            Display name; the layer names otherwise.
        service_life_years : float, optional
            Years until the layers are replaced. Without it, the climate impact of
            replacements, and so the total, is shown as missing.
        cost : epsm_data.renovation.CostEstimate, optional
            Without it, the investment is shown as missing.

        Returns
        -------
        epsm_data.renovation.RenovationCandidate
            The measure, to put in a package.

        Notes
        -----
        EPSM does not check moisture. Insulation on the inside of a wall needs such a
        check before it is built.

        Examples
        --------
        ::

            hemp = Material.from_boverket("6000000201")
            walls = options.insulate("wall", hemp.layer(thickness_mm=120), side="inside")
        """
        from epsm_data.renovation import RenovationCandidate

        return RenovationCandidate.insulation(
            part,
            layers,
            side=side,
            name=name,
            service_life_years=service_life_years,
            cost=cost,
        )

    def __len__(self):
        return len(self._candidates)

    def __repr__(self):
        return (
            f"RenovationOptions({len(self)} options for {', '.join(self.parts)}; "
            "try .table('wall'), then .pick('wall', material='stone wool'))"
        )


class _OptionTable(Table):
    """U-values and heat recovery differ in the second decimal, so show both."""

    def _cells(self):
        cells = super()._cells()
        for line, row in zip(cells, self, strict=True):
            for index, column in enumerate(self.columns):
                if column in ("u_value", "heat_recovery") and row[column] is not None:
                    line[index] = f"{row[column]:.2f}"
        return cells


def _table(candidates):
    rows = [_row(candidate) for candidate in candidates]
    columns = [c for c in _COLUMNS if any(row[c] is not None for row in rows)]
    return _OptionTable(rows, columns)


def _lines(candidates):
    lines = []
    for candidate in candidates:
        row = _row(candidate)
        details = [row["side"]] if row["side"] else []
        if row["insulation_mm"] is not None:
            details.append(f"{row['insulation_mm']} mm insulation")
        if row["u_value"] is not None:
            details.append(f"U {row['u_value']:g}")
        if row["heat_recovery"] is not None:
            details.append(f"heat recovery {row['heat_recovery']:.2f}")
        lines.append(
            f"- {row['name']}" + (f" ({', '.join(details)})" if details else "")
        )
    return "\n".join(lines)
