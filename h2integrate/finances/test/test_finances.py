import copy

import numpy as np
import pandas as pd
import pytest
import openmdao.api as om
from pytest import approx

from h2integrate import (
    EXAMPLE_DIR,
    H2IntegrateModel,
    load_tech_yaml,
    load_plant_yaml,
    load_driver_yaml,
)
from h2integrate.finances.profast_lco import ProFastLCO


@pytest.fixture(scope="module")
def model_configs():
    """Base plant, tech, and driver configs for testing."""
    plant_config = {
        "finance_parameters": {
            "finance_model": "ProFastLCO",
            "model_inputs": {
                "params": {
                    "analysis_start_year": 2022,
                    "installation_time": 24,
                    "inflation_rate": 0.02,
                    "discount_rate": 0.08,
                    "debt_equity_ratio": 2.3333333333333335,
                    "property_tax_and_insurance": 0.015,
                    "total_income_tax_rate": 0.21,
                    "capital_gains_tax_rate": 0.15,
                    "sales_tax_rate": 0.07,
                    "debt_interest_rate": 0.05,
                    "debt_type": "Revolving debt",
                    "loan_period_if_used": 10,
                    "cash_onhand_months": 6,
                    "admin_expense": 0.03,
                },
                "capital_items": {
                    "depr_type": "Straight line",
                    "depr_period": 20,
                },
            },
            "cost_adjustment_parameters": {
                "target_dollar_year": 2022,
                "cost_year_adjustment_inflation": 0.0,
            },
        },
        "plant": {
            "plant_life": 30,
            "simulation": {
                "dt": 3600,
                "n_timesteps": 8760,
            },
            "grid_connection": True,
            "ppa_price": 0.05,
        },
    }

    tech_config = {
        "electrolyzer": {
            "model_inputs": {
                "financial_parameters": {
                    "capital_items": {
                        "depr_period": 10,
                        "replacement_cost_percent": 0.1,
                    }
                }
            }
        },
    }

    driver_config = {"general": {}}
    return plant_config, tech_config, driver_config


@pytest.mark.regression
def test_electrolyzer_refurb_results(subtests, model_configs, temp_dir):
    plant_config, tech_config, driver_config = model_configs
    prob = om.Problem()

    # change name of tech to make sure that the refurb works with names
    # that contain, not just match "electrolyzer"
    edited_tech_config = {"electrolyzer1": copy.deepcopy(tech_config["electrolyzer"])}
    driver_config["general"]["folder_output"] = temp_dir
    plant_config["finance_parameters"]["model_inputs"]["save_profast_results"] = True

    comp = ProFastLCO(
        plant_config=plant_config,
        tech_config=edited_tech_config,
        driver_config=driver_config,
        commodity_type="hydrogen",
    )
    annual_h2 = 4.0e5
    rated_h2_pr_hr = annual_h2 / 8760
    capacity_factor = [1.0] * 30
    ivc = om.IndepVarComp()
    ivc.add_output("rated_hydrogen_production", rated_h2_pr_hr, units="kg/h")
    ivc.add_output("capacity_factor", capacity_factor, units="unitless")
    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("comp", comp, promotes=["*"])

    prob.setup()

    prob.set_val("capex_adjusted_electrolyzer1", 1.0e7, units="USD")
    prob.set_val("opex_adjusted_electrolyzer1", 1.0e4, units="USD/year")

    refurb_schedule = np.zeros(30)
    replacement_period = round(5.0e3 / 8760)
    refurb_schedule[replacement_period:30:replacement_period] = 1.0
    prob.set_val("replacement_schedule_electrolyzer1", refurb_schedule, units="unitless")

    prob.run_model()

    with subtests.test("LCOH value"):
        assert prob.get_val("LCOH", units="USD/kg")[0] == pytest.approx(3.9526169669, abs=1e-7)

    yearly_prices_fpath = (
        temp_dir / "ProFastLCO_finance_subgroup_comp-hydrogen_profast_price_breakdown.csv"
    )

    pf_breakdown = pd.read_csv(yearly_prices_fpath, index_col=["Name", "Type"])
    pf_breakdown = pf_breakdown.drop(columns=["Unnamed: 0", "NPV"])
    # capital costs are of type "Financing cash outflow"
    pem_costs = pf_breakdown.loc["electrolyzer1", "Financing cash outflow"]

    # this is to maintain compatability with different pandas versions
    if isinstance(pem_costs, pd.DataFrame):
        pem_costs = pem_costs.to_dict(orient="list")
    if isinstance(pem_costs, pd.Series):
        pem_costs = pem_costs.to_dict()
    if isinstance(pem_costs["Year 0 Amount"], list):
        pem_costs = {k: v[0] for k, v in pem_costs.items()}

    with subtests.test("pem_costs contains 33 years"):
        assert len(pem_costs) == 33

    with subtests.test("Electrolyzer CapEx applied in Year 0"):
        # Year 0 is the full capex amount
        assert (
            pem_costs["Year 0 Amount"]
            == prob.get_val("capex_adjusted_electrolyzer1", units="USD")[0]
        )

    with subtests.test("No replacement costs during installation"):
        # Year 1 and 2 are construction years
        construction_year_cols = ["Year 1 Amount", "Year 2 Amount"]
        assert all(pem_costs[c] == 0 for c in construction_year_cols)

    # Year 1, 2, 3 should have 0 costs
    # Year 3 is first year of operation, which doesn't have a replacement
    operational_start_year = 3
    replacement_year_cols = [
        f"Year {y} Amount" for y in range(operational_start_year, operational_start_year + 30, 1)
    ]
    with subtests.test("Replacement costs occur in operational years"):
        assert all(
            pem_costs[c] > 0 for i, c in enumerate(replacement_year_cols) if refurb_schedule[i] > 0
        )


@pytest.mark.regression
def test_electrolyzer_refurb_results_18_months(subtests, model_configs, temp_dir):
    plant_config, tech_config, driver_config = model_configs
    prob = om.Problem()

    # change name of tech to make sure that the refurb works with names
    # that contain, not just match "electrolyzer"
    edited_tech_config = {"electrolyzer1": copy.deepcopy(tech_config["electrolyzer"])}
    # edited_tech_config["electrolyzer1"]["model_inputs"].pop("financial_parameters")
    driver_config["general"]["folder_output"] = temp_dir
    plant_config["finance_parameters"]["model_inputs"]["save_profast_results"] = True
    plant_config["finance_parameters"]["model_inputs"]["params"]["installation_time"] = 18
    plant_config["finance_parameters"]["model_inputs"]["params"]["analysis_start_year"] = 2020
    comp = ProFastLCO(
        plant_config=plant_config,
        tech_config=edited_tech_config,
        driver_config=driver_config,
        commodity_type="hydrogen",
    )
    annual_h2 = 4.0e5
    rated_h2_pr_hr = annual_h2 / 8760
    capacity_factor = [1.0] * 30
    ivc = om.IndepVarComp()
    ivc.add_output("rated_hydrogen_production", rated_h2_pr_hr, units="kg/h")
    ivc.add_output("capacity_factor", capacity_factor, units="unitless")
    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("comp", comp, promotes=["*"])

    prob.setup()

    prob.set_val("capex_adjusted_electrolyzer1", 1.0e7, units="USD")
    prob.set_val("opex_adjusted_electrolyzer1", 1.0e4, units="USD/year")

    refurb_schedule = np.zeros(30)
    replacement_period = 4
    refurb_schedule[replacement_period:30:replacement_period] = 1.0
    prob.set_val("replacement_schedule_electrolyzer1", refurb_schedule, units="unitless")

    prob.run_model()

    with subtests.test("LCOH value"):
        assert prob.get_val("LCOH", units="USD/kg")[0] == pytest.approx(2.197455051828032, abs=1e-7)


@pytest.mark.regression
def test_modified_lcoe_calc():
    # Set up paths
    example_case_dir = EXAMPLE_DIR / "01_onshore_steel_mn"

    tech_config = load_tech_yaml(example_case_dir / "tech_config.yaml")
    plant_config = load_plant_yaml(example_case_dir / "plant_config.yaml")
    driver_config = load_driver_yaml(example_case_dir / "driver_config.yaml")
    finance_inputs = plant_config["finance_parameters"]["finance_groups"].pop("profast_model")
    plant_config_filtered = {k: v for k, v in plant_config.items() if k != "finance_parameters"}
    plant_config_filtered.update({"finance_parameters": finance_inputs})
    # Run ProFastLCO with loaded configs
    prob = om.Problem()
    comp = ProFastLCO(
        plant_config=plant_config_filtered,
        tech_config=tech_config["technologies"],
        driver_config=driver_config,
        commodity_type="electricity",
    )
    ivc = om.IndepVarComp()

    aep = 2.0e7
    rated_elec_pr_hr = aep / 8760
    capacity_factor = [1.0] * 30
    ivc.add_output("rated_electricity_production", rated_elec_pr_hr, units="kW")
    ivc.add_output("capacity_factor", capacity_factor, units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("comp", comp, promotes=["*"])

    prob.setup()

    prob.set_val("capex_adjusted_wind", 2.0e7, units="USD")
    prob.set_val("opex_adjusted_wind", 2.0e4, units="USD/year")
    prob.set_val("capex_adjusted_electrolyzer", 1.0e7, units="USD")
    prob.set_val("opex_adjusted_electrolyzer", 1.0e4, units="USD/year")
    prob.set_val("capex_adjusted_h2_storage", 5.0e6, units="USD")
    prob.set_val("opex_adjusted_h2_storage", 5.0e3, units="USD/year")
    prob.set_val("capex_adjusted_steel", 3.0e6, units="USD")
    prob.set_val("opex_adjusted_steel", 3.0e3, units="USD/year")
    refurb_schedule = np.zeros(30)
    replacement_period = round(80000.0 / 8760)
    refurb_schedule[replacement_period:30:replacement_period] = 1.0
    prob.set_val("replacement_schedule_electrolyzer", refurb_schedule, units="unitless")

    prob.run_model()

    assert prob.get_val("LCOE", units="USD/(MW*h)")[0] == pytest.approx(209.57888071, abs=1e-7)


@pytest.mark.regression
def test_lcoe_with_selected_technologies():
    # Set up paths
    example_case_dir = EXAMPLE_DIR / "01_onshore_steel_mn"

    tech_config = load_tech_yaml(example_case_dir / "tech_config.yaml")
    plant_config = load_plant_yaml(example_case_dir / "plant_config.yaml")
    driver_config = load_driver_yaml(example_case_dir / "driver_config.yaml")

    # Only include selected technologies in metrics
    plant_config["finance_parameters"]["finance_subgroups"]["electricity"]["technologies"] = [
        "wind",
        "steel",
    ]
    finance_inputs = plant_config["finance_parameters"]["finance_groups"].pop("profast_model")
    plant_config_filtered = {k: v for k, v in plant_config.items() if k != "finance_parameters"}
    plant_config_filtered.update({"finance_parameters": finance_inputs})

    prob = om.Problem()
    comp = ProFastLCO(
        plant_config=plant_config_filtered,
        tech_config=tech_config["technologies"],
        driver_config=driver_config,
        commodity_type="electricity",
    )
    ivc = om.IndepVarComp()

    aep = 2.0e7
    rated_elec_pr_hr = aep / 8760
    capacity_factor = [1.0] * 30
    ivc.add_output("rated_electricity_production", rated_elec_pr_hr, units="kW")
    ivc.add_output("capacity_factor", capacity_factor, units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("comp", comp, promotes=["*"])

    prob.setup()

    prob.set_val("capex_adjusted_wind", 2.0e7, units="USD")
    prob.set_val("opex_adjusted_wind", 2.0e4, units="USD/year")
    prob.set_val("capex_adjusted_electrolyzer", 1.0e7, units="USD")
    prob.set_val("opex_adjusted_electrolyzer", 1.0e4, units="USD/year")
    prob.set_val("capex_adjusted_h2_storage", 5.0e6, units="USD")
    prob.set_val("opex_adjusted_h2_storage", 5.0e3, units="USD/year")
    prob.set_val("capex_adjusted_steel", 3.0e6, units="USD")
    prob.set_val("opex_adjusted_steel", 3.0e3, units="USD/year")
    refurb_schedule = np.zeros(30)
    replacement_period = round(80000.0 / 8760)
    refurb_schedule[replacement_period:30:replacement_period] = 1.0
    prob.set_val("replacement_schedule_electrolyzer", refurb_schedule, units="unitless")

    prob.run_model()

    assert prob.get_val("LCOE", units="USD/(MW*h)")[0] == pytest.approx(209.57888071, abs=1e-6)


@pytest.mark.integration
def test_lcoe_price_drives_profast_npv_to_zero(subtests):
    n_timesteps = 8760
    plant_life = 30
    grid_setpoint = 40000.0  # kW

    shared_params = {
        "analysis_start_year": 2032,
        "installation_time": 14,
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

    def build_h2i(inflation_rate):
        params = shared_params.copy()
        params["inflation_rate"] = inflation_rate
        h2i = H2IntegrateModel(
            {
                "name": "lcoe_npv_handoff_integration",
                "system_summary": "Validate ProFast LCOE->NPV handoff on full H2I model",
                "driver_config": {"general": {"create_om_reports": False}},
                "technology_config": {
                    "technologies": {
                        "grid": {
                            "performance_model": {"model": "GridPerformanceModel"},
                            "cost_model": {"model": "GridCostModel"},
                            "model_inputs": {
                                "shared_parameters": {"interconnection_size": 100000.0},
                                "cost_parameters": {
                                    "cost_year": 2022,
                                    "interconnection_capex_per_kw": 50.0,
                                    "interconnection_opex_per_kw": 2.0,
                                    "fixed_interconnection_cost": 100000.0,
                                    "electricity_buy_price": None,
                                    "electricity_sell_price": 0.05,
                                },
                            },
                        }
                    }
                },
                "plant_config": {
                    "plant": {
                        "plant_life": plant_life,
                        "simulation": {
                            "n_timesteps": n_timesteps,
                            "dt": 3600,
                        },
                    },
                    "finance_parameters": {
                        "finance_groups": {
                            "lco": {
                                "finance_model": "ProFastLCO",
                                "model_inputs": {
                                    "params": params.copy(),
                                    "capital_items": {
                                        "depr_type": "MACRS",
                                        "depr_period": 5,
                                        "refurb": [0.0],
                                    },
                                },
                            },
                            "npv": {
                                "finance_model": "ProFastNPV",
                                "model_inputs": {
                                    "commodity_sell_price": 0.04,
                                    "commodity_sell_price_units": "USD/(kW*h)",
                                    "params": params.copy(),
                                    "capital_items": {
                                        "depr_type": "MACRS",
                                        "depr_period": 5,
                                        "refurb": [0.0],
                                    },
                                },
                            },
                        },
                        "cost_adjustment_parameters": {
                            "target_dollar_year": 2022,
                            "cost_year_adjustment_inflation": 0.0,
                        },
                        "finance_subgroups": {
                            "electricity": {
                                "commodity": "electricity",
                                "commodity_stream": "grid",
                                "commodity_desc": "all_electricity",
                                "technologies": ["grid"],
                                "finance_groups": ["lco", "npv"],
                            }
                        },
                    },
                },
            }
        )
        h2i.setup()
        h2i.prob.set_val(
            "grid.electricity_set_point", np.full(n_timesteps, grid_setpoint), units="kW"
        )
        h2i.run()
        return h2i

    commodity_desc = "all_electricity"
    lcoe_var = f"finance_subgroup_electricity.LCOE_{commodity_desc}_lco"
    sell_price_var = f"finance_subgroup_electricity.sell_price_electricity_{commodity_desc}_npv"
    npv_var = f"finance_subgroup_electricity.NPV_electricity_{commodity_desc}_npv"

    with subtests.test("Zero inflation rerun"):
        h2i_not_inflated = build_h2i(0.0)
        lcoe_not_inflated = float(h2i_not_inflated.prob.get_val(lcoe_var, units="USD/(kW*h)")[0])
        h2i_not_inflated.prob.set_val(sell_price_var, lcoe_not_inflated, units="USD/(kW*h)")
        h2i_not_inflated.prob.run_model()
        npv_not_inflated = float(h2i_not_inflated.prob.get_val(npv_var, units="USD")[0])
        assert npv_not_inflated == pytest.approx(0.0, abs=1e-3)
    with subtests.test("zero inflation lcoe value"):
        assert lcoe_not_inflated * 1e3 == pytest.approx(1.5460817448635422, abs=1e-4)

    with subtests.test("Nonzero inflation rerun"):
        h2i_inflated = build_h2i(0.02)
        lcoe_inflated = float(h2i_inflated.prob.get_val(lcoe_var, units="USD/(kW*h)")[0])
        h2i_inflated.prob.set_val(sell_price_var, lcoe_inflated, units="USD/(kW*h)")
        h2i_inflated.prob.run_model()
        npv_inflated = float(h2i_inflated.prob.get_val(npv_var, units="USD")[0])
        assert npv_inflated == pytest.approx(0.0, abs=1e-3)
    with subtests.test("nonzero inflation lcoe value"):
        assert lcoe_inflated * 1e3 == pytest.approx(1.3697094113085266, abs=1e-4)


@pytest.mark.integration
def test_profast_config_provided():
    """Test that inputting ProFAST parameters gives same LCOH as specifying finance
    parameters directly (as is done in `test_electrolyzer_refurb_results`). Output
    based on output from `test_electrolyzer_refurb_results()` at time of writing.
    """

    pf_params = {
        "installation_time": 24,
        "analysis_start_year": 2024,
        "inflation_rate": 0.02,
        "demand rampup": 0,
        "operating life": 30,
        "installation months": 24,
        "TOPC": {"unit price": 0.0, "decay": 0.0, "support utilization": 0.0, "sunset years": 0},
        "commodity": {"name": "Hydrogen", "unit": "kg", "initial price": 100, "escalation": 0.02},
        "annual operating incentive": {
            "value": 0.0,
            "decay": 0.0,
            "sunset years": 0,
            "taxable": True,
        },
        "incidental revenue": {"value": 0.0, "escalation": 0.0},
        "credit card fees": 0,
        "sales tax": 0.07,
        "road tax": {"value": 0.0, "escalation": 0.0},
        "labor": {"value": 0.0, "rate": 0.0, "escalation": 0.0},
        "maintenance": {"value": 0, "escalation": 0.02},
        "rent": {"value": 0, "escalation": 0.02},
        "license and permit": {"value": 0, "escalation": 0.02},
        "non depr assets": 0.0,
        "end of proj sale non depr assets": 0.0,
        "installation cost": {
            "value": 0,
            "depr type": "Straight line",
            "depr period": 4,
            "depreciable": False,
        },
        "one time cap inct": {
            "value": 0.0,
            "depr type": "MACRS",
            "depr period": 3,
            "depreciable": True,
        },
        "property tax and insurance": 0.015,
        "admin expense": 0.03,
        "tax loss carry forward years": 0,
        "capital gains tax rate": 0.15,
        "tax losses monetized": True,
        "sell undepreciated cap": True,
        "loan period if used": 10,
        "debt equity ratio of initial financing": 2.3333333333333335,
        "debt interest rate": 0.05,
        "debt type": "Revolving debt",
        "total income tax rate": 0.21,
        "cash onhand": 6,
        "general inflation rate": 0.02,
        "leverage after tax nominal discount rate": 0.08,
    }
    plant_config = {
        "finance_parameters": {
            "finance_model": "ProFastLCO",
            "model_inputs": {
                "params": pf_params,
                "capital_items": {
                    "depr_type": "Straight line",
                    "depr_period": 20,
                },
            },
            "cost_adjustment_parameters": {
                "target_dollar_year": 2022,
                "cost_year_adjustment_inflation": 0.0,
            },
        },
        "plant": {
            "plant_life": 30,
            "cost_year": 2022,
            "grid_connection": True,
            "ppa_price": 0.05,
        },
        "policy_parameters": {
            "electricity_itc": 0.3,
            "h2_storage_itc": 0.3,
            "electricity_ptc": 25,
            "h2_ptc": 3,
        },
    }

    tech_config = {
        "electrolyzer": {
            "model_inputs": {
                "financial_parameters": {
                    "capital_items": {
                        "depr_period": 10,
                        "replacement_cost_percent": 0.1,
                    }
                }
            }
        },
    }

    driver_config = {"general": {}}

    prob = om.Problem()
    comp = ProFastLCO(
        plant_config=plant_config,
        tech_config=tech_config,
        driver_config=driver_config,
        commodity_type="hydrogen",
    )
    ivc = om.IndepVarComp()
    annual_h2 = 4.0e5
    rated_h2_pr_hr = annual_h2 / 8760
    capacity_factor = [1.0] * 30
    ivc = om.IndepVarComp()
    ivc.add_output("rated_hydrogen_production", rated_h2_pr_hr, units="kg/h")
    ivc.add_output("capacity_factor", capacity_factor, units="unitless")

    prob.model.add_subsystem("ivc", ivc, promotes=["*"])
    prob.model.add_subsystem("comp", comp, promotes=["*"])

    prob.setup()

    prob.set_val("capex_adjusted_electrolyzer", 1.0e7, units="USD")
    prob.set_val("opex_adjusted_electrolyzer", 1.0e4, units="USD/year")

    refurb_schedule = np.zeros(30)
    replacement_period = round(5.0e3 / 8760)
    refurb_schedule[replacement_period:30:replacement_period] = 1.0
    prob.set_val("replacement_schedule_electrolyzer", refurb_schedule, units="unitless")

    prob.run_model()

    assert prob.get_val("LCOH", units="USD/kg") == approx(3.9526169669)


@pytest.mark.unit
def test_parameter_validation_clashing_values():
    """Test that parameter validation raises an error when plant config and params
    have different values for the same parameter."""

    # Create plant config with clashing values
    pf_params = {
        "installation_time": 24,  # Different from installation_months
        "installation months": 12,  # Different from installation_time (24)
        "inflation_rate": 0.0,
        "analysis start year": 2023,
        "operating life": 25,  # Different from plant config (30)
        "commodity": {"name": "Hydrogen", "unit": "kg", "initial price": 100, "escalation": 0.02},
        "general inflation rate": 0.0,
        "admin_expense": 0.0,
        "capital_gains_tax_rate": 0.15,
        "sales_tax_rate": 0.07,
        "debt_interest_rate": 0.05,
        "debt_type": "Revolving debt",
        "loan_period_if_used": 10,
        "cash_onhand_months": 6,
        "property_tax_and_insurance": 0.03,
        "discount_rate": 0.09,
        "debt_equity_ratio": 1.62,
        "total_income_tax_rate": 0.25,
    }

    plant_config = {
        "finance_parameters": {
            "finance_model": "ProFastLCO",
            "model_inputs": {
                "params": pf_params,
                "capital_items": {
                    "depr_type": "Straight line",
                    "depr_period": 20,
                },
            },
            "cost_adjustment_parameters": {
                "target_dollar_year": 2022,
                "cost_year_adjustment_inflation": 0.0,
            },
        },
        "plant": {
            "plant_life": 30,  # Different from pf_params
        },
    }

    tech_config = {
        "electrolyzer": {
            "model_inputs": {
                "financial_parameters": {
                    "capital_items": {
                        "depr_period": 10,
                        "replacement_cost_percent": 0.1,
                    }
                }
            }
        },
    }

    driver_config = {"general": {}}

    prob = om.Problem()
    comp = ProFastLCO(
        plant_config=plant_config,
        tech_config=tech_config,
        driver_config=driver_config,
        commodity_type="hydrogen",
    )
    prob.model.add_subsystem("comp", comp, promotes=["*"])

    # Should raise ValueError during setup due to clashing values for installation
    with pytest.raises(ValueError, match="Inconsistent values provided"):
        prob.setup()

    # check that it works for just operating life
    plant_config["finance_parameters"]["model_inputs"]["params"].pop("installation months")
    prob = om.Problem()
    comp = ProFastLCO(
        plant_config=plant_config,
        tech_config=tech_config,
        driver_config=driver_config,
        commodity_type="hydrogen",
    )
    prob.model.add_subsystem("comp", comp, promotes=["*"])

    # Should raise ValueError during setup due to clashing values
    with pytest.raises(ValueError, match="Inconsistent values provided"):
        prob.setup()


@pytest.mark.unit
def test_parameter_validation_duplicate_parameters():
    """Test that parameter validation raises an error when plant config and pf_params
    have different values for the same parameter."""

    # Create plant config with clashing values
    pf_params = {
        "analysis_start_year": 2024,  # Different from pf_params
        "installation_time": 24,  # Different from installation_months
        "inflation_rate": 0.0,
        "analysis start year": 2023,  # Different from plant config (2024)
        "operating life": 25,  # Different from plant config (30)
        "installation months": 12,  # Different from installation_time (24)
        "commodity": {"name": "Hydrogen", "unit": "kg", "initial price": 100, "escalation": 0.02},
        "general inflation rate": 0.0,
        "admin_expense": 0.0,
        "capital_gains_tax_rate": 0.15,
        "sales_tax_rate": 0.07,
        "debt_interest_rate": 0.05,
        "debt_type": "Revolving debt",
        "loan_period_if_used": 10,
        "cash_onhand_months": 6,
        "property_tax_and_insurance": 0.03,
        "discount_rate": 0.09,
        "debt_equity_ratio": 1.62,
        "total_income_tax_rate": 0.25,
    }

    plant_config = {
        "finance_parameters": {
            "finance_model": "ProFastLCO",
            "model_inputs": {
                "params": pf_params,
                "capital_items": {
                    "depr_type": "Straight line",
                    "depr_period": 20,
                },
            },
            "cost_adjustment_parameters": {
                "target_dollar_year": 2022,
                "cost_year_adjustment_inflation": 0.0,
            },
        },
        "plant": {
            "plant_life": 30,  # Different from pf_params
        },
    }

    tech_config = {
        "electrolyzer": {
            "model_inputs": {
                "financial_parameters": {
                    "capital_items": {
                        "depr_period": 10,
                        "replacement_cost_percent": 0.1,
                    }
                }
            }
        },
    }

    driver_config = {"general": {}}

    prob = om.Problem()
    comp = ProFastLCO(
        plant_config=plant_config,
        tech_config=tech_config,
        driver_config=driver_config,
        commodity_type="hydrogen",
    )
    prob.model.add_subsystem("comp", comp, promotes=["*"])

    # Should raise ValueError during setup due to clashing values
    with pytest.raises(ValueError, match="Duplicate entries found in ProFastLCO params"):
        prob.setup()


@pytest.mark.integration
@pytest.mark.parametrize("example_folder,resource_example_folder", [("19_simple_dispatch", None)])
def test_save_profast_file_with_multi_finance_groups(subtests, temp_copy_of_example):
    example_folder = temp_copy_of_example
    tech_config = load_tech_yaml(example_folder / "tech_config.yaml")
    plant_config = load_plant_yaml(example_folder / "plant_config.yaml")
    driver_config = load_driver_yaml(example_folder / "driver_config.yaml")
    profast_results_folder = example_folder / "outputs_for_files"
    driver_config["general"]["folder_output"] = profast_results_folder

    fin_groups = plant_config["finance_parameters"]["finance_groups"]
    profast_options = {
        "save_profast_config": True,
        "save_profast_results": False,
        "overwrite_config": True,
        "profast_outputs_format": "file",
    }
    fin_groups["profast"]["model_inputs"].update(profast_options)
    fin_groups["profast_npv"]["model_inputs"].update(profast_options)

    fin_subgroups = plant_config["finance_parameters"]["finance_subgroups"]
    # 'wind' subgroup: multiple finance groups without a `commodity_desc`
    fin_subgroups["wind"].pop("commodity_desc")
    fin_subgroups["wind"]["finance_groups"] = ["profast", "profast_npv"]
    # 'battery' subgroup: multiple finance groups with a `commodity_desc`
    fin_subgroups["battery"]["finance_groups"] = ["profast", "profast_npv"]
    # 'electricity' subgroup: multiple finance groups with a rare-case `commodity_desc`
    # NOTE: only rare-case if using 'folder' naming option
    fin_subgroups["electricity"]["commodity_desc"] = "all_finance_electricity"
    # 'wind2' subgroup: single finance group without `commodity_desc`
    wind2_subgroup = {
        "commodity": "electricity",
        "commodity_stream": "wind",
        "finance_groups": ["profast"],
        "technologies": ["wind"],
    }
    fin_subgroups.update({"wind2": wind2_subgroup})
    # 'battery' subgroup: single finance group with `commodity_desc`
    battery2_subgroup = {
        "commodity": "electricity",
        "commodity_stream": "electrical_load_demand",
        "finance_groups": ["profast"],
        "commodity_desc": "battery_included",
        "technologies": ["wind", "battery"],
    }
    fin_subgroups.update({"battery2": battery2_subgroup})

    top_level_config = {
        "plant_config": plant_config,
        "technology_config": tech_config,
        "driver_config": driver_config,
    }

    # run H2I
    h2i = H2IntegrateModel(top_level_config)
    h2i.setup()
    h2i.run()

    # TODO: update filenaming to be "finance_subgroup_{subgroup}-{}"
    expected_file_descriptions = [
        # 'wind' subgroup
        "ProFastLCO_finance_subgroup_wind-electricity_profast",
        "ProFastNPV_finance_subgroup_wind-electricity_profast_npv",
        # 'battery' subgroup
        "ProFastLCO_finance_subgroup_battery-electricity_battery_included_profast",
        "ProFastNPV_finance_subgroup_battery-electricity_battery_included_profast_npv",
        # 'electricity' subgroup
        "ProFastLCO_finance_subgroup_electricity-electricity_all_finance_electricity_profast",
        "ProFastNPV_finance_subgroup_electricity-electricity_all_finance_electricity_profast_npv",
        # 'wind2' subgroup
        "ProFastLCO_finance_subgroup_wind2-electricity",
        # 'battery2' subgroup
        "ProFastLCO_finance_subgroup_battery2-electricity_battery_included",
    ]

    files_saved = [
        fname.name.split("_config.yaml")[0]
        for fname in profast_results_folder.glob("*_config.yaml")
    ]
    with subtests.test("expected number of files saved"):
        assert len(files_saved) == len(expected_file_descriptions)
    mismatched_fnames = [fname for fname in files_saved if fname not in expected_file_descriptions]
    with subtests.test("no mismatched files"):
        assert mismatched_fnames == []
    with subtests.test("all files have expected names"):
        assert all(fname in expected_file_descriptions for fname in files_saved)

    for fname in expected_file_descriptions:
        model_name, varname_fmt = fname.split("_", 1)
        subgroup, commodity_output_name = varname_fmt.split("-electricity")
        if model_name == "ProFastNPV":
            var_units = "USD"
            varname = f"{subgroup}.NPV_electricity{commodity_output_name}"
        else:
            var_units = "USD/(kW*h)"
            varname = f"{subgroup}.LCOE{commodity_output_name}"
        assert h2i.model.get_val(varname, units=var_units), f"{varname} exists"


@pytest.mark.integration
@pytest.mark.parametrize("example_folder,resource_example_folder", [("19_simple_dispatch", None)])
def test_save_profast_folder_with_multi_finance_groups(subtests, temp_copy_of_example):
    example_folder = temp_copy_of_example
    tech_config = load_tech_yaml(example_folder / "tech_config.yaml")
    plant_config = load_plant_yaml(example_folder / "plant_config.yaml")
    driver_config = load_driver_yaml(example_folder / "driver_config.yaml")
    profast_results_folder = example_folder / "outputs_for_folders"
    driver_config["general"]["folder_output"] = profast_results_folder

    fin_groups = plant_config["finance_parameters"]["finance_groups"]
    profast_options = {
        "save_profast_config": True,
        "save_profast_results": False,
        "overwrite_config": True,
        "profast_outputs_format": "folder",
    }
    fin_groups["profast"]["model_inputs"].update(profast_options)
    fin_groups["profast_npv"]["model_inputs"].update(profast_options)

    fin_subgroups = plant_config["finance_parameters"]["finance_subgroups"]
    # 'wind' subgroup: multiple finance groups without a `commodity_desc`
    fin_subgroups["wind"].pop("commodity_desc")
    fin_subgroups["wind"]["finance_groups"] = ["profast", "profast_npv"]
    # 'battery' subgroup: multiple finance groups with a `commodity_desc`
    fin_subgroups["battery"]["finance_groups"] = ["profast", "profast_npv"]
    # 'electricity' subgroup: multiple finance groups with a rare-case `commodity_desc`
    # containing _finance_
    # NOTE: only rare-case if using 'folder' naming option
    fin_subgroups["electricity"]["commodity_desc"] = "all_finance_electricity"
    # 'wind2' subgroup: single finance group without `commodity_desc`
    wind2_subgroup = {
        "commodity": "electricity",
        "commodity_stream": "wind",
        "finance_groups": ["profast"],
        "technologies": ["wind"],
    }
    fin_subgroups.update({"wind2": wind2_subgroup})
    # 'battery' subgroup: single finance group with `commodity_desc`
    battery2_subgroup = {
        "commodity": "electricity",
        "commodity_stream": "electrical_load_demand",
        "finance_groups": ["profast"],
        "commodity_desc": "battery_included",
        "technologies": ["wind", "battery"],
    }
    fin_subgroups.update({"battery2": battery2_subgroup})

    top_level_config = {
        "plant_config": plant_config,
        "technology_config": tech_config,
        "driver_config": driver_config,
    }

    # run H2I
    h2i = H2IntegrateModel(top_level_config)
    h2i.setup()
    h2i.run()

    expected_filepath_parts = [
        # 'wind' subgroup
        ("finance_group_profast", "finance_subgroup_wind", "ProFastLCO_electricity_config.yaml"),
        (
            "finance_group_profast_npv",
            "finance_subgroup_wind",
            "ProFastNPV_electricity_config.yaml",
        ),
        # 'battery' subgroup
        (
            "finance_group_profast",
            "finance_subgroup_battery",
            "ProFastLCO_electricity_battery_included_config.yaml",
        ),
        (
            "finance_group_profast_npv",
            "finance_subgroup_battery",
            "ProFastNPV_electricity_battery_included_config.yaml",
        ),
        # 'electricity' subgroup
        (
            "finance_group_profast",
            "finance_subgroup_electricity",
            "ProFastLCO_electricity_all_finance_electricity_config.yaml",
        ),
        (
            "finance_group_profast_npv",
            "finance_subgroup_electricity",
            "ProFastNPV_electricity_all_finance_electricity_config.yaml",
        ),
        # 'wind2' subgroup
        ("finance_group_profast", "finance_subgroup_wind2", "ProFastLCO_electricity_config.yaml"),
        # 'battery2' subgroup
        (
            "finance_group_profast",
            "finance_subgroup_battery2",
            "ProFastLCO_electricity_battery_included_config.yaml",
        ),
    ]
    grouped_parts = [
        fpath.relative_to(profast_results_folder).parts
        for fpath in list(profast_results_folder.glob("finance_group_*/**/*.yaml"))
    ]

    with subtests.test("expected number of files saved"):
        assert len(grouped_parts) == len(expected_filepath_parts)

    mismatched_fnames = [fname for fname in grouped_parts if fname not in expected_filepath_parts]
    with subtests.test("no mismatched files"):
        assert mismatched_fnames == []

    with subtests.test("all files have expected parts"):
        assert all(fname in expected_filepath_parts for fname in grouped_parts)
