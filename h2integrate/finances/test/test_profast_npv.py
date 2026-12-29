from unittest.mock import MagicMock, patch

import numpy as np
import pytest
import openmdao.api as om
from pytest import fixture

from h2integrate.core.file_utils import load_yaml
from h2integrate.tools.profast_tools import (
    run_profast,
    load_profast_from_config,
    create_and_populate_profast,
)
from h2integrate.finances.profast_npv import ProFastNPV


@fixture
def profast_inputs_no1():
    params = {
        "analysis_start_year": 2032,
        "installation_time": 36,
        "inflation_rate": 0.0,
        "discount_rate": 0.0948,
        "debt_equity_ratio": 1.72,
        "property_tax_and_insurance": 0.015,
        "total_income_tax_rate": 0.2574,
        "capital_gains_tax_rate": 0.15,
        "sales_tax_rate": 0.00,
        "debt_interest_rate": 0.046,
        "debt_type": "Revolving debt",
        "loan_period_if_used": 0,
        "cash_onhand_months": 1,
        "admin_expense": 0.00,
    }
    cap_items = {"depr_type": "MACRS", "depr_period": 5, "refurb": [0.0]}
    model_inputs = {
        "commodity_sell_price": 0.04,  # USD/kWh for electricity
        "commodity_sell_price_units": "USD/(kW*h)",
        "params": params,
        "capital_items": cap_items,
    }

    return model_inputs


@fixture
def profast_inputs_no2():
    params = {
        "analysis_start_year": 2032,
        "installation_time": 36,
        "inflation_rate": 0.0,
        "discount_rate": 0.0615,
        "debt_equity_ratio": 2.82,
        "property_tax_and_insurance": 0.015,
        "total_income_tax_rate": 0.2574,
        "capital_gains_tax_rate": 0.15,
        "sales_tax_rate": 0.00,
        "debt_interest_rate": 0.0439,
        "debt_type": "Revolving debt",
        "loan_period_if_used": 0,
        "cash_onhand_months": 1,
        "admin_expense": 0.00,
    }
    cap_items = {"depr_type": "MACRS", "depr_period": 5, "refurb": [0.0]}

    model_inputs = {
        "commodity_sell_price": 0.07,  # USD/kWh for electricity
        "commodity_sell_price_units": "USD/(kW*h)",
        "params": params,
        "capital_items": cap_items,
    }

    return model_inputs


@fixture
def fake_filtered_tech_config():
    tech_config = {
        "wind": {"model_inputs": {}},
        "solar": {"model_inputs": {}},
        "battery": {"model_inputs": {}},
        "natural_gas": {"model_inputs": {}},
    }
    return tech_config


@fixture
def fake_cost_dict():
    fake_costs = {
        "capex_adjusted_wind": 950054634.1,
        "opex_adjusted_wind": 21093892.68,
        "varopex_adjusted_wind": [0.0] * 30,
        "capex_adjusted_solar": 6561339.6,
        "opex_adjusted_solar": 88372.77,
        "varopex_adjusted_solar": [0.0] * 30,
        "capex_adjusted_battery": 3402926,
        "opex_adjusted_battery": 779.27,
        "varopex_adjusted_battery": [0.0] * 30,
        "capex_adjusted_natural_gas": 1170731708.0,
        "opex_adjusted_natural_gas": 12783853.58,
        "varopex_adjusted_natural_gas": [65458026.9] * 30,
    }
    return fake_costs


@pytest.mark.regression
def test_profast_npv_no1_change_sell_price(
    profast_inputs_no1, fake_filtered_tech_config, fake_cost_dict, subtests
):
    mean_hourly_production = 500000.0
    prob = om.Problem()
    plant_config = {
        "plant": {
            "plant_life": 30,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no1},
    }
    pf = ProFastNPV(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="electricity",
        description="no1",
    )

    pf2 = ProFastNPV(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="electricity",
        description="no1_expensive",
    )

    ivc = om.IndepVarComp()

    ivc.add_output("rated_electricity_production", mean_hourly_production, units="kW")
    ivc.add_output("capacity_factor", [1.0] * plant_config["plant"]["plant_life"], units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("pf", pf, promotes=["rated_electricity_production", "capacity_factor"])
    prob.model.add_subsystem(
        "pf2", pf2, promotes=["rated_electricity_production", "capacity_factor"]
    )
    prob.setup()
    # set inputs for 'pf' with commodity sell price of 0.04 USD/(kW*h)
    for variable, cost in fake_cost_dict.items():
        units = "USD" if "capex" in variable else "USD/year"
        prob.set_val(f"pf.{variable}", cost, units=units)

    # set inputs for 'pf2' with commodity sell price of 0.07 USD/(kW*h)
    new_sell_price = 0.07
    prob.set_val("pf2.sell_price_electricity_no1_expensive", new_sell_price, units="USD/(kW*h)")

    for variable, cost in fake_cost_dict.items():
        units = "USD" if "capex" in variable else "USD/year"
        prob.set_val(f"pf2.{variable}", cost, units=units)

    prob.run_model()

    with subtests.test("Sell price for pf"):
        assert (
            pytest.approx(
                prob.get_val("pf.sell_price_electricity_no1", units="USD/(kW*h)"), rel=1e-6
            )
            == profast_inputs_no1["commodity_sell_price"]
        )

    with subtests.test("NPV with sell price of 0.04 USD/(kW*h)"):
        assert (
            pytest.approx(prob.get_val("pf.NPV_electricity_no1", units="USD")[0], rel=1e-6)
            == -580179388.883
        )

    with subtests.test("Sell price for pf2"):
        assert (
            pytest.approx(
                prob.get_val("pf2.sell_price_electricity_no1_expensive", units="USD/(kW*h)"),
                rel=1e-6,
            )
            == new_sell_price
        )

    with subtests.test("NPV is higher with higher commodity sell price"):
        assert (
            prob.get_val("pf2.NPV_electricity_no1_expensive", units="USD")
            > prob.get_val("pf.NPV_electricity_no1", units="USD")[0]
        )

    with subtests.test("NPV with sell price of 0.07 USD/(kW*h)"):
        assert (
            pytest.approx(
                prob.get_val("pf2.NPV_electricity_no1_expensive", units="USD")[0], rel=1e-6
            )
            == 150581030.887
        )


@pytest.mark.regression
def test_profast_npv_no2(
    temp_dir, profast_inputs_no2, fake_filtered_tech_config, fake_cost_dict, subtests
):
    mean_hourly_production = 500000.0
    prob = om.Problem()
    profast_inputs_no2["save_profast_config"] = True
    profast_inputs_no2["profast_outputs_dir"] = temp_dir
    profast_inputs_no2["overwrite_config"] = True
    plant_config = {
        "plant": {
            "plant_life": 30,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no2},
    }
    pf = ProFastNPV(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="electricity",
        description="no2",
    )

    ivc = om.IndepVarComp()
    ivc.add_output("rated_electricity_production", mean_hourly_production, units="kW")
    ivc.add_output("capacity_factor", [1.0] * plant_config["plant"]["plant_life"], units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("pf", pf, promotes=["rated_electricity_production", "capacity_factor"])
    prob.setup()
    for variable, cost in fake_cost_dict.items():
        units = "USD" if "capex" in variable else "USD/year"
        prob.set_val(f"pf.{variable}", cost, units=units)

    prob.run_model()

    with subtests.test("Sell price"):
        assert (
            pytest.approx(
                prob.get_val("pf.sell_price_electricity_no2", units="USD/(kW*h)"), rel=1e-6
            )
            == profast_inputs_no2["commodity_sell_price"]
        )

    with subtests.test("NPV"):
        assert (
            pytest.approx(prob.get_val("pf.NPV_electricity_no2", units="USD")[0], rel=1e-6)
            == 611288384.412
        )

    expected_config_fpath = temp_dir / "ProFastNPV_finance_subgroup_pf-electricity_no2_config.yaml"
    with subtests.test("Config file saved"):
        assert expected_config_fpath.is_file()

    profast_config = load_yaml(expected_config_fpath)

    with subtests.test("Sell price saved in config"):
        assert pytest.approx(
            profast_config["params"]["commodity"]["initial price"][4:], rel=1e-6
        ) == prob.get_val("pf.sell_price_electricity_no2", units="USD/(kW*h)")

    with subtests.test("Commodity units in config"):
        assert profast_config["params"]["commodity"]["unit"] == "kW*h"

    pf = create_and_populate_profast(profast_config)
    npv_from_config = pf.cash_flow(price=profast_config["params"]["commodity"]["initial price"])
    with subtests.test("NPV from ProFAST ran with saved config"):
        assert pytest.approx(npv_from_config, rel=1e-6) == 611288384.412

    sol, _, _ = run_profast(pf)
    with subtests.test("LCO from ProFAST ran with saved config (USD/MWh)"):
        assert pytest.approx(sol["lco"] * 1e3, rel=1e-6) == 53.37880579248
    with subtests.test("NPV from run_profast"):
        assert pytest.approx(sol["NPV"], rel=1e-4, abs=1e-6) == 2.682209014892578e-7


@pytest.mark.regression
def test_profast_npv_nonstandard_price_units(
    profast_inputs_no2, fake_filtered_tech_config, fake_cost_dict, subtests
):
    mean_hourly_production = 500000.0
    prob = om.Problem()

    profast_inputs_no2["commodity_sell_price_units"] = "USD/(kW*min)"

    plant_config = {
        "plant": {
            "plant_life": 30,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no2},
    }
    pf = ProFastNPV(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="electricity",
        description="no2",
    )

    ivc = om.IndepVarComp()
    ivc.add_output("rated_electricity_production", mean_hourly_production, units="kW")
    ivc.add_output("capacity_factor", [1.0] * plant_config["plant"]["plant_life"], units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("pf", pf, promotes=["rated_electricity_production", "capacity_factor"])
    prob.setup()
    for variable, cost in fake_cost_dict.items():
        units = "USD" if "capex" in variable else "USD/year"
        prob.set_val(f"pf.{variable}", cost, units=units)

    prob.set_val(
        "pf.sell_price_electricity_no2",
        profast_inputs_no2["commodity_sell_price"],
        units="USD/(kW*h)",
    )
    prob.run_model()

    with subtests.test("Sell price"):
        assert (
            pytest.approx(
                prob.get_val("pf.sell_price_electricity_no2", units="USD/(kW*h)"), rel=1e-6
            )
            == profast_inputs_no2["commodity_sell_price"]
        )

    with subtests.test("NPV"):
        assert (
            pytest.approx(prob.get_val("pf.NPV_electricity_no2", units="USD")[0], rel=1e-6)
            == 611288384.412
        )


@pytest.mark.regression
def test_profast_npv_across_different_production_units(
    profast_inputs_no2, fake_filtered_tech_config, fake_cost_dict, subtests
):
    expected_npv = 611288384.412
    mean_hourly_production = 500000.0  # kg/h
    mean_production_per_min = mean_hourly_production / 60  # kg/min
    prob = om.Problem()

    profast_inputs_no2["commodity_sell_price_units"] = "USD/kg"

    plant_config = {
        "plant": {
            "plant_life": 30,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no2},
    }
    pf1 = ProFastNPV(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="hydrogen",
        description="no2",
    )

    pf2 = ProFastNPV(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="hydrogen",
        description="no2",
    )

    # make one group with the production in units of kg/h
    per_hr_group = prob.model.add_subsystem("hourly", om.Group())
    ivc = om.IndepVarComp()

    ivc.add_output("rated_hydrogen_production", mean_hourly_production, units="kg/h")
    ivc.add_output("capacity_factor", [1.0] * plant_config["plant"]["plant_life"], units="unitless")

    per_hr_group.add_subsystem("ivc", ivc, promotes=["*"])
    per_hr_group.add_subsystem("pf", pf1, promotes=["rated_hydrogen_production", "capacity_factor"])

    # make another group with the production in units of kg/min
    per_min_group = prob.model.add_subsystem("minutely", om.Group())
    ivc = om.IndepVarComp()

    ivc.add_output("rated_hydrogen_production", mean_production_per_min, units="kg/min")
    ivc.add_output("capacity_factor", [1.0] * plant_config["plant"]["plant_life"], units="unitless")

    per_min_group.add_subsystem("ivc", ivc, promotes=["*"])
    per_min_group.add_subsystem(
        "pf", pf2, promotes=["rated_hydrogen_production", "capacity_factor"]
    )

    prob.setup()
    for variable, cost in fake_cost_dict.items():
        units = "USD" if "capex" in variable else "USD/year"
        prob.set_val(f"hourly.pf.{variable}", cost, units=units)
        prob.set_val(f"minutely.pf.{variable}", cost, units=units)

    prob.set_val(
        "hourly.pf.sell_price_hydrogen_no2",
        profast_inputs_no2["commodity_sell_price"],
        units="USD/kg",
    )
    prob.set_val(
        "minutely.pf.sell_price_hydrogen_no2",
        profast_inputs_no2["commodity_sell_price"],
        units="USD/kg",
    )
    prob.run_model()

    with subtests.test("Sell price"):
        assert (
            pytest.approx(
                prob.get_val("minutely.pf.sell_price_hydrogen_no2", units="USD/kg"), rel=1e-6
            )
            == profast_inputs_no2["commodity_sell_price"]
        )

    with subtests.test("NPV (hourly)"):
        assert (
            pytest.approx(prob.get_val("hourly.pf.NPV_hydrogen_no2", units="USD")[0], rel=1e-6)
            == expected_npv
        )
    with subtests.test("NPV (minutely)"):
        assert (
            pytest.approx(prob.get_val("minutely.pf.NPV_hydrogen_no2", units="USD")[0], rel=1e-6)
            == expected_npv
        )


@pytest.mark.regression
def test_profast_npv_multi_year_sell_price(
    profast_inputs_no2, fake_filtered_tech_config, fake_cost_dict, subtests
):
    mean_hourly_production = 500000.0
    prob = om.Problem()
    profast_inputs_no2["commodity_sell_price"] = [0.07] * 30
    plant_config = {
        "plant": {
            "plant_life": 30,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no2},
    }
    pf = ProFastNPV(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="electricity",
        description="no2",
    )

    ivc = om.IndepVarComp()
    ivc.add_output("rated_electricity_production", mean_hourly_production, units="kW")
    ivc.add_output("capacity_factor", [1.0] * plant_config["plant"]["plant_life"], units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("pf", pf, promotes=["rated_electricity_production", "capacity_factor"])
    prob.setup()
    for variable, cost in fake_cost_dict.items():
        units = "USD" if "capex" in variable else "USD/year"
        prob.set_val(f"pf.{variable}", cost, units=units)

    prob.run_model()

    with subtests.test("Sell price"):
        assert (
            pytest.approx(
                prob.get_val("pf.sell_price_electricity_no2", units="USD/(kW*h)"), rel=1e-6
            )
            == profast_inputs_no2["commodity_sell_price"]
        )

    with subtests.test("NPV"):
        assert (
            pytest.approx(prob.get_val("pf.NPV_electricity_no2", units="USD")[0], rel=1e-6)
            == 611288384.412
        )


@pytest.mark.regression
def test_profast_npv_multi_year_error(profast_inputs_no2, fake_filtered_tech_config, subtests):
    prob = om.Problem()
    profast_inputs_no2["commodity_sell_price"] = [0.07] * 10
    plant_config = {
        "plant": {
            "plant_life": 30,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no2},
    }
    mean_hourly_production = 500000.0
    pf = ProFastNPV(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="electricity",
        description="no2",
    )

    ivc = om.IndepVarComp()
    ivc.add_output("rated_electricity_production", mean_hourly_production, units="kW")
    ivc.add_output("capacity_factor", [1.0] * plant_config["plant"]["plant_life"], units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("pf", pf, promotes=["rated_electricity_production", "capacity_factor"])

    expected_message = "`commodity_sell_price` has an invalid length of 10"
    with subtests.test("Incorrect sell price length"):
        with pytest.raises(ValueError) as excinfo:
            prob.setup()
        assert expected_message in str(excinfo.value)


@pytest.mark.regression
def test_profast_npv_missing_sell_price(profast_inputs_no2, fake_filtered_tech_config, subtests):
    prob = om.Problem()
    profast_inputs_no2["commodity_sell_price"] = None
    plant_config = {
        "plant": {
            "plant_life": 30,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no2},
    }
    mean_hourly_production = 500000.0
    pf = ProFastNPV(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="electricity",
        description="no2",
    )

    ivc = om.IndepVarComp()
    ivc.add_output("rated_electricity_production", mean_hourly_production, units="kW")
    ivc.add_output("capacity_factor", [1.0] * plant_config["plant"]["plant_life"], units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("pf", pf, promotes=["rated_electricity_production", "capacity_factor"])

    expected_message = "commodity_sell_price is missing as an input"
    with subtests.test("Missing sell price"):
        with pytest.raises(ValueError) as excinfo:
            prob.setup()
        assert expected_message in str(excinfo.value)


@pytest.mark.regression
def test_profast_npv_with_inflation(
    profast_inputs_no2, fake_filtered_tech_config, fake_cost_dict, subtests
):
    price_escalation = 0.02  # 2% inflation in price
    pf_params = profast_inputs_no2["params"]
    pf_params["commodity"] = {"escalation": price_escalation}
    mean_hourly_production = 500000.0
    prob = om.Problem()

    years = np.arange(0, 34, 1)
    initial_price = 0.07
    # inflated_price = initial_price * ((1.0 + price_escalation) ** (years - 1))

    profast_inputs_no2["commodity_sell_price"] = [initial_price] * 30
    profast_inputs_no2["params"] = pf_params
    # profast_inputs_no2["params"]["inflation_rate"] = price_escalation  # 2% inflation
    plant_config = {
        "plant": {
            "plant_life": 30,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no2},
    }
    pf = ProFastNPV(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="electricity",
        description="no2",
    )

    ivc = om.IndepVarComp()
    ivc.add_output("rated_electricity_production", mean_hourly_production, units="kW")
    ivc.add_output("capacity_factor", [1.0] * plant_config["plant"]["plant_life"], units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("pf", pf, promotes=["rated_electricity_production", "capacity_factor"])
    prob.setup()
    for variable, cost in fake_cost_dict.items():
        units = "USD" if "capex" in variable else "USD/year"
        prob.set_val(f"pf.{variable}", cost, units=units)

    prob.run_model()

    with subtests.test("Sell price (flat rate)"):
        assert (
            pytest.approx(
                prob.get_val("pf.sell_price_electricity_no2", units="USD/(kW*h)"), rel=1e-6
            )
            == profast_inputs_no2["commodity_sell_price"]
        )

    # This NPV is about 2.2x times the NPV when inflation is zero
    with subtests.test("NPV"):
        assert (
            pytest.approx(prob.get_val("pf.NPV_electricity_no2", units="USD")[0], rel=1e-6)
            == 1427542124.9970489
        )

    nominal_price = np.concatenate(
        [np.zeros(4), prob.get_val("pf.sell_price_electricity_no2", units="USD/(kW*h)")]
    )

    # Remove inflation from nominal price
    real_price = nominal_price / ((1.0 + price_escalation) ** (years - 1))

    prob.set_val("pf.sell_price_electricity_no2", real_price[4:], units="USD/(kW*h)")
    prob.run_model()
    # Removing inflation from nominal price gives NPV of 0.4 what is what before
    with subtests.test("NPV (real sell price)"):
        assert (
            pytest.approx(prob.get_val("pf.NPV_electricity_no2", units="USD")[0], rel=1e-6)
            == 611288384.4121004
        )


@pytest.mark.regression
def test_profast_npv_uses_first_year_price_for_construction_padding(
    profast_inputs_no2,
    subtests,
):
    mock_pf = MagicMock()
    mock_pf.cash_flow.return_value = 123.0

    # A non-divisible by 12 installation period exercises the construction-year boundary case.
    profast_inputs_no2["params"]["installation_time"] = 14
    profast_inputs_no2["commodity_sell_price"] = [0.07] * 30
    plant_life = 30
    tech_config = {"grid": {"model_inputs": {}}}

    plant_config = {
        "plant": {
            "plant_life": plant_life,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no2},
    }

    mean_hourly_production = 500000.0
    prob = om.Problem()
    pf = ProFastNPV(
        driver_config={},
        plant_config=plant_config,
        tech_config=tech_config,
        commodity_type="electricity",
        description="no2",
    )

    ivc = om.IndepVarComp()
    ivc.add_output("rated_electricity_production", mean_hourly_production, units="kW")
    ivc.add_output("capacity_factor", [1.0] * plant_life, units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("pf", pf, promotes=["rated_electricity_production", "capacity_factor"])
    prob.setup()

    prob.set_val("pf.capex_adjusted_grid", 1.0e6, units="USD")
    prob.set_val("pf.opex_adjusted_grid", 1.0e4, units="USD/year")
    prob.set_val("pf.varopex_adjusted_grid", [0.0] * plant_life, units="USD/year")
    prob.set_val("pf.replacement_schedule_grid", [0.0] * plant_life, units="unitless")

    with patch.object(ProFastNPV, "populate_profast", return_value=mock_pf):
        prob.run_model()

    expected_prefix_len = 2
    expected_price = 0
    calculated_price = np.asarray(mock_pf.cash_flow.call_args.kwargs["price"], dtype=float)

    with subtests.test("Construction-year padding uses first sell price"):
        assert np.allclose(calculated_price[:expected_prefix_len], expected_price)

    with subtests.test("First operating year keeps same sell price"):
        assert calculated_price[expected_prefix_len + 1] == pytest.approx(0.07)

    with subtests.test("NPV uses mocked cash_flow return"):
        assert prob.get_val("pf.NPV_electricity_no2", units="USD")[0] == pytest.approx(123.0)

    with subtests.test("Sell price is weighted by production"):
        prob.set_val("capacity_factor", [0.2, 0.8] + [0.8] * (plant_life - 2))
        prob.set_val("pf.sell_price_electricity_no2", [100.0, 0.0] + [0.0] * (plant_life - 2))
        with patch.object(ProFastNPV, "populate_profast", return_value=mock_pf):
            prob.run_model()
        calculated_price = mock_pf.cash_flow.call_args.kwargs["price"]
        # The second finance year contains 2/12 of operating year 1 and 10/12 of year 2.
        assert calculated_price[expected_prefix_len + 1] == pytest.approx(100.0 / 21.0)


@pytest.mark.regression
@pytest.mark.parametrize("use_slc", [True, False])
def test_profast_npv_warnings(
    profast_inputs_no1, fake_filtered_tech_config, fake_cost_dict, subtests, use_slc
):
    mean_hourly_production = 500000.0
    prob = om.Problem()
    plant_config = {
        "plant": {
            "plant_life": 30,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no1},
    }
    if use_slc:
        plant_config["system_level_control"] = {}
    pf = ProFastNPV(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="electricity",
        description="no1",
    )
    ivc = om.IndepVarComp()

    ivc.add_output("rated_electricity_production", mean_hourly_production, units="kW")
    ivc.add_output("capacity_factor", [1.0] * plant_config["plant"]["plant_life"], units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("pf", pf, promotes=["rated_electricity_production", "capacity_factor"])
    prob.setup()
    for variable, cost in fake_cost_dict.items():
        units = "USD" if "capex" in variable else "USD/year"
        prob.set_val(f"pf.{variable}", cost, units=units)

    # Set rated capacity to 0
    prob.set_val("pf.rated_electricity_production", 0.0, units="kW")

    with subtests.test("Test zero capacity warning"):
        expected_str = "has a zero capacity."
        with pytest.warns(UserWarning) as excinfo:
            prob.run_model()
        assert expected_str in str(excinfo.list[0].message)
        assert str(excinfo.list[0].message).endswith("default value of -1e20")

    with subtests.test("Test zero capacity value"):
        assert prob.get_val("pf.NPV_electricity_no1", units="GUSD")[0] == -1e11

    # Set capacity factor to 0
    prob.set_val("pf.rated_electricity_production", mean_hourly_production, units="kW")
    prob.set_val(
        "pf.capacity_factor", [0.0] * plant_config["plant"]["plant_life"], units="unitless"
    )
    with subtests.test("Test zero capacity factor warning"):
        expected_str = "has a zero capacity factor."
        with pytest.warns(UserWarning) as excinfo:
            prob.run_model()
        assert expected_str in str(excinfo.list[0].message)
        assert str(excinfo.list[0].message).endswith("default value of -1e20")

    with subtests.test("Test zero capacity factor value"):
        assert prob.get_val("pf.NPV_electricity_no1", units="GUSD")[0] == -1e11


@pytest.mark.regression
def test_profast_npv_save_and_load_config(
    profast_inputs_no1, fake_filtered_tech_config, fake_cost_dict, tmp_path, subtests
):
    model_inputs = profast_inputs_no1 | {
        "save_profast_config": True,
        "overwrite_config": True,
        "profast_outputs_format": "file",
        "profast_outputs_dir": str(tmp_path),
    }
    plant_config = {
        "plant": {"plant_life": 30},
        "finance_parameters": {
            "model_inputs": model_inputs,
            "finance_group_name": "npv_group",
            "finance_subgroup_name": None,
        },
    }
    prob = om.Problem()
    ivc = om.IndepVarComp()
    ivc.add_output("rated_electricity_production", 500000.0, units="kW")
    ivc.add_output("capacity_factor", [1.0] * 30, units="unitless")
    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem(
        "pf",
        ProFastNPV(
            driver_config={"general": {"folder_output": str(tmp_path)}},
            plant_config=plant_config,
            tech_config=fake_filtered_tech_config,
            commodity_type="electricity",
            description="no1",
        ),
        promotes=["rated_electricity_production", "capacity_factor"],
    )
    prob.setup()
    for variable, cost in fake_cost_dict.items():
        units = "USD" if "capex" in variable else "USD/year"
        prob.set_val(f"pf.{variable}", cost, units=units)
    prob.run_model()

    config_files = list(tmp_path.rglob("*_config.yaml"))
    with subtests.test("saved config file exists"):
        assert len(config_files) == 1

    if len(config_files) == 1:
        saved_config = load_yaml(config_files[0])
        with subtests.test("saved config contains NPV sell-price profile"):
            assert "initial price" in saved_config["params"]["commodity"]

        _pf, results = load_profast_from_config(config_files[0], solve=False)
        with subtests.test("loaded config does not solve for a price"):
            assert "sol" not in results
        with subtests.test("loaded NPV matches H2Integrate NPV"):
            assert (
                pytest.approx(results["npv"], rel=1e-8)
                == prob.get_val("pf.NPV_electricity_no1", units="USD")[0]
            )
