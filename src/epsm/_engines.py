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


def _default_rc_engine():
    """The RC engine built directly, for an install that Core cannot look it up in.

    Core finds RC through its install metadata, which an old or partly updated
    environment may lack. The defaults are RC's own either way.
    """
    try:
        from epsm_rc.engine import RCEngine

        return RCEngine()
    except (ImportError, TypeError, ValueError) as error:
        raise ImportError(
            "The installed epsm_rc is too old or incomplete, so its default ground "
            "model can't be used and heating could be far too high. Install it "
            "again: pip install --upgrade --force-reinstall epsm_rc"
        ) from error


def resolve_engine_options(engine, options):
    """Engine keywords and the assumptions they carry.

    One source of RC's default settings for ``Building.simulate``, ``evaluate``,
    ``Portfolio.evaluate`` and ``epsm.requirements.preflight``. The engine
    describes its own assumptions through Core's engine interface. RC needs
    explicit reduction settings: its registered defaults are used when none are
    given. They never depend on whether Core could look RC up, so an incomplete
    install gives the same results or an error, not another ground model.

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
        environment, too old or incomplete; the message says how to install it.
    """
    options = dict(options or {})
    if engine == "epsm_rc":
        try:
            import epsm_rc  # noqa: F401
        except ImportError as error:
            raise ImportError(
                "engine='rc' needs epsm_rc, a dependency of epsm that is missing "
                "here: pip install epsm_rc. "
                "Use engine='energyplus' for an installed EnergyPlus."
            ) from error
    described = _core_engine(engine, options)
    if engine != "epsm_rc":
        return options, tuple(getattr(described, "assumptions", ()))
    if options.get("settings") is None:
        if getattr(described, "settings", None) is None:
            described = _default_rc_engine()
        options["settings"] = described.settings
    return options, tuple(
        getattr(described, "assumptions", None)
        or ("RC reduction settings supplied by the caller",)
    )


def fallback_settings(engine, options):
    """RC's settings for a foundation its default ground model can't resolve.

    None for another engine and when the caller chose the settings, which are
    never replaced.
    """
    if engine != "epsm_rc" or (options or {}).get("settings") is not None:
        return None
    return _default_rc_engine().fallback_settings


def ground_settings(building, settings, fallback, weather):
    """The RC settings one building runs with, and a sentence when they differ.

    Parameters
    ----------
    building : epsm_core.Building
        Building to simulate.
    settings : epsm_rc.RCSettings
        The default settings, with ISO 13370 ground.
    fallback : epsm_rc.RCSettings or None
        What ``fallback_settings`` returned.
    weather : epsm_core.Weather
        RC resolves the foundation only with weather.

    Returns
    -------
    tuple
        Settings, and None or why the simplified ground model is used.
    """
    if fallback is None:
        return settings, None
    from epsm_rc import preflight

    for item in preflight(building, weather=weather, settings=settings)["diagnostics"]:
        if item["code"] == "rc_ground" and "ISO13370" in item["message"]:
            reason = item["message"].removeprefix("ISO13370 ")
            return fallback, (
                "heat loss to the ground uses a simplified model (conductance "
                "multiplier), because RC's ISO 13370 model can't describe this "
                f"foundation: {reason}. Its heating is less certain"
            )
    return settings, None
