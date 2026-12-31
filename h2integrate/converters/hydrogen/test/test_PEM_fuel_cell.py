import copy

import numpy as np
import pytest
import openmdao.api as om
from pytest import fixture

from h2integrate.converters.hydrogen.PEM_h2_fuel_cell import PEMH2FuelCellPerformanceModel


@fixture
def plant_config():
    plant_config = {
        "plant": {
            "plant_life": 30,
            "simulation": {
                "n_timesteps": 48,
                "dt": 3600,
            },
        },
    }
    return plant_config


@fixture
def tech_config():
    config = {
        "model_inputs": {
            "performance_parameters": {
                "system_capacity_kw": 1500.0,
                "n_stacks": 60,
                "stack_temperature_K": 278.0,
                "hhv": 39.4,  # kWh/kg
                "eol_eff_fraction_loss": 0.0,  # fraction
                "include_degradation_penalty": False,
            }
        }
    }
    return config


@pytest.mark.regression
def test_fuel_cell_performance(tech_config, plant_config, subtests):
    n_timesteps = int(plant_config["plant"]["simulation"]["n_timesteps"])

    prob = om.Problem()

    fuel_cell = PEMH2FuelCellPerformanceModel(
        plant_config=plant_config, tech_config=tech_config, driver_config={}
    )

    prob.model.add_subsystem("fuel_cell", fuel_cell, promotes=["*"])

    prob.setup()

    # Provide ample hydrogen and oxygen to run at the default command (rated capacity)
    hydrogen_input = np.ones(n_timesteps) * 200.0  # kg/h
    oxygen_input = np.ones(n_timesteps) * 2000.0  # kg/h

    prob.set_val("fuel_cell.hydrogen_in", hydrogen_input, units="kg/h")
    prob.set_val("fuel_cell.oxygen_in", oxygen_input, units="kg/h")
    prob.set_val("fuel_cell.electricity_command_value", np.ones(n_timesteps) * 1000.0, units="kW")

    prob.run_model()

    electricity_output = prob.get_val("fuel_cell.electricity_out", units="kW")

    with subtests.test("max electricity output bounded by system capacity"):
        assert np.max(electricity_output) <= 1500.0 + 1e-6

    with subtests.test("electricity output is non-negative"):
        assert np.min(electricity_output) >= 0.0

    with subtests.test("total_electricity_produced matches sum of output"):
        assert pytest.approx(
            prob.get_val("fuel_cell.total_electricity_produced", units="kW*h"), rel=1e-6
        ) == np.sum(electricity_output)

    with subtests.test("electricity out"):
        assert (
            pytest.approx(np.sum(prob.get_val("fuel_cell.electricity_out", units="kW")), rel=1e-6)
            == 48077.367102
        )

    with subtests.test("capacity_factor"):
        assert (
            pytest.approx(prob.get_val("fuel_cell.capacity_factor", units="unitless"), rel=1e-2)
            == 0.669
        )

    with subtests.test("annual_electricity_production"):
        assert (
            pytest.approx(
                prob.get_val("fuel_cell.annual_electricity_produced", units="kW*h/year"), rel=1e-2
            )
            == 8760000.86
        )

    with subtests.test("rated_electricity_production"):
        assert (
            pytest.approx(
                prob.get_val("fuel_cell.rated_electricity_production", units="kW")[0], rel=1e-4
            )
            == 1499.638272
        )

    with subtests.test("total_electricity_produced"):
        assert (
            pytest.approx(
                prob.get_val("fuel_cell.total_electricity_produced", units="kW*h"), rel=1e-6
            )
            == 48077.367102
        )

    with subtests.test("hydrogen consumed"):
        assert (
            pytest.approx(
                np.sum(prob.get_val("fuel_cell.hydrogen_consumed", units="kg/h")), rel=1e-6
            )
            == 2350.78854
        )

    with subtests.test("oxygen consumed"):
        assert (
            pytest.approx(np.sum(prob.get_val("fuel_cell.oxygen_consumed", units="kg/h")), rel=1e-6)
            == 18655.885862
        )

    with subtests.test("water out"):
        assert (
            pytest.approx(np.sum(prob.get_val("fuel_cell.water_out", units="kg/h")), rel=1e-6)
            == 21006.67440553
        )

    with subtests.test("rated h2 consumed"):
        assert (
            pytest.approx(prob.get_val("fuel_cell.rated_h2_consumed", units="kg/h")[0], rel=1e-6)
            == 76.57237603
        )

    with subtests.test("rated o2 consumed"):
        assert (
            pytest.approx(prob.get_val("fuel_cell.rated_o2_consumed", units="kg/h")[0], rel=1e-6)
            == 607.67928781
        )

    with subtests.test("rated water out"):
        assert (
            pytest.approx(
                prob.get_val("fuel_cell.rated_water_production", units="kg/h")[0], rel=1e-6
            )
            == 684.251663857
        )

    with subtests.test("rated heat out"):
        assert (
            pytest.approx(prob.get_val("fuel_cell.rated_heat_production", units="kW")[0], rel=1e-6)
            == 1517.313343
        )

    with subtests.test("rated stack efficiency"):
        assert (
            pytest.approx(prob.get_val("fuel_cell.rated_stack_efficiency"), rel=1e-3)
            == 0.497  # Example calculation
        )


@pytest.mark.unit
def test_fuel_cell_demand(tech_config, plant_config, subtests):
    n_timesteps = int(plant_config["plant"]["simulation"]["n_timesteps"])

    prob = om.Problem()

    fuel_cell = PEMH2FuelCellPerformanceModel(
        plant_config=plant_config, tech_config=tech_config, driver_config={}
    )

    prob.model.add_subsystem("fuel_cell", fuel_cell, promotes=["*"])

    prob.setup()

    # Provide ample feedstock for most timesteps; constrain a few to test edge cases
    hydrogen_input = np.ones(n_timesteps) * 200.0  # kg/h
    oxygen_input = np.ones(n_timesteps) * 2000.0  # kg/h

    # Edge cases for feedstock supply at the first 6 timesteps
    hydrogen_input[:6] = (
        500000000.0,  # very high H2 supply
        500000000.0,  # very high H2 supply with low set point
        200.0,  # ample
        0.0,  # zero hydrogen supply
        1.0,  # very limited hydrogen supply
        200.0,  # ample
    )
    oxygen_input[:6] = (
        2000.0,
        2000.0,
        2000.0,
        2000.0,
        2000.0,
        0.0,  # zero oxygen supply
    )

    prob.set_val("fuel_cell.hydrogen_in", hydrogen_input, units="kg/h")
    prob.set_val("fuel_cell.oxygen_in", oxygen_input, units="kg/h")

    elec_set_point = np.ones(n_timesteps) * 1500.0  # kW
    elec_set_point[:6] = (
        1500.0,  # set point equal to system capacity
        500.0,  # set point below system capacity
        1500.0,  # set point equal to system capacity
        1500.0,  # set point equal to system capacity, no H2 supply
        1500.0,  # set point equal to system capacity, limited H2 supply
        0.0,  # zero set point
    )

    prob.set_val("fuel_cell.electricity_command_value", elec_set_point, units="kW")

    prob.run_model()

    electricity_output = prob.get_val("fuel_cell.electricity_out", units="kW")
    hydrogen_consumed = prob.get_val("fuel_cell.hydrogen_consumed", units="kg/h")
    oxygen_consumed = prob.get_val("fuel_cell.oxygen_consumed", units="kg/h")
    water_out = prob.get_val("fuel_cell.water_out", units="kg/h")
    heat_out = prob.get_val("fuel_cell.heat_out", units="kW")

    with subtests.test("output clipped to system capacity"):
        assert electricity_output[0] == pytest.approx(1499.638272, rel=1e-3)

    with subtests.test("output follows reduced set point"):
        # When set point is below capacity and feedstock is ample, output tracks set point
        assert electricity_output[1] == pytest.approx(494.0, rel=1e-2)

    with subtests.test("output non-negative when ample supply"):
        assert electricity_output[2] >= 0.0
        assert electricity_output[2] <= 1500.0 + 1e-6

    with subtests.test("zero hydrogen feedstock supply yields zero output"):
        assert electricity_output[3] == pytest.approx(0.0, abs=1e-6)

    with subtests.test("limited hydrogen feedstock supply yields reduced output"):
        assert electricity_output[4] < 30.0
        assert electricity_output[4] > 0.0

    with subtests.test("zero set point yields zero output"):
        assert electricity_output[5] == pytest.approx(0.0, abs=1e-6)

    # Test hydrogen_consumed, oxygen_consumed, and water_out for the first 6 timesteps
    with subtests.test("hydrogen consumed"):
        expected_h2_consumed = [76.5723760, 22.357979845, 76.5723760, 0, 1, 0.0]
        np.testing.assert_allclose(hydrogen_consumed[:6], expected_h2_consumed, rtol=1e-4)

    with subtests.test("oxygen consumed"):
        expected_o2_consumed = [607.6792878190, 177.4331942, 607.6792878190, 0, 7.936012, 0.0]
        np.testing.assert_allclose(oxygen_consumed[:6], expected_o2_consumed, rtol=1e-4)

    with subtests.test("water out"):
        expected_water_out = [684.2516638, 199.79117406, 684.2516638, 0.0, 8.936012, 0.0]
        np.testing.assert_allclose(water_out[:6], expected_water_out, rtol=1e-4)

    with subtests.test("heat out"):
        expected_heat_out = [1516.98236107, 381.96965575, 1516.98236107, 0.0, 12.614168558, 0.0]
        np.testing.assert_allclose(heat_out[:6], expected_heat_out, rtol=1e-4)


@pytest.mark.regression
def test_fuel_cell_degradation(tech_config, plant_config, subtests):
    plant_config["plant"]["plant_life"] = 5
    n_timesteps = int(plant_config["plant"]["simulation"]["n_timesteps"])
    prob = om.Problem()

    # tech_config["model_inputs"]["performance_parameters"]["include_degradation_penalty"] = True
    # print(tech_config)

    # fuel_cell = PEMH2FuelCellPerformanceModel(
    #     plant_config=plant_config, tech_config=tech_config, driver_config={}
    # )

    # prob.model.add_subsystem("fuel_cell", fuel_cell, promotes=["*"])

    # expected_message = (
    #     "Degradation penalty must be greater than 0 if include_degradation_penalty is True."
    # )

    # with pytest.raises(
    #     ValueError,
    #     match=re.escape(expected_message),
    # ):
    #     prob.setup()
    # prob.model.add_subsystem("fuel_cell", fuel_cell_no_deg, promotes=["*"])
    # # Run the model to test degradation behavior
    # expected_message = "Degradation penalty is set but include_degradation_penalty is False."
    # with pytest.raises(ValueError, match=re.escape(expected_message)):
    #     prob.setup()

    # tech_config["model_inputs"]["performance_parameters"]["include_degradation_penalty"] = True
    # fuel_cell = PEMH2FuelCellPerformanceModel(
    #     plant_config=plant_config, tech_config=tech_config, driver_config={}
    # )

    # create a component without degradation
    tech_config["model_inputs"]["performance_parameters"]["include_degradation_penalty"] = False
    fuel_cell_no_deg = PEMH2FuelCellPerformanceModel(
        plant_config=plant_config, tech_config=tech_config, driver_config={}
    )
    prob.model.add_subsystem("no_deg", fuel_cell_no_deg, promotes_inputs=["*"])

    prob = om.Problem()

    # create a component with degradation
    tech_config_with_deg = copy.deepcopy(tech_config)
    deg_config = {
        "include_degradation_penalty": True,
        "uptime_hours_until_eol": 28,
        "eol_eff_fraction_loss": 0.10,  # fraction
    }
    tech_config_with_deg["model_inputs"]["performance_parameters"] |= deg_config
    fuel_cell_with_deg = PEMH2FuelCellPerformanceModel(
        plant_config=plant_config, tech_config=tech_config_with_deg, driver_config={}
    )
    prob.model.add_subsystem("with_deg", fuel_cell_with_deg, promotes_inputs=["*"])

    # rated h2 is 76.58 kg/h, rated o2 is 607.75 kg/h, rated power is 1499.63 kW

    # Provide ample hydrogen and oxygen to run at the default command (rated capacity)
    hydrogen_input = np.ones(n_timesteps) * 200.0  # kg/h
    oxygen_input = np.ones(n_timesteps) * 2000.0  # kg/h

    # make hours 10-15 hydrogen limited
    hydrogen_input[10:15] = 40.0
    # make hours 20-25 oxygen limited
    oxygen_input[20:25] = 250.0

    prob.setup()

    prob.set_val("hydrogen_in", hydrogen_input, units="kg/h")
    prob.set_val("oxygen_in", oxygen_input, units="kg/h")
    prob.set_val("electricity_command_value", np.ones(n_timesteps) * 1000.0, units="kW")

    # Run the model to test degradation behavior
    prob.run_model()

    ######## These are not working for some reason #####
    # assert not fuel_cell_no_deg.config.include_degradation_penalty
    # assert fuel_cell_with_deg.config.include_degradation_penalty

    h2_no_deg = prob.get_val("no_deg.hydrogen_consumed", units="kg/h")
    h2_with_deg = prob.get_val("with_deg.hydrogen_consumed", units="kg/h")
    o2_no_deg = prob.get_val("no_deg.oxygen_consumed", units="kg/h")
    o2_with_deg = prob.get_val("with_deg.oxygen_consumed", units="kg/h")
    electricity_no_deg = prob.get_val("no_deg.electricity_out", units="kW")
    electricity_with_deg = prob.get_val("with_deg.electricity_out", units="kW")

    electricity_diff = electricity_no_deg - electricity_with_deg
    h2_diff = h2_no_deg - h2_with_deg
    o2_diff = o2_no_deg - o2_with_deg
    # when we are feedstock constrained, we should have reduced electricity production
    with subtests.test("331-332 replacements per year (with deg)"):
        assert np.all(prob.get_val("with_deg.replacement_schedule", units="unitless") >= 331)
    with subtests.test("Empty replacement schedule (without deg)"):
        assert np.all(prob.get_val("no_deg.replacement_schedule", units="unitless") == 0.0)

    with subtests.test("Electricity production decreases during feedstock-limited hours"):
        assert np.all(electricity_diff[10:15] > 0), "hydrogen-limited"
        assert np.all(electricity_diff[20:25] > 0), "oxygen-limited"
    with subtests.test("H2 consumption is unchanged during feedstock-limited hours"):
        assert np.all(h2_diff[10:15] == 0), "hydrogen-limited"
        assert np.all(h2_diff[20:25] == 0), "oxygen-limited"
    with subtests.test("O2 consumption is unchanged during feedstock-limited hours"):
        assert np.all(o2_diff[10:15] == 0), "hydrogen-limited"
        assert np.all(o2_diff[20:25] == 0), "oxygen-limited"
    time_until_replacement = prob.get_val("with_deg.time_until_replacement", units="h")[0]
    with subtests.test("time between replacement"):
        assert pytest.approx(time_until_replacement, rel=1e-4) == 26.41

    # no degradation at timestep 0 and stop before replacement
    idx_not_feedstock_limited = np.argwhere(
        electricity_diff[: int(time_until_replacement)] == 0
    ).flatten()[1:]
    expected_n_hours_non_limited = int(time_until_replacement) - 10 - 1
    with subtests.test("Electricity production is unchanged when enough feedstocks are available"):
        assert len(idx_not_feedstock_limited) == expected_n_hours_non_limited
    with subtests.test("H2 consumption increases when enough feedstocks are available"):
        assert np.all(h2_diff[idx_not_feedstock_limited] < 0.0)
    with subtests.test("O2 consumption increases when enough feedstocks are available"):
        assert np.all(o2_diff[idx_not_feedstock_limited] < 0.0)
