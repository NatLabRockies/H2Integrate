import numpy as np
import pytest
import openmdao.api as om
from pytest import fixture

from h2integrate.finances.profast_lco import ProFastLCO
from h2integrate.finances.profast_baseclass import BasicProFASTParameterConfig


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
    model_inputs = {"params": params, "capital_items": cap_items}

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


@pytest.mark.unit
def test_profast_params_config(profast_inputs_no1, subtests):
    profast_params = profast_inputs_no1["params"]
    profast_params["plant_life"] = 30
    profast_params["inflation_rate"] = 0.02
    profast_params["incidental_revenue"] = {"value": 0.0, "escalation": 0.03}
    profast_params["road_tax"] = {"value": 0.0, "escalation": 0.0}
    pf_config = BasicProFASTParameterConfig.from_dict(profast_params)
    pf_params = pf_config.as_dict()
    with subtests.test("Incidental revenue escalation rate"):
        assert pf_params["incidental revenue"]["escalation"] == 0.03

    with subtests.test("Road tax escalation rate"):
        assert pf_params["road tax"]["escalation"] == 0.0

    with subtests.test("Commodity escalation rate"):
        assert pf_params["commodity"]["escalation"] == 0.02

    with subtests.test("General inflation rate"):
        assert pf_params["general inflation rate"] == 0.02

    with subtests.test("Labor escalation rate"):
        assert pf_params["labor"]["escalation"] == 0.02

    with subtests.test("Maintenance escalation rate"):
        assert pf_params["maintenance"]["escalation"] == 0.02


@pytest.mark.unit
def test_profast_setup_without_simulation(
    profast_inputs_no1: dict, fake_filtered_tech_config: dict
) -> None:
    """Allow standalone annual finance inputs without timestep configuration."""
    problem = om.Problem(reports=False)
    plant_config = {
        "plant": {"plant_life": 30},
        "finance_parameters": {"model_inputs": profast_inputs_no1},
    }
    finance_model = ProFastLCO(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="electricity",
    )
    independent = om.IndepVarComp()
    independent.add_output("rated_electricity_production", 500000.0, units="kW")
    independent.add_output("capacity_factor", val=1.0, shape=30, units="unitless")
    problem.model.add_subsystem("ivc", independent, promotes=["*"])
    problem.model.add_subsystem(
        "finance",
        finance_model,
        promotes_inputs=["rated_electricity_production", "capacity_factor"],
    )

    problem.setup()

    assert finance_model.params.plant_life == 30


@pytest.mark.regression
def test_profast_comp(profast_inputs_no1, fake_filtered_tech_config, fake_cost_dict, subtests):
    mean_hourly_production = 500000.0
    prob = om.Problem()
    plant_config = {
        "plant": {
            "plant_life": 30,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no1},
    }
    pf = ProFastLCO(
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

    prob.run_model()

    lcoe = prob.get_val("pf.LCOE_no1", units="USD/(MW*h)")
    price = prob.get_val("pf.price_electricity_no1", units="USD/(MW*h)")

    wacc = prob.get_val("pf.wacc_electricity_no1", units="percent")
    crf = prob.get_val("pf.crf_electricity_no1", units="percent")
    profit_index = prob.get_val("pf.profit_index_electricity_no1", units="unitless")
    irr = prob.get_val("pf.irr_electricity_no1", units="percent")
    ipp = prob.get_val("pf.investor_payback_period_electricity_no1", units="yr")

    lcoe_breakdown = prob.get_val("pf.LCOE_no1_breakdown")

    with subtests.test("LCOE"):
        assert pytest.approx(lcoe[0], rel=1e-6) == 63.8181779

    with subtests.test("WACC"):
        assert pytest.approx(wacc[0], rel=1e-6) == 0.056453864

    with subtests.test("CRF"):
        assert pytest.approx(crf[0], rel=1e-6) == 0.0674704169

    with subtests.test("Profit Index"):
        assert pytest.approx(profit_index[0], rel=1e-6) == 2.12026237778

    with subtests.test("IRR"):
        assert pytest.approx(irr[0], rel=1e-6) == 0.0948

    with subtests.test("Investor payback period"):
        assert pytest.approx(ipp[0], rel=1e-6) == 8

    with subtests.test("LCOE == price"):
        assert pytest.approx(lcoe, rel=1e-6) == price

    with subtests.test("LCOE breakdown total"):
        assert pytest.approx(lcoe_breakdown["LCOE: Total ($/kW*h)"] * 1e3, rel=1e-6) == lcoe

    with subtests.test("Wind operating costs in LCOE breakdown"):
        assert lcoe_breakdown["LCOE: wind Variable OpEx ($/kW*h)"] == 0.0
        assert lcoe_breakdown["LCOE: wind OpEx ($/kW*h)"] > 0.0

    with subtests.test("Wind OpEx cost in LCOE breakdown"):
        assert (
            pytest.approx(lcoe_breakdown["LCOE: wind OpEx ($/kW*h)"], rel=1e-6)
            == 0.004815957232876712
        )

    with subtests.test("Natural gas OpEx and VarOpEx in breakdown"):
        assert (
            lcoe_breakdown["LCOE: natural_gas OpEx ($/kW*h)"]
            != lcoe_breakdown["LCOE: natural_gas Variable OpEx ($/kW*h)"]
        )

    with subtests.test("Natural Gas OpEx costs in LCOE breakdown"):
        assert (
            pytest.approx(lcoe_breakdown["LCOE: natural_gas Variable OpEx ($/kW*h)"], rel=1e-6)
            == 0.014944754999999997
        )
        assert (
            pytest.approx(lcoe_breakdown["LCOE: natural_gas OpEx ($/kW*h)"], rel=1e-6)
            == 0.0029186880319634705
        )


@pytest.mark.regression
def test_profast_comp_varying_install_period(
    profast_inputs_no1, fake_filtered_tech_config, fake_cost_dict, subtests
):
    plant_life = 30

    def _run_profast(install_period, refurb_period, refurb_cost_ratio):
        profast_inputs_no1["params"]["installation_time"] = install_period
        pv_refurb_schedule = np.zeros(plant_life)

        if refurb_cost_ratio is not None:
            fake_filtered_tech_config["solar"]["model_inputs"].update(
                {
                    "financial_parameters": {
                        "capital_items": {"replacement_cost_percent": refurb_cost_ratio}
                    }
                }
            )
            pv_refurb_schedule[refurb_period:plant_life:refurb_period] = 1.0

        else:
            if "financial_parameters" in fake_filtered_tech_config["solar"]["model_inputs"]:
                fake_filtered_tech_config["solar"]["model_inputs"].pop("financial_parameters")

        mean_hourly_production = 500000.0
        prob = om.Problem()
        plant_config = {
            "plant": {
                "plant_life": plant_life,
            },
            "finance_parameters": {"model_inputs": profast_inputs_no1},
        }
        pf = ProFastLCO(
            driver_config={},
            plant_config=plant_config,
            tech_config=fake_filtered_tech_config,
            commodity_type="electricity",
            description="no1",
        )
        ivc = om.IndepVarComp()

        ivc.add_output("rated_electricity_production", mean_hourly_production, units="kW")
        ivc.add_output(
            "capacity_factor", [1.0] * plant_config["plant"]["plant_life"], units="unitless"
        )

        prob.model.add_subsystem("ivc", ivc, promotes=["*"])
        prob.model.add_subsystem(
            "pf", pf, promotes=["rated_electricity_production", "capacity_factor"]
        )
        prob.setup()
        for variable, cost in fake_cost_dict.items():
            units = "USD" if "capex" in variable else "USD/year"
            prob.set_val(f"pf.{variable}", cost, units=units)

        prob.set_val("pf.replacement_schedule_solar", pv_refurb_schedule, units="unitless")

        prob.run_model()

        lcoe = prob.get_val("pf.LCOE_no1", units="USD/(MW*h)")[0]
        lco_breakdown = prob.get_val("pf.LCOE_no1_breakdown")
        return lcoe, lco_breakdown

    expected_lcoe_15month_no_refurb = 56.00525901301676
    expected_lcoe_15month_with_refurb = 56.098091501723886
    install_periods = [6, 12, 15, 18, 21, 24, 36]
    previous_lco = 0.0
    with subtests.test("No refurbishment, LCO increases with install period"):
        for prd in install_periods:
            lcoe, breakdown = _run_profast(prd, 8, None)
            assert lcoe > previous_lco, (
                f"install period of {prd} should be higher than {previous_lco:.2f}"
            )
            assert pytest.approx(lcoe, rel=1e-6) == breakdown["LCOE: Total ($/kW*h)"] * 1e3, (
                f"Install period {prd} LCO breakdown mismatch"
            )
            previous_lco = float(lcoe)

            if prd == 15:
                with subtests.test("LCOE at 15 months (without replacements)"):
                    assert pytest.approx(expected_lcoe_15month_no_refurb, rel=1e-6) == lcoe

    previous_lco = 0.0
    with subtests.test("With refurbishment, LCO increases with install period"):
        for prd in install_periods:
            lcoe, breakdown = _run_profast(prd, 8, 0.75)
            assert lcoe > previous_lco, (
                f"install period of {prd} should be higher than {previous_lco:.2f}"
            )
            assert pytest.approx(lcoe, rel=1e-6) == breakdown["LCOE: Total ($/kW*h)"] * 1e3, (
                f"Install period {prd} LCO breakdown mismatch"
            )
            previous_lco = float(lcoe)
            if prd == 15:
                with subtests.test("LCOE at 15 months (with replacements)"):
                    assert pytest.approx(expected_lcoe_15month_with_refurb, rel=1e-6) == lcoe

    previous_lco = 0.0
    with subtests.test("With 18 month install, LCO increases with more frequent refurbishments"):
        for refurb in np.arange(17, 1, -1):
            lcoe, breakdown = _run_profast(18, refurb, 0.75)
            assert lcoe > previous_lco, (
                f"refurb period of {refurb} should be higher than {previous_lco:.2f}"
            )
            assert pytest.approx(lcoe, rel=1e-6) == breakdown["LCOE: Total ($/kW*h)"] * 1e3, (
                f"Refurb period {refurb} LCO breakdown mismatch"
            )
            previous_lco = float(lcoe)


@pytest.mark.regression
def test_profast_comp_coproduct(
    profast_inputs_no1, fake_filtered_tech_config, fake_cost_dict, subtests
):
    mean_hourly_production = 500000.0  # kW*h
    grid_sell_price = 63.8181779 / 1e3  # USD/(kW*h)
    wind_sold_USD = [-1 * mean_hourly_production * 8760 * grid_sell_price] * 30
    fake_cost_dict.update({"varopex_adjusted_wind": wind_sold_USD})

    prob = om.Problem()
    plant_config = {
        "plant": {
            "plant_life": 30,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no1},
    }
    pf = ProFastLCO(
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

    prob.run_model()

    lcoe = prob.get_val("pf.LCOE_no1", units="USD/(MW*h)")
    price = prob.get_val("pf.price_electricity_no1", units="USD/(MW*h)")

    wacc = prob.get_val("pf.wacc_electricity_no1", units="percent")
    crf = prob.get_val("pf.crf_electricity_no1", units="percent")
    profit_index = prob.get_val("pf.profit_index_electricity_no1", units="unitless")
    irr = prob.get_val("pf.irr_electricity_no1", units="percent")
    ipp = prob.get_val("pf.investor_payback_period_electricity_no1", units="yr")

    lcoe_breakdown = prob.get_val("pf.LCOE_no1_breakdown")

    with subtests.test("LCOE"):
        assert pytest.approx(lcoe[0], abs=1e-6) == 0

    with subtests.test("WACC"):
        assert pytest.approx(wacc[0], rel=1e-6) == 0.056453864

    with subtests.test("CRF"):
        assert pytest.approx(crf[0], rel=1e-6) == 0.0674704169

    with subtests.test("Profit Index"):
        assert pytest.approx(profit_index[0], rel=1e-6) == 2.12026237778

    with subtests.test("IRR"):
        assert pytest.approx(irr[0], rel=1e-6) == 0.0948

    with subtests.test("Investor payback period"):
        assert pytest.approx(ipp[0], rel=1e-6) == 8

    with subtests.test("LCOE == price"):
        assert pytest.approx(lcoe, rel=1e-6) == price

    with subtests.test("LCOE breakdown total"):
        assert pytest.approx(lcoe_breakdown["LCOE: Total ($/kW*h)"] * 1e3, rel=1e-6) == lcoe


@pytest.mark.regression
def test_profast_comp_heat(profast_inputs_no1, fake_filtered_tech_config, fake_cost_dict, subtests):
    mean_hourly_production = 500000.0
    prob = om.Problem()
    plant_config = {
        "plant": {
            "plant_life": 30,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no1},
    }
    pf = ProFastLCO(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="heat",
        description="no1",
    )
    ivc = om.IndepVarComp()

    ivc.add_output("rated_heat_production", mean_hourly_production, units="MMBtu/h")
    ivc.add_output("capacity_factor", [1.0] * plant_config["plant"]["plant_life"], units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("pf", pf, promotes=["rated_heat_production", "capacity_factor"])
    prob.setup()
    for variable, cost in fake_cost_dict.items():
        units = "USD" if "capex" in variable else "USD/year"
        prob.set_val(f"pf.{variable}", cost, units=units)

    prob.run_model()

    with subtests.test("LCO-Heat"):
        assert (
            pytest.approx(prob.get_val("pf.LCOH_no1", units="USD/(MMBtu)")[0], rel=1e-6)
            == 63.8181779 * 1e-3
        )

    with subtests.test("WACC"):
        assert (
            pytest.approx(prob.get_val("pf.wacc_heat_no1", units="percent")[0], rel=1e-6)
            == 0.056453864
        )

    with subtests.test("CRF"):
        assert (
            pytest.approx(prob.get_val("pf.crf_heat_no1", units="percent")[0], rel=1e-6)
            == 0.0674704169
        )

    with subtests.test("Profit Index"):
        assert (
            pytest.approx(prob.get_val("pf.profit_index_heat_no1", units="unitless")[0], rel=1e-6)
            == 2.12026237778
        )


@pytest.mark.regression
def test_profast_comp_sales_tax(
    profast_inputs_no1, fake_filtered_tech_config, fake_cost_dict, subtests
):
    profast_inputs_no1["params"]["sales_tax_rate"] = 0.07
    mean_hourly_production = 500000.0
    mean_production_per_sec = mean_hourly_production / 3600  #
    prob = om.Problem()
    plant_config = {
        "plant": {
            "plant_life": 30,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no1},
    }
    pf = ProFastLCO(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="hydrogen",
        description="no1",
    )
    ivc = om.IndepVarComp()

    ivc.add_output("rated_hydrogen_production", mean_production_per_sec, units="kg/s")
    ivc.add_output("capacity_factor", [0.5] * plant_config["plant"]["plant_life"], units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("pf", pf, promotes=["rated_hydrogen_production", "capacity_factor"])
    prob.setup()
    for variable, cost in fake_cost_dict.items():
        units = "USD" if "capex" in variable else "USD/year"
        prob.set_val(f"pf.{variable}", cost, units=units)

    prob.run_model()

    lcoh = prob.get_val("pf.LCOH_no1", units="USD/kg")
    price = prob.get_val("pf.price_hydrogen_no1", units="USD/kg")
    lcoh_breakdown = prob.get_val("pf.LCOH_no1_breakdown")

    with subtests.test("LCOH"):
        assert pytest.approx(lcoh[0], rel=1e-6) == 0.13724339329249208

    with subtests.test("LCOH == price"):
        assert pytest.approx(lcoh, rel=1e-6) == price

    with subtests.test("LCOH breakdown total"):
        assert pytest.approx(lcoh_breakdown["LCOH: Total ($/kg*h/s)"] / 3600, rel=1e-6) == lcoh


@pytest.mark.regression
def test_profast_comp_sales_tax_different_units(
    profast_inputs_no1, fake_filtered_tech_config, fake_cost_dict, subtests
):
    # this is the same as test_profast_comp_sales_tax but sets the rated_hydrogen_production
    # in units of kg/h (instead of kg/s). This ensures that the ProFAST LCO model properly handles
    # different rate units (LCOH should not change for different rate units)
    profast_inputs_no1["params"]["sales_tax_rate"] = 0.07
    mean_hourly_production = 500000.0
    prob = om.Problem()
    plant_config = {
        "plant": {
            "plant_life": 30,
        },
        "finance_parameters": {"model_inputs": profast_inputs_no1},
    }
    pf = ProFastLCO(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="hydrogen",
        description="no1",
    )
    ivc = om.IndepVarComp()

    ivc.add_output("rated_hydrogen_production", mean_hourly_production, units="kg/h")
    ivc.add_output("capacity_factor", [0.5] * plant_config["plant"]["plant_life"], units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("pf", pf, promotes=["rated_hydrogen_production", "capacity_factor"])
    prob.setup()
    for variable, cost in fake_cost_dict.items():
        units = "USD" if "capex" in variable else "USD/year"
        prob.set_val(f"pf.{variable}", cost, units=units)

    prob.run_model()

    lcoh = prob.get_val("pf.LCOH_no1", units="USD/kg")
    price = prob.get_val("pf.price_hydrogen_no1", units="USD/kg")
    lcoh_breakdown = prob.get_val("pf.LCOH_no1_breakdown")

    with subtests.test("LCOH"):
        assert pytest.approx(lcoh[0], rel=1e-6) == 0.13724339329249208

    with subtests.test("LCOH == price"):
        assert pytest.approx(lcoh, rel=1e-6) == price

    with subtests.test("LCOH breakdown total"):
        assert pytest.approx(lcoh_breakdown["LCOH: Total ($/kg)"], rel=1e-6) == lcoh


@pytest.mark.regression
@pytest.mark.parametrize("use_slc", [True, False])
def test_profast_lco_warnings(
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
    pf = ProFastLCO(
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
    prob.set_val("pf.LCOE_no1", 123.0)

    with subtests.test("Test zero capacity warning"):
        expected_str = "has a zero capacity."
        with pytest.warns(UserWarning) as excinfo:
            prob.run_model()
        assert expected_str in str(excinfo.list[0].message)
        assert "default value of 1e12" in str(excinfo.list[0].message)

    with subtests.test("Test zero capacity value"):
        assert prob.get_val("pf.LCOE_no1", units="TUSD/(kW*h)")[0] == 1.0

    # Set capacity factor to 0
    prob.set_val("pf.rated_electricity_production", mean_hourly_production, units="kW")
    prob.set_val(
        "pf.capacity_factor", [0.0] * plant_config["plant"]["plant_life"], units="unitless"
    )
    prob.set_val("pf.LCOE_no1", 123.0)

    with subtests.test("Test zero capacity factor warning"):
        expected_str = "has a zero capacity factor."
        with pytest.warns(UserWarning) as excinfo:
            prob.run_model()
        assert expected_str in str(excinfo.list[0].message)
        assert "default value of 1e12" in str(excinfo.list[0].message)

    with subtests.test("Test zero capacity factor value"):
        assert prob.get_val("pf.LCOE_no1", units="TUSD/(kW*h)")[0] == 1.0


@pytest.mark.regression
def test_profast_lco_warnings_one_yr_zero(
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
    pf = ProFastLCO(
        driver_config={},
        plant_config=plant_config,
        tech_config=fake_filtered_tech_config,
        commodity_type="electricity",
        description="no1",
    )
    ivc = om.IndepVarComp()

    cf = [1.0] * plant_config["plant"]["plant_life"]
    cf[5] = 0.0
    ivc.add_output("rated_electricity_production", mean_hourly_production, units="kW")
    ivc.add_output("capacity_factor", cf, units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("pf", pf, promotes=["rated_electricity_production", "capacity_factor"])
    prob.setup()
    for variable, cost in fake_cost_dict.items():
        units = "USD" if "capex" in variable else "USD/year"
        prob.set_val(f"pf.{variable}", cost, units=units)

    with subtests.test("Test zero capacity factor warning"):
        expected_str = "has a zero capacity factor."
        with pytest.warns(UserWarning) as excinfo:
            prob.run_model()
        assert expected_str in str(excinfo.list[0].message)
        assert "default value of 1e12" in str(excinfo.list[0].message)

    with subtests.test("Test zero capacity factor value"):
        assert prob.get_val("pf.LCOE_no1", units="TUSD/(kW*h)")[0] == 1.0
