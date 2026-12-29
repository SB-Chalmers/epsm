"""Public researcher interface over the single physical Core Building."""

from __future__ import annotations

import json
import shutil
import time
import uuid
from copy import deepcopy
from pathlib import Path

from epsm_core import Building as CoreBuilding
from epsm_core import BuildingSnapshot, Weather
from epsm_lca import AssessmentSettings, LCAResult, assess

from epsm._logging import bind_context, call_with_context, context_logger
from epsm._logging import operation as logged_operation

from ._engines import (
    engine_name,
    fallback_settings,
    ground_settings,
    resolve_engine_options,
)
from .cache import EvaluationCache
from .energy import cached_energy_matches, normalize_energy, run_times, timeout_from
from .provenance import evaluation_identity, implementation_identity
from .results import Evaluation, Results, encode, identity

logger = context_logger(__name__)


class Building(CoreBuilding):
    """A Core Building with record, simulation and automatic LCA conveniences.

    ``Building()`` starts empty, following Core. Select
    ``preset='illustrative-reference'`` for Core's teaching inputs. Assessment
    settings must be explicit before
    a complete LCA can be produced. EnergyPlus is an external prerequisite;
    install the RC extra to use ``engine='rc'``.
    """

    def __init__(self, *args, assessment=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.assessment = deepcopy(assessment)
        self._results = Results()
        self._evaluation_cache = EvaluationCache()
        self._baseline_inventory = None
        self._source_record = None
        self._archetype_applications = ()
        self._assumptions = ()
        self._use = None
        self._cautions = ()

    @property
    def assumptions(self):
        """Inputs that were assumed when this building was built, one sentence each.

        ``epsm.sample()``, ``Portfolio.from_archetypes`` and ``Portfolio.from_stock``
        fill this in. It is carried into every result row of ``evaluate``.
        """
        return tuple(self._assumptions)

    @property
    def archetype_applications(self):
        """Immutable application records, in application order."""
        return self._archetype_applications

    @logged_operation("building.archetype.apply")
    def apply_archetype(
        self, archetype, *, mode="replace", calendar=None, solar_shading="behaviour"
    ):
        """Apply a catalogue or authored definition to existing geometry in place.

        Replace supplied roles and sections, or fill missing assignments while
        retaining existing choices. Invalid supplied values raise before changes.
        Missing systems, calendars and reference bases remain explicit in the
        returned ArchetypeApplicationReport. Openings and geometry are preserved.
        ``solar_shading`` is Sveby's window factor: ``"behaviour"`` (default; 0.71,
        school 0.65), ``"total"`` (0.50, school 0.65), ``None`` (off) or a number.
        Multi-family archetypes get 1.0 for the named choices.
        """
        from .archetypes import apply_archetype

        return apply_archetype(
            self, archetype, mode=mode, calendar=calendar, solar_shading=solar_shading
        )

    @property
    def results(self):
        return self._results

    def _copy_runtime_configuration_to(self, child):
        child.assessment = deepcopy(self.assessment)
        child._evaluation_cache = self._evaluation_cache
        child._source_record = deepcopy(self._source_record)
        child._archetype_applications = self.archetype_applications
        child._assumptions = self.assumptions
        child._use = self._use
        child._cautions = self._cautions
        child._baseline_inventory = deepcopy(
            self._baseline_inventory
            if self._baseline_inventory is not None
            else (self.quantities().to_dict() if self.readiness("quantities") else None)
        )

    @classmethod
    @logged_operation("building.record.convert")
    def from_record(cls, record, *, archetype=None, calendar=None, **options):
        """Copy observed geometry and evidence, retaining unresolved model inputs.

        Swedish DB footprints are projected metric coordinates. Geometry needs
        storeys and height/elevations; missing source heights remain unresolved.
        ``archetype`` is an explicitly selected Data definition, applied through
        ``apply_archetype`` after geometry and source evidence are retained.
        ``calendar`` belongs to that application. Omitting the archetype leaves
        existing gradual authoring behaviour. Choices never become measurements.
        """
        from .records import building_from_record

        return building_from_record(
            cls, record, archetype=archetype, calendar=calendar, **options
        )

    def check(self, engine="rc", *, weather=None):
        """Say whether this building is ready to simulate, and what to fix.

        Parameters
        ----------
        engine : {'rc', 'energyplus'}, optional
            Engine to check for; the reduced-order model by default.
        weather : epsm_core.Weather or path, optional
            Also checks that the operating schedules belong to the weather year.
            Geometry and inputs are checked without it.

        Returns
        -------
        epsm_core.Readiness
            True when ready; ``.missing`` and ``.unsupported`` list what to fix.
            No simulation runs.
        """
        from epsm_core import Weather

        if weather is None:
            return self.readiness(engine=engine_name(engine))
        if not isinstance(weather, Weather):
            weather = Weather.from_epw(weather)
        from .evaluate import readiness_with_weather

        return readiness_with_weather(self, engine_name(engine), weather)

    def evaluate(self, packages, *, weather, **options):
        """Run energy, climate impact and cost for this building and each package.

        This is ``Portfolio([building], weather=weather).evaluate(packages, ...)``;
        see ``Portfolio.evaluate`` for the keywords and the returned rows.

        Parameters
        ----------
        packages : sequence of str, RenovationPackage or StagedPackage
            Packages to compare with the baseline.
        weather : epsm_core.Weather or path
            Annual weather for the simulations.
        **options
            ``engine``, ``period``, ``prices``, ``factors``, ``discount_rate`` and
            the other keywords of ``Portfolio.evaluate``.

        Returns
        -------
        PortfolioResults
            The baseline row, then one row per package and stage.
        """
        from .portfolio import Portfolio

        return Portfolio([self], weather=weather).evaluate(packages, **options)

    def view(self, *, height=500):
        """Show the building in 3D in a notebook.

        Drag to turn it, scroll to zoom and click a surface to see its area and
        construction. Needs ``pip install "epsm_viewer[notebook]"``.

        Parameters
        ----------
        height : int, optional
            Height in pixels, from 200 to 4000.

        Returns
        -------
        anywidget.AnyWidget
            The view; as the last line of a cell it is displayed. It can also colour
            the zones by a result, see epsm_viewer's documentation.

        Notes
        -----
        The shape of a building can show which building it is. Clear the output
        before you share a notebook whose buildings are private.
        """
        try:
            from epsm_viewer import scene_widget
        except ImportError as error:
            raise ImportError(
                'The 3D view needs: pip install "epsm_viewer[notebook]"'
            ) from error
        return scene_widget(self.scene(), height=height)

    def plot(self, *, azimuth=215, elevation=30, ax=None, legend=None):
        """Draw a still picture of the building, for a paper or a shared notebook.

        Parameters
        ----------
        azimuth : float, optional
            Compass direction you look from, in degrees: 0 is north, 90 east and 180
            south. 215 looks from the south-west.
        elevation : float, optional
            Height of the view above the horizon, in degrees. 90 is straight down.
        ax : matplotlib.axes.Axes, optional
            Draw into this ordinary axis, one without ``projection="3d"``, with the
            building's name as its title. ``ax.set_title("")`` removes the title.
        legend : bool, optional
            Show what the colours mean. A picture on its own has a legend, and one
            drawn into ``ax`` has none, so that a row of buildings doesn't repeat it.

        Returns
        -------
        matplotlib.figure.Figure
            The figure. ``figure.savefig("building.png", dpi=300)`` saves it.

        Notes
        -----
        The picture shows the model: its walls, roof and window share. Neighbours are
        left out. The shape of a building can show which building it is.
        """
        try:
            from matplotlib import pyplot
        except ImportError as error:
            raise ImportError(
                "plot() needs matplotlib: pip install 'epsm[examples]'"
            ) from error
        from ._picture import draw

        scene = self.scene()
        if ax is not None:
            draw(
                scene,
                azimuth=azimuth,
                elevation=elevation,
                ax=ax,
                title=self.identifier,
                legend=bool(legend),
            )
            return ax.figure
        figure, ax = pyplot.subplots(figsize=(6, 4), layout="constrained")
        draw(
            scene,
            azimuth=azimuth,
            elevation=elevation,
            ax=ax,
            legend=legend is not False,
        )
        # A notebook shows the returned figure; left open, it would be shown twice.
        pyplot.close(figure)
        return figure

    def compare(self, record=None):
        """Compare like-unit model properties with preserved source evidence."""
        from .records import compare_record

        return compare_record(self, record or self._source_record)

    def to_dict(self):
        """Portable physical state and evaluation settings; no live services/results."""
        return dict(
            format="epsm-building-1",
            building=self.snapshot().to_dict(),
            assessment=self.assessment.to_dict() if self.assessment else None,
            baseline_inventory=deepcopy(self._baseline_inventory),
            source_record=json.loads(encode(self._source_record)),
            lineage=self.lineage_to_dict(),
            archetype_applications=[
                report.to_dict() for report in self.archetype_applications
            ],
            use=self._use,
        )

    @classmethod
    def from_dict(cls, data):
        if data.get("format") != "epsm-building-1":
            return CoreBuilding.from_dict.__func__(cls, data)
        building = BuildingSnapshot.from_dict(data["building"]).to_building(
            building_type=cls
        )
        building.assessment = (
            AssessmentSettings.from_dict(data["assessment"])
            if data["assessment"]
            else None
        )
        building._baseline_inventory = deepcopy(data.get("baseline_inventory"))
        building._source_record = deepcopy(data.get("source_record"))
        building._use = data.get("use")
        from .archetypes import ArchetypeApplicationReport

        building._archetype_applications = tuple(
            ArchetypeApplicationReport.from_dict(report)
            for report in data.get("archetype_applications", ())
        )
        building.restore_lineage(data.get("lineage", {}))
        return building

    @logged_operation("evaluation", traceback=True)
    def simulate(
        self,
        *,
        engine="rc",
        weather,
        directory=None,
        cache=None,
        timeout_seconds=None,
        **options,
    ):
        """Freeze inputs, calculate energy, assess LCA and append one evaluation.

        An incomplete or failed LCA leaves energy accessible. Cache entries hold
        separate energy/LCA calculations, so changing factors reuses energy.
        Each call still appends a distinct evaluation. Artifacts are retained in
        a unique evaluation subdirectory below the supplied directory, or ``outputs/epsm``.
        ``engine`` is ``"rc"`` (the default, as in ``evaluate``) or ``"energyplus"``.
        Without ``settings=``, RC uses the same default ``RCSettings`` as ``evaluate``
        and lists them in ``evaluation.diagnostics["engine_assumptions"]``; pass
        ``settings=RCSettings(...)`` to choose airflow and ground yourself. These are
        energy model choices, separate from ``building.assessment``. A missing
        epsm_rc raises ImportError naming ``pip install epsm_rc`` and
        ``engine="energyplus"``. The automatic
        LCA is one reached state's cumulative material and energy result. Use
        ``assess_renovation`` with each evaluation's ``annual_energy()`` to compare
        the baseline and all recorded steps.

        ``preparation_cache`` (RC only) is an ``epsm_rc.PreparationCache`` that
        reuses the parsed weather and solar preparation across runs. It speeds up
        repeated runs without changing results, so it is not part of the energy
        identity. ``Portfolio.evaluate`` passes one per building.

        ``timeout_seconds`` limits one EnergyPlus run (Core's default, 1800 s, when
        None). It does not change the calculation, so it is not part of the energy
        identity and cached energy is reused whatever the limit. A run that reaches the
        limit raises ``epsm.energy.SimulationTimeoutError`` with the limit and the
        elapsed time. ``evaluation.diagnostics["run_times"]`` holds the wall-clock time
        of the energy calculation and the engine's compile and simulation times, all in
        seconds; they are None when energy was reused from the cache.
        """
        if timeout_seconds is not None and (
            isinstance(timeout_seconds, bool) or not timeout_seconds > 0
        ):
            raise ValueError(
                "timeout_seconds must be a positive number of seconds or None"
            )
        engine = engine_name(engine)
        if timeout_seconds is not None and engine != "energyplus":
            raise ValueError("timeout_seconds applies to the EnergyPlus engine only")
        # RC's preparation cache only speeds up repeated runs; it is not an input,
        # so it stays out of the energy identity.
        preparation_cache = options.pop("preparation_cache", None)
        if preparation_cache is not None and engine != "epsm_rc":
            raise ValueError("preparation_cache applies to the RC engine only")
        engine_assumptions = ()
        fallback = None
        if engine == "epsm_rc" and options.get("settings") is None:
            fallback = fallback_settings(engine, options)
            options, engine_assumptions = resolve_engine_options(engine, options)
        if not isinstance(weather, Weather):
            weather = Weather.from_epw(weather)
        if fallback is not None:
            options["settings"], note = ground_settings(
                self, options["settings"], fallback, weather
            )
            if note:
                engine_assumptions = (*engine_assumptions, note)
        self.readiness(engine=engine).require()
        snapshot = self.snapshot()
        application_records = [
            report.to_dict() for report in self.archetype_applications
        ]
        frozen = snapshot.to_building()
        settings = (
            AssessmentSettings.from_dict(self.assessment.to_dict())
            if self.assessment
            else None
        )
        evaluation_id = uuid.uuid4().hex
        bind_context(evaluation_id=evaluation_id)
        output = Path(directory or Path("outputs") / "epsm").resolve() / evaluation_id
        output.mkdir(parents=True, exist_ok=True)
        from epsm_core.weather import file_sha256

        if file_sha256(weather.path) != weather.sha256:
            raise ValueError(
                "Weather changed after it was inspected; create a new Weather object"
            )
        weather_path = output / "weather.epw"
        if Path(weather.path).resolve() != weather_path:
            shutil.copyfile(weather.path, weather_path)
        frozen_weather = Weather.from_epw(
            weather_path,
            calendar_year=weather.climate.calendar_year,
            provenance=weather.provenance,
        )
        spec = call_with_context(frozen.to_spec, frozen_weather)
        quantities = frozen.quantities()
        flows = deepcopy(self.material_flows)
        cache = cache if cache is not None else self._evaluation_cache
        runtime = evaluation_identity(engine=engine, weather=frozen_weather, **options)
        key = identity(
            dict(format=4, physical=spec.physical_dict(), runtime=runtime["energy"])
        )
        logger.info(
            "Energy calculation started",
            extra={
                "epsm_event": "evaluation.energy.started",
                "epsm_context": {"evaluation_id": evaluation_id, "energy_id": key},
                "epsm_details": {"engine": engine},
            },
        )
        energy_data = cache.get("energy", key)
        if energy_data is not None and not cached_energy_matches(
            spec, energy_data, engine=engine
        ):
            logger.info(
                "Energy cache lacks captured input identity; recalculating",
                extra={
                    "epsm_event": "evaluation.energy.cache.legacy",
                    "epsm_details": {"energy_id": key},
                },
            )
            energy_data = None
        reused_energy = energy_data is not None
        logger.debug(
            "Energy cache %s",
            "hit" if reused_energy else "miss",
            extra={
                "epsm_event": "evaluation.energy.cache",
                "epsm_details": {"reused": reused_energy, "energy_id": key},
            },
        )
        times = dict.fromkeys(("wall_seconds", "compile_seconds", "simulation_seconds"))
        if energy_data is None:
            started = time.perf_counter()
            if engine == "energyplus":
                from epsm_core.building_adapter import run_building

                limit = (
                    {}
                    if timeout_seconds is None
                    else {"timeout_seconds": timeout_seconds}
                )
                try:
                    raw = call_with_context(
                        run_building,
                        frozen,
                        weather=frozen_weather,
                        directory=output / "energy",
                        **options,
                        **limit,
                    )
                except Exception as error:
                    timeout = timeout_from(
                        error, output / "energy", time.perf_counter() - started
                    )
                    if timeout is None:
                        raise
                    raise timeout from error
            else:
                from epsm_rc import simulate_building

                reuse = (
                    {}
                    if preparation_cache is None
                    else {"preparation_cache": preparation_cache}
                )
                raw = call_with_context(
                    simulate_building,
                    frozen,
                    weather=frozen_weather,
                    directory=output / "energy",
                    **options,
                    **reuse,
                )
            times = run_times(raw, wall_seconds=time.perf_counter() - started)
            energy = normalize_energy(
                spec, raw, engine=engine, state_id=snapshot.sha256
            )
            energy_data = energy.to_dict()
            # Valid thermal output is reusable even when delivery is incomplete.
            if raw.diagnostics.get("accepted", True):
                cache.put("energy", key, energy_data)
        else:
            # A reused calculation retains its arrays; copy available artifacts
            # into this evaluation rather than exposing paths owned by another run.
            from .cache import materialize_artifacts
            from .results import EnergyResult

            energy_data = materialize_artifacts(energy_data, output / "energy")
            energy = EnergyResult.from_dict(energy_data)
        path_id = identity(flows)
        lca_key = identity(
            dict(
                format=1,
                quantities=quantities.to_dict(),
                flows=flows,
                energy=key,
                settings=settings,
                baseline=self._baseline_inventory,
                requirements=getattr(self, "material_history_requirements", ()),
                implementation=implementation_identity("epsm_lca"),
            )
        )
        lca_data = cache.get("lca", lca_key)
        reused_lca = lca_data is not None
        logger.debug(
            "LCA cache %s",
            "hit" if reused_lca else "miss",
            extra={
                "epsm_event": "evaluation.lca.cache",
                "epsm_details": {"reused": reused_lca, "lca_id": lca_key},
            },
        )
        if lca_data is None:
            try:
                lca = call_with_context(
                    assess,
                    quantities,
                    flows,
                    energy,
                    settings,
                    baseline_quantities=self._baseline_inventory,
                    requirements=getattr(self, "material_history_requirements", ()),
                )
            except Exception as error:
                logger.exception(
                    "LCA calculation failed; energy result retained",
                    extra={
                        "epsm_event": "evaluation.lca.failed",
                        "epsm_context": {
                            "evaluation_id": evaluation_id,
                            "lca_id": lca_key,
                        },
                        "epsm_details": {"energy_retained": True},
                    },
                )
                lca = LCAResult(
                    "failed", None, None, None, (f"{type(error).__name__}: {error}",)
                )
            lca_data = lca.to_dict()
            if lca.complete:
                cache.put("lca", lca_key, lca_data)
        result = Evaluation(
            id=evaluation_id,
            state_id=snapshot.sha256,
            path_id=path_id,
            engine=engine,
            energy_id=key,
            lca_id=lca_key,
            snapshot=snapshot.to_dict(),
            source_record=deepcopy(self._source_record),
            archetype_applications=application_records,
            weather=frozen_weather.to_dict(),
            assessment=settings,
            energy=energy_data,
            lca=lca_data,
            quantities=quantities.to_dict(),
            material_flows=flows,
            diagnostics=dict(
                engine_assumptions=list(engine_assumptions),
                energy_reused=reused_energy,
                run_times=times,
                lca_reused=reused_lca,
                energy_boundary=energy.boundary,
                lca_status=lca_data["status"],
                lca_requirements=lca_data["requirements"],
            ),
        )
        self.results._append(result)
        # Energy and in-memory result already exist if artifact persistence fails.
        (output / "evaluation.json").write_text(encode(result.to_dict()))
        logger.info(
            "Saved evaluation",
            extra={
                "epsm_event": "evaluation.saved",
                "epsm_details": {"path": str(output / "evaluation.json")},
            },
        )
        return result
