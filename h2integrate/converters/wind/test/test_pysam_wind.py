from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
import openmdao.api as om

from h2integrate import H2I_LIBRARY_DIR, load_yaml
from h2integrate.resource.wind import WTKNLRDeveloperAPIWindResource
from h2integrate.converters.wind.wind_pysam import PYSAMWindPlantPerformanceModel


@pytest.mark.unit
def test_pysam_wind_short_horizon_retry(
    plant_config_wtk: dict, wind_plant_config: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Use deterministic PySAM outputs to test window behavior without a PySAM run
    sam_model = Mock(
        Farm=SimpleNamespace(system_capacity=0.0),
        Outputs=SimpleNamespace(gen=(1, 2, 3, 4, 5, 6), annual_energy=21.0),
    )

    def sam_value(name: str, value: float | None = None) -> tuple[float, float] | None:
        if name == "system_capacity":
            sam_model.Farm.system_capacity = value
        elif name == "wind_turbine_powercurve_powerout":
            return (0.0, 10.0)
        return None

    sam_model.value.side_effect = sam_value
    # Monkeypatch restores the real factory after the test, avoiding effects on other tests
    monkeypatch.setattr(
        "h2integrate.converters.wind.wind_pysam.Windpower.default", lambda _: sam_model
    )

    plant_config = deepcopy(plant_config_wtk)
    plant_config["plant"]["simulation"].update(n_timesteps=4, n_timesteps_window=2)
    wind_plant_config = wind_plant_config | {"run_recalculate_power_curve": False}
    wind_plant = PYSAMWindPlantPerformanceModel(
        plant_config=plant_config,
        tech_config={"model_inputs": {"performance_parameters": wind_plant_config}},
        driver_config={},
    )
    monkeypatch.setattr(wind_plant, "format_resource_data", lambda *_: {})
    prob = om.Problem()
    prob.model.add_subsystem("comp", wind_plant, promotes=["*"])
    prob.setup()

    # Retry before the last window to catch stale results when the design changes
    prob.run_model()
    initial_rating = prob.get_val("rated_electricity_production").copy()
    prob.set_val("num_turbines", 1)
    prob.run_model()
    np.testing.assert_allclose(
        prob.get_val("rated_electricity_production"),
        initial_rating / wind_plant_config["num_turbines"],
    )

    # Later windows should reuse the refreshed run and exclude generation beyond the horizon
    prob.set_val("timestep_index", 2)
    prob.run_model()
    assert sam_model.execute.call_count == 2
    expected_generation = np.arange(1, 5)
    np.testing.assert_allclose(prob.get_val("electricity_out"), expected_generation)
    np.testing.assert_allclose(
        prob.get_val("total_electricity_produced"), expected_generation.sum()
    )


@pytest.mark.unit
def test_pysam_wind_outputs(plant_config_wtk, wind_plant_config, subtests):
    prob = om.Problem()

    wind_resource = WTKNLRDeveloperAPIWindResource(
        plant_config=plant_config_wtk,
        resource_config=plant_config_wtk["site"]["resource"]["wind_resource"][
            "resource_parameters"
        ],
        driver_config={},
    )

    wind_plant = PYSAMWindPlantPerformanceModel(
        plant_config=plant_config_wtk,
        tech_config={"model_inputs": {"performance_parameters": wind_plant_config}},
        driver_config={},
    )

    prob.model.add_subsystem("wind_resource", wind_resource, promotes=["*"])
    prob.model.add_subsystem("comp", wind_plant, promotes=["*"])
    prob.setup()
    prob.run_model()

    commodity = "electricity"
    commodity_amount_units = "kW*h"
    commodity_rate_units = "kW"
    plant_life = int(plant_config_wtk["plant"]["plant_life"])
    n_timesteps = int(plant_config_wtk["plant"]["simulation"]["n_timesteps"])

    # Check that replacement schedule is between 0 and 1
    with subtests.test("0 <= replacement_schedule <=1"):
        assert np.all(prob.get_val("comp.replacement_schedule", units="unitless") >= 0)
        assert np.all(prob.get_val("comp.replacement_schedule", units="unitless") <= 1)

    with subtests.test("replacement_schedule length"):
        assert len(prob.get_val("comp.replacement_schedule", units="unitless")) == plant_life

    # Check that capacity factor is between 0 and 1 with units of "unitless"
    with subtests.test("0 <= capacity_factor (unitless) <=1"):
        assert np.all(prob.get_val("comp.capacity_factor", units="unitless") >= 0)
        assert np.all(prob.get_val("comp.capacity_factor", units="unitless") <= 1)

    # Check that capacity factor is between 1 and 100 with units of "percent"
    with subtests.test("1 <= capacity_factor (percent) <=1"):
        assert np.all(prob.get_val("comp.capacity_factor", units="percent") >= 1)
        assert np.all(prob.get_val("comp.capacity_factor", units="percent") <= 100)

    with subtests.test("capacity_factor length"):
        assert len(prob.get_val("comp.capacity_factor", units="unitless")) == plant_life

    # Test that rated commodity production is greater than zero
    with subtests.test(f"rated_{commodity}_production > 0"):
        assert np.all(
            prob.get_val(f"comp.rated_{commodity}_production", units=commodity_rate_units) > 0
        )

    with subtests.test(f"rated_{commodity}_production length"):
        assert (
            len(prob.get_val(f"comp.rated_{commodity}_production", units=commodity_rate_units)) == 1
        )

    # Test that total commodity production is greater than zero
    with subtests.test(f"total_{commodity}_produced > 0"):
        assert np.all(
            prob.get_val(f"comp.total_{commodity}_produced", units=commodity_amount_units) > 0
        )
    with subtests.test(f"total_{commodity}_produced length"):
        assert (
            len(prob.get_val(f"comp.total_{commodity}_produced", units=commodity_amount_units)) == 1
        )

    # Test that annual commodity production is greater than zero
    with subtests.test(f"annual_{commodity}_produced > 0"):
        assert np.all(
            prob.get_val(f"comp.annual_{commodity}_produced", units=f"{commodity_amount_units}/yr")
            > 0
        )

    with subtests.test(f"annual_{commodity}_produced[1:] == annual_{commodity}_produced[0]"):
        annual_production = prob.get_val(
            f"comp.annual_{commodity}_produced", units=f"{commodity_amount_units}/yr"
        )
        assert np.all(annual_production[1:] == annual_production[0])

    with subtests.test(f"annual_{commodity}_produced length"):
        assert len(annual_production) == plant_life

    # Test that commodity output has some values greater than zero
    with subtests.test(f"Some of {commodity}_out > 0"):
        assert np.any(prob.get_val(f"comp.{commodity}_out", units=commodity_rate_units) > 0)

    with subtests.test(f"{commodity}_out length"):
        assert len(prob.get_val(f"comp.{commodity}_out", units=commodity_rate_units)) == n_timesteps

    # Test default values
    with subtests.test("operational_life default value"):
        assert prob.get_val("comp.operational_life", units="yr") == plant_life
    with subtests.test("replacement_schedule value"):
        assert np.all(prob.get_val("comp.replacement_schedule", units="unitless") == 0)


@pytest.mark.unit
def test_pysam_wind_with_lifetime_performance(plant_config_wtk, wind_plant_config, subtests):

    wind_plant_no_deg = PYSAMWindPlantPerformanceModel(
        plant_config=plant_config_wtk,
        tech_config={"model_inputs": {"performance_parameters": wind_plant_config}},
        driver_config={},
    )

    wind_plant_config = wind_plant_config.copy()
    wind_plant_config["pysam_options"] = {
        **wind_plant_config["pysam_options"],
        "Lifetime": {
            "system_use_lifetime_output": 1,
            "analysis_period": 10,
            "ac_degradation": [0.0, 0.5],
        },
    }

    prob = om.Problem()
    wind_resource = WTKNLRDeveloperAPIWindResource(
        plant_config=plant_config_wtk,
        resource_config=plant_config_wtk["site"]["resource"]["wind_resource"][
            "resource_parameters"
        ],
        driver_config={},
    )
    wind_plant = PYSAMWindPlantPerformanceModel(
        plant_config=plant_config_wtk,
        tech_config={"model_inputs": {"performance_parameters": wind_plant_config}},
        driver_config={},
    )

    prob.model.add_subsystem("wind_resource", wind_resource)
    prob.model.add_subsystem("wind_plant_no_deg", wind_plant_no_deg)
    prob.model.add_subsystem("wind_plant", wind_plant)
    prob.model.connect("wind_resource.wind_resource_data", "wind_plant.wind_resource_data")
    prob.model.connect("wind_resource.wind_resource_data", "wind_plant_no_deg.wind_resource_data")

    with pytest.warns(UserWarning, match="analysis_period"):
        with pytest.warns(UserWarning, match="ac_degradation"):
            prob.setup()
    prob.run_model()

    n_timesteps = plant_config_wtk["plant"]["simulation"]["n_timesteps"]
    plant_life = plant_config_wtk["plant"]["plant_life"]
    generation = np.asarray(prob.model.get_val("wind_plant_no_deg.electricity_out", units="kW"))
    degradation = np.resize([0.0, 0.5], plant_life)
    expected_degradation_factors = 1 - degradation / 100
    annual_energy = generation[:n_timesteps].sum() * expected_degradation_factors

    with subtests.test("lifetime configuration matches plant life"):
        assert wind_plant.design_dict["Lifetime"]["analysis_period"] == plant_life
        configured_degradation = wind_plant.design_dict["Lifetime"]["ac_degradation"]
        assert len(configured_degradation) == plant_life
        assert configured_degradation == pytest.approx(degradation)

    with subtests.test("annual production follows lifetime degradation"):
        actual_annual_energy = prob.get_val(
            "wind_plant.annual_electricity_produced", units="kW*h/year"
        )
        assert actual_annual_energy == pytest.approx(annual_energy)

    with subtests.test("electricity output contains only the first year"):
        electricity_out = prob.get_val("wind_plant.electricity_out", units="kW")
        assert len(electricity_out) == n_timesteps
        assert electricity_out == pytest.approx(generation[:n_timesteps])

    with subtests.test("capacity factor is calculated for each lifetime year"):
        rated_capacity = prob.get_val("wind_plant.rated_electricity_production", units="kW")[0]
        expected_capacity_factor = annual_energy / (rated_capacity * n_timesteps)
        actual_capacity_factor = prob.get_val("wind_plant.capacity_factor", units="unitless")
        assert actual_capacity_factor == pytest.approx(expected_capacity_factor)

    with subtests.test("total production covers only the first simulated year"):
        total_production = prob.get_val("wind_plant.total_electricity_produced", units="kW*h")
        assert total_production[0] == pytest.approx(annual_energy[0])


@pytest.mark.regression
def test_wind_plant_pysam_no_changes_from_setup(plant_config_wtk, wind_plant_config, subtests):
    prob = om.Problem()

    wind_resource = WTKNLRDeveloperAPIWindResource(
        plant_config=plant_config_wtk,
        resource_config=plant_config_wtk["site"]["resource"]["wind_resource"][
            "resource_parameters"
        ],
        driver_config={},
    )

    wind_plant = PYSAMWindPlantPerformanceModel(
        plant_config=plant_config_wtk,
        tech_config={"model_inputs": {"performance_parameters": wind_plant_config}},
        driver_config={},
    )

    prob.model.add_subsystem("wind_resource", wind_resource, promotes=["*"])
    prob.model.add_subsystem("wind_plant", wind_plant, promotes=["*"])
    prob.setup()
    prob.run_model()

    expected_farm_capacity_MW = (
        wind_plant_config["num_turbines"] * wind_plant_config["turbine_rating_kw"] / 1e3
    )

    with subtests.test("wind farm capacity"):
        assert (
            pytest.approx(
                prob.get_val("wind_plant.rated_electricity_production", units="MW")[0], rel=1e-6
            )
            == expected_farm_capacity_MW
        )

    with subtests.test("wind AEP matches electricity out"):
        assert pytest.approx(
            prob.get_val("wind_plant.annual_electricity_produced", units="MW*h/year")[0], rel=1e-6
        ) == np.sum(prob.get_val("wind_plant.electricity_out", units="MW"))

    with subtests.test("wind AEP value"):
        assert (
            pytest.approx(
                prob.get_val("wind_plant.annual_electricity_produced", units="MW*h/year")[0],
                rel=1e-6,
            )
            == 1014129.048439629
        )


@pytest.mark.regression
def test_wind_plant_pysam_change_hub_height(plant_config_wtk, wind_plant_config, subtests):
    prob = om.Problem()

    wind_resource = WTKNLRDeveloperAPIWindResource(
        plant_config=plant_config_wtk,
        resource_config=plant_config_wtk["site"]["resource"]["wind_resource"][
            "resource_parameters"
        ],
        driver_config={},
    )

    wind_plant = PYSAMWindPlantPerformanceModel(
        plant_config=plant_config_wtk,
        tech_config={"model_inputs": {"performance_parameters": wind_plant_config}},
        driver_config={},
    )

    prob.model.add_subsystem("wind_resource", wind_resource, promotes=["*"])
    prob.model.add_subsystem("wind_plant", wind_plant, promotes=["*"])
    prob.setup()
    prob.set_val("wind_plant.hub_height", 130, units="m")
    prob.run_model()

    expected_farm_capacity_MW = (
        wind_plant_config["num_turbines"] * wind_plant_config["turbine_rating_kw"] / 1e3
    )

    with subtests.test("wind farm capacity"):
        assert (
            pytest.approx(
                prob.get_val("wind_plant.rated_electricity_production", units="MW")[0], rel=1e-6
            )
            == expected_farm_capacity_MW
        )

    with subtests.test("wind AEP matches electricity out"):
        assert pytest.approx(
            prob.get_val("wind_plant.annual_electricity_produced", units="MW*h/year")[0], rel=1e-6
        ) == np.sum(prob.get_val("wind_plant.electricity_out", units="MW"))

    with subtests.test("wind AEP value"):
        assert (
            pytest.approx(
                prob.get_val("wind_plant.annual_electricity_produced", units="MW*h/year")[0],
                rel=1e-6,
            )
            == 1037360.7950548842
        )


@pytest.mark.regression
def test_wind_plant_pysam_change_rotor_diameter(plant_config_wtk, wind_plant_config, subtests):
    prob = om.Problem()

    wind_resource = WTKNLRDeveloperAPIWindResource(
        plant_config=plant_config_wtk,
        resource_config=plant_config_wtk["site"]["resource"]["wind_resource"][
            "resource_parameters"
        ],
        driver_config={},
    )

    wind_plant = PYSAMWindPlantPerformanceModel(
        plant_config=plant_config_wtk,
        tech_config={"model_inputs": {"performance_parameters": wind_plant_config}},
        driver_config={},
    )

    prob.model.add_subsystem("wind_resource", wind_resource, promotes=["*"])
    prob.model.add_subsystem("wind_plant", wind_plant, promotes=["*"])
    prob.setup()
    prob.set_val("wind_plant.rotor_diameter", 155, units="m")
    prob.run_model()

    expected_farm_capacity_MW = (
        wind_plant_config["num_turbines"] * wind_plant_config["turbine_rating_kw"] / 1e3
    )

    with subtests.test("wind farm capacity"):
        assert (
            pytest.approx(
                prob.get_val("wind_plant.rated_electricity_production", units="MW")[0], rel=1e-6
            )
            == expected_farm_capacity_MW
        )

    with subtests.test("wind AEP matches electricity out"):
        assert pytest.approx(
            prob.get_val("wind_plant.annual_electricity_produced", units="MW*h/year")[0], rel=1e-6
        ) == np.sum(prob.get_val("wind_plant.electricity_out", units="MW"))

    with subtests.test("wind AEP value"):
        assert (
            pytest.approx(
                prob.get_val("wind_plant.annual_electricity_produced", units="MW*h/year")[0],
                rel=1e-6,
            )
            == 916820.0472438652
        )


@pytest.mark.regression
def test_wind_plant_pysam_change_turbine_rating(plant_config_wtk, wind_plant_config, subtests):
    prob = om.Problem()

    wind_resource = WTKNLRDeveloperAPIWindResource(
        plant_config=plant_config_wtk,
        resource_config=plant_config_wtk["site"]["resource"]["wind_resource"][
            "resource_parameters"
        ],
        driver_config={},
    )

    wind_plant = PYSAMWindPlantPerformanceModel(
        plant_config=plant_config_wtk,
        tech_config={"model_inputs": {"performance_parameters": wind_plant_config}},
        driver_config={},
    )

    prob.model.add_subsystem("wind_resource", wind_resource, promotes=["*"])
    prob.model.add_subsystem("wind_plant", wind_plant, promotes=["*"])
    prob.setup()
    new_rating_MW = 5.5
    prob.set_val("wind_plant.wind_turbine_rating", new_rating_MW, units="MW")
    prob.run_model()

    expected_farm_capacity_MW = wind_plant_config["num_turbines"] * new_rating_MW

    with subtests.test("wind farm capacity"):
        assert (
            pytest.approx(
                prob.get_val("wind_plant.rated_electricity_production", units="MW")[0], rel=1e-6
            )
            == expected_farm_capacity_MW
        )

    with subtests.test("wind AEP matches electricity out"):
        assert pytest.approx(
            prob.get_val("wind_plant.annual_electricity_produced", units="MW*h/year")[0], rel=1e-6
        ) == np.sum(prob.get_val("wind_plant.electricity_out", units="MW"))

    with subtests.test("wind AEP value"):
        assert (
            pytest.approx(
                prob.get_val("wind_plant.annual_electricity_produced", units="MW*h/year")[0],
                rel=1e-6,
            )
            == 968681.3512372728
        )


@pytest.mark.regression
def test_wind_plant_pysam_change_n_turbines(plant_config_wtk, wind_plant_config, subtests):
    prob = om.Problem()

    wind_resource = WTKNLRDeveloperAPIWindResource(
        plant_config=plant_config_wtk,
        resource_config=plant_config_wtk["site"]["resource"]["wind_resource"][
            "resource_parameters"
        ],
        driver_config={},
    )

    wind_plant = PYSAMWindPlantPerformanceModel(
        plant_config=plant_config_wtk,
        tech_config={"model_inputs": {"performance_parameters": wind_plant_config}},
        driver_config={},
    )

    prob.model.add_subsystem("wind_resource", wind_resource, promotes=["*"])
    prob.model.add_subsystem("wind_plant", wind_plant, promotes=["*"])
    prob.setup()
    new_num_turbines = 100
    prob.set_val("wind_plant.num_turbines", new_num_turbines)
    prob.run_model()

    expected_farm_capacity_MW = new_num_turbines * wind_plant_config["turbine_rating_kw"] / 1e3

    with subtests.test("wind farm capacity"):
        assert (
            pytest.approx(
                prob.get_val("wind_plant.rated_electricity_production", units="MW")[0], rel=1e-6
            )
            == expected_farm_capacity_MW
        )

    with subtests.test("wind AEP matches electricity out"):
        assert pytest.approx(
            prob.get_val("wind_plant.annual_electricity_produced", units="MW*h/year")[0], rel=1e-6
        ) == np.sum(prob.get_val("wind_plant.electricity_out", units="MW"))

    with subtests.test("wind AEP value"):
        assert (
            pytest.approx(
                prob.get_val("wind_plant.annual_electricity_produced", units="MW*h/year")[0],
                rel=1e-6,
            )
            == 2027210.444644157
        )

    # Set a number of turbines exceeding the previous 300-turbine limit
    new_num_turbines = 400
    prob.set_val("wind_plant.num_turbines", new_num_turbines)
    prob.run_model()

    expected_farm_capacity_MW = new_num_turbines * wind_plant_config["turbine_rating_kw"] / 1e3

    with subtests.test("wind farm capacity with >300 turbines"):
        assert (
            pytest.approx(
                prob.get_val("wind_plant.rated_electricity_production", units="MW")[0], rel=1e-6
            )
            == expected_farm_capacity_MW
        )


@pytest.mark.regression
def test_wind_plant_pysam_change_turbine_design(plant_config_wtk, wind_plant_config, subtests):
    prob = om.Problem()
    # pysam_options = load_yaml(H2I_LIBRARY_DIR/"pysam_options_6MW.yaml")
    wind_resource = WTKNLRDeveloperAPIWindResource(
        plant_config=plant_config_wtk,
        resource_config=plant_config_wtk["site"]["resource"]["wind_resource"][
            "resource_parameters"
        ],
        driver_config={},
    )

    wind_plant_config["pysam_options"] = load_yaml(H2I_LIBRARY_DIR / "pysam_options_6MW.yaml")
    wind_plant_config["run_recalculate_power_curve"] = True
    wind_plant = PYSAMWindPlantPerformanceModel(
        plant_config=plant_config_wtk,
        tech_config={"model_inputs": {"performance_parameters": wind_plant_config}},
        driver_config={},
    )

    prob.model.add_subsystem("wind_resource", wind_resource, promotes=["*"])
    prob.model.add_subsystem("wind_plant", wind_plant, promotes=["*"])
    prob.setup()
    # below are from the NREL 5 MW
    new_rating_MW = 5.0
    new_rot_diam = 126
    new_hub_ht = 90.0
    prob.set_val("wind_plant.wind_turbine_rating", new_rating_MW, units="MW")
    prob.set_val("wind_plant.rotor_diameter", new_rot_diam, units="m")
    prob.set_val("wind_plant.hub_height", new_hub_ht, units="m")
    prob.run_model()

    expected_farm_capacity_MW = wind_plant_config["num_turbines"] * new_rating_MW

    with subtests.test("wind farm capacity"):
        assert (
            pytest.approx(
                prob.get_val("wind_plant.rated_electricity_production", units="MW")[0], rel=1e-6
            )
            == expected_farm_capacity_MW
        )

    with subtests.test("wind AEP matches electricity out"):
        assert pytest.approx(
            prob.get_val("wind_plant.annual_electricity_produced", units="MW*h/year")[0], rel=1e-6
        ) == np.sum(prob.get_val("wind_plant.electricity_out", units="MW"))

    with subtests.test("wind AEP value"):
        assert (
            pytest.approx(
                prob.get_val("wind_plant.annual_electricity_produced", units="MW*h/year")[0],
                rel=1e-6,
            )
            == 651355.1859674307
        )
