"""The names researchers give the two energy engines, and the names results store."""

#: What a researcher may write, and the name stored in results and study files.
ENGINES = {"rc": "epsm_rc", "epsm_rc": "epsm_rc", "energyplus": "energyplus"}


def engine_name(engine):
    """Return the stored engine name for ``"rc"`` or ``"energyplus"``.

    ``"epsm_rc"``, the name results and study files store for the RC engine, is
    accepted too.

    Raises
    ------
    ValueError
        For any other value, naming the valid choices.
    """
    try:
        return ENGINES[engine]
    except (KeyError, TypeError):
        raise ValueError(
            f"engine must be 'rc' or 'energyplus', not {engine!r} "
            "('epsm_rc' is the name results store for 'rc' and is accepted too)"
        ) from None
