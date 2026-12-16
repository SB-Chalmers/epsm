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


def _core_engine(engine, options):
    """Core's engine object for these options, or None where it is not available."""
    try:
        from epsm_core import engine as core_engine

        chosen = (
            {"settings": options["settings"]}
            if options.get("settings") is not None
            else {}
        )
        return core_engine(engine, **chosen)
    except (ImportError, LookupError, TypeError, ValueError):
        return None


def resolve_engine_options(engine, options):
    """Engine keywords and the assumptions they carry.

    One source of RC's default settings for ``Building.simulate``, ``evaluate``,
    ``Portfolio.evaluate`` and ``epsm.requirements.preflight``. The engine
    describes its own assumptions through Core's engine interface. RC needs
    explicit reduction settings: its registered defaults are used when none are
    given. With an RC release that does not register an engine yet, the settings
    of the EPSM examples are selected and listed instead.

    Parameters
    ----------
    engine : {"epsm_rc", "energyplus"}
        Stored engine name, as ``engine_name`` returns it.
    options : dict or None
        Engine keywords given by the caller; not changed.

    Returns
    -------
    tuple
        The keywords to pass to the engine and a tuple of assumption sentences.

    Raises
    ------
    ImportError
        RC was chosen and epsm_rc, a dependency of epsm, is missing from the
        environment; the message names ``pip install epsm_rc`` and
        ``engine='energyplus'``.
    """
    options = dict(options or {})
    if engine == "epsm_rc":
        try:
            import epsm_rc
        except ImportError as error:
            raise ImportError(
                "engine='rc' needs epsm_rc, a dependency of epsm that is missing "
                "here: pip install epsm_rc. "
                "Use engine='energyplus' for an installed EnergyPlus."
            ) from error
    described = _core_engine(engine, options)
    if engine != "epsm_rc":
        return options, tuple(getattr(described, "assumptions", ()))
    if (
        options.get("settings") is None
        and getattr(described, "settings", None) is not None
    ):
        options["settings"] = described.settings
    if options.get("settings") is not None:
        return options, tuple(
            getattr(described, "assumptions", None)
            or ("RC reduction settings supplied by the caller",)
        )
    options["settings"] = epsm_rc.RCSettings(
        airflow_policy="sensible_only_unlimited_supply",
        ground_policy="conductance_multiplier",
    )
    return options, (
        "RC default settings: ISO 52016-1 hourly model, sensible heat recovery "
        "without a supply-temperature limit, ground heat transfer by a "
        "conductance multiplier",
    )
