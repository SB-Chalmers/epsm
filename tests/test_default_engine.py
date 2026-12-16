"""RC is the default engine everywhere, with EnergyPlus one argument away (#247)."""

import sys
from importlib.resources import files

import pytest
from epsm_core import Weather
from test_platform import reference

from epsm._engines import resolve_engine_options
from epsm.requirements import output_capabilities, preflight


@pytest.fixture
def epw():
    return Weather.from_epw(files("epsm_rc") / "data/epw/goteborg.epw")


def test_simulate_runs_rc_with_evaluates_default_settings(tmp_path, epw):
    result = reference().simulate(weather=epw, directory=tmp_path)
    assert result.energy.engine == "epsm_rc"
    expected = resolve_engine_options("epsm_rc", {})[1]
    assert result.diagnostics["engine_assumptions"] == list(expected)
    assert any("ground" in line for line in expected)


def test_simulate_records_no_default_when_settings_are_given(tmp_path, epw):
    settings = resolve_engine_options("epsm_rc", {})[0]["settings"]
    result = reference().simulate(weather=epw, directory=tmp_path, settings=settings)
    assert result.diagnostics["engine_assumptions"] == []


def test_simulate_without_rc_names_the_install_and_energyplus(
    monkeypatch, tmp_path, epw
):
    monkeypatch.setitem(sys.modules, "epsm_rc", None)
    with pytest.raises(ImportError, match="pip install epsm_rc.*engine='energyplus'"):
        reference().simulate(weather=epw, directory=tmp_path)


def test_preflight_and_output_capabilities_default_to_rc(epw):
    building = reference()
    report = preflight(building, epw)
    assert report["engine"] == "epsm_rc"
    assert report["ready"], report["diagnostics"]
    assert report["assumptions"] == list(resolve_engine_options("epsm_rc", {})[1])
    assert output_capabilities(building)["engine"] == "epsm_rc"
    assert output_capabilities(building, engine="rc")["engine"] == "epsm_rc"


def test_preflight_lists_no_assumption_for_energyplus(epw):
    report = preflight(reference(), epw, "energyplus")
    assert report["engine"] == "energyplus"
    assert report["assumptions"] == []
