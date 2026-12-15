"""Transfer normal-use outdoor-air rates without changing their timetable."""

from epsm_core.specs import AirflowSpec, ScheduleSpec


def measured_air_change(profile, topology):
    """The measured total air change a profile gives this ventilation system, if any."""
    measured = profile.values.get("measured_use", {})
    return measured.get("ventilation", {}).get(topology, {}).get("total_air_change_ach")


def self_draught_exchange_ach(flow_l_s_m2, reference_area_m2, conditioned_volume_m3):
    """Natural air change of a self-draught (S) building, in ACH.

    The one EPSM rule for self-draught, on both the record and the catalogue route: the
    programme's normal-use outdoor-air flow per m² of reference area (Atemp), over the
    building's own conditioned volume. The flow keeps the programme's timetable. Data's
    ``epsm.ventilation.S`` template gives the same rule at a fixed 2.5 m room height
    (0.35 l/s m² → 0.5 ACH); this uses the actual volume instead.
    """
    return flow_l_s_m2 * reference_area_m2 * 3.6 / conditioned_volume_m3


def normal_use_airflow(
    *,
    ventilation,
    infiltration,
    flow_l_s_m2,
    fraction,
    reference_area_m2,
    conditioned_volume_m3,
    recovery_effectiveness,
):
    """Use the selected topology's scheduled equivalent flow.

    Natural exchange is a normal-use approximation, not pressure-driven airflow.
    The envelope infiltration definition and its independent schedule are retained.
    """
    natural = ventilation == "S"
    return AirflowSpec(
        topology=ventilation,
        **infiltration,
        natural_exchange_ach=(
            self_draught_exchange_ach(
                flow_l_s_m2, reference_area_m2, conditioned_volume_m3
            )
            if natural
            else 0
        ),
        natural_exchange_fraction=fraction if natural else ScheduleSpec.constant(1),
        mechanical_vent_l_s_m2=0 if natural else flow_l_s_m2,
        mechanical_vent_fraction=fraction,
        sensible_recovery_effectiveness=(
            recovery_effectiveness if ventilation == "FTX" else 0
        ),
    )
