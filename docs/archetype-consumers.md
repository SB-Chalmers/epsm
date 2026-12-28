# Use archetypes with building evidence

`Building.from_record(record, archetype=selected, calendar=...)` first creates the
physical geometry from explicit record facts and caller choices, retains the
independent record evidence, then calls `Building.apply_archetype`. The selected
Data definition remains an assumption. Record observations and their reported
area definitions remain unchanged.

```python
from epsm import Building
from epsm_data import Catalogue

selected = Catalogue.load().for_year("multi_family", 1960, state="existing")
building = Building.from_record(record, storeys=3, storey_height_m=2.8,
    load_reference_area_m2=record.atemp_m2, archetype=selected,
    calendar={"calendar_year": 2023})
print(building.archetype_applications[-1].requirements)
```

This snippet needs an explicit `record` with usable area evidence. Omitting the
archetype preserves gradual authoring. A calendar without an archetype is an
error. Neither this method nor a catalogue construction era selects installed
systems, weather, a site ground boundary or a measured window ratio.

## Independent component evidence

The maintained `epsm.catalogue_application.resolve_building_archetype` compatibility
route now includes a common Data `Archetype` as `selection["archetype"]`. The
existing native construction/glazing fields and complete nominal inspection
bundle remain available. It selects component states from independent source
descriptions; changing windows leaves opaque constructions and airtightness
unchanged. Sources and fallback states are retained in the portable definition.
A changed combination receives a new construction snapshot identity with no
invented intervention year; an unchanged physical combination retains its
catalogue identity.

```python
from epsm.catalogue_application import resolve_building_archetype

selection = resolve_building_archetype(category="multi_family",
    construction_year=1960, climate_zone="SE.Zone3", ventilation="F",
    default_state="existing", component_states={"window": "advanced"},
    component_sources={"window": "project:window-survey"})
building.apply_archetype(selection["archetype"], calendar={"calendar_year": 2023})
```

The default `existing` state is an era representative, not evidence that a
building has never been renovated. Each explicit component selection requires its
own source. Target matching and EPC residuals do not decide which constructions
can load. `epsm.catalogue_release.core_inputs` uses `Catalogue.get` and the public
portable nominal exporter; loading a physical recipe requires no calibration
assessment. The existing function names remain during the coordinated migration.

## Measured stock operation

Sveby normal use is the default on both routes. In a portfolio, `use="measured"` in
`Portfolio.from_stock` or `from_archetypes` is all you need
([a study compared with declarations](portfolio.md#a-study-of-known-buildings-compared-with-their-energy-declarations)).
When you assemble one model yourself and compare it with measured
energy, select Data's observed stock operation explicitly, with
`ModelPolicy(operating_standard="measured")` on the `ubem_v1` route or
`resolve_building_archetype(..., operating_standard="measured")` on the maintained
route. The construction era selects the multifamily setpoint. A self-draught
multifamily building takes its natural exchange from the measured total air change,
net of its own infiltration and at least 0.05 ACH; each programme of a mixed-use
building keeps its own exchange. Office flow and ventilation hours change too, so the
office share of a mixed-use building follows them. Single-family buildings, schools
and generic programmes have no adopted measured value and keep normal use, and the
receipt or the profile's notes say so. Measured energy also includes terms the model
does not simulate: `epsm_data.profiles.select_epc_comparison_terms` gives those values.

## Self-draught airflow

A self-draught (S) building has no fan, so EPSM turns each programme's normal-use
outdoor-air flow into an equivalent natural air change and keeps that flow's
timetable. The record route (`ubem_v1`) and the catalogue route
(`Building.apply_archetype`) use this same rule. Data's `epsm.ventilation.S`
template states it at a fixed 2.5 m room height (0.5 ACH); EPSM uses the building's
own volume instead. On the catalogue route the rule needs geometry and a
load-reference area; until both are set the template's 0.5 ACH stays, and the
application report says so.

```text
natural exchange (ACH) = flow (l/s per m² Atemp) × Atemp × 3.6 / conditioned volume
```

For offices and schools the Sveby flow runs only in occupied hours, so the exchange
does too. The Sveby office timetable is active for about 31 % of the year's hours,
so an SE.01 self-draught office with 0.77 ACH while occupied averages about 0.24 ACH. Earlier versions used a constant
0.50 ACH around the clock, so office heating changes noticeably per building when
compared with those runs. Residential programmes run their flow all day. This is an
equivalent-flow assumption, not a pressure-driven airflow model. With
`ModelPolicy(operating_standard="measured")`, a programme that has a measured total
air change uses that instead (see above).

The receipt records the rule each programme used under
`receipt.identities["airflow_rules"]`: the topology, the rule name
(`normal_use_flow_in_active_hours`, `measured_total_air_change` or
`mechanical_normal_use_flow`), the profile, the exchange while active, its annual
mean and the active fraction. `receipt.fields["ventilation"]` names the system that
actually runs and says where it came from in `ventilation_source`: `epc`, `caller`,
`era_default` (the catalogue's era template, with the building type's default kept
as `type_default`), `renovation_package` or `type_default` (catalogue templates off).

## Existing stock scenarios

`epsm.record_assembly.EPSMBuilding.from_record` (called `epsm.legacy_records`
before the December 2026 release) retains its explicit `ubem_v1`
completion policy and mixed-programme behavior. Its Data profile selections now
use Core's public converter. Residential BEN selection, labelled generic
fallbacks, normal/leap-year schedules, assumed office/school calendars and
reference-area conversions retain their prior physical values. These policy
calendars are explicit scenario assumptions; general archetype application does
not generate holidays or calendars. The default policy reads ventilation and heating
carriers through `epsm_db.epc_systems` and takes the heat-pump seasonal COP from
Data's `heating_delivery_template`, the Swedish field average of 2.75.
It also applies Sveby's window solar shading: by default the occupant
factor for blinds and curtains (0.71 for single-family houses and offices, 0.65 for
schools; not applied, 1.0, for multi-family),
since fixed obstructions belong in geometry. `ModelPolicy(solar_shading="total")`
uses Sveby's combined factor (0.50; schools 0.65), and `solar_shading=None` restores
versions 1-5 (factor 1.0). `Building.apply_archetype(..., solar_shading=...)` takes
the same choices with the same default, so both routes agree.

Legacy overrides can supply `component_states` and `component_sources` together.
The receipt keeps the complete archetype definition as well as the
component assignment audit. The physical model still distinguishes reported
Atemp (or its labelled geometric fallback) from geometric conditioned area.
Compilation remains an explicit preflight; `preflight=False` never claims
simulation readiness.

The renovation teaching example now applies its catalogue fabric through the
same Building method. It explicitly retains the named teaching preset's
operation, HVAC and envelope assumptions. Renovation steps still use their
existing targeted operations, and children inherit the application history.
