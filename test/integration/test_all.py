import shutil
import importlib
from pathlib import Path

import numpy as np
import pytest

from h2integrate import ROOT_DIR, H2IntegrateModel, load_yaml, load_tech_yaml


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("smr", None)])
def test_smr_methanol_example(subtests, temp_copy_of_integration_data):
    data_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(data_folder / "smr_methanol.yaml")

    # Run the model
    model.run()

    model.post_process()

    # Check levelized cost of methanol (LCOM)
    with subtests.test("Check SMR LCOM"):
        assert (
            pytest.approx(model.prob.get_val("methanol.LCOM", units="USD/kg"), rel=1e-6)
            == 0.22116813
        )


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("co2_hydrogenation", None)])
def test_co2h_methanol_example(subtests, temp_copy_of_integration_data):
    data_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(data_folder / "co2h_methanol.yaml")

    # Run the model
    model.run()

    model.post_process()

    # Below is used as an integration test for the combiner
    with subtests.test("combiner rated production"):
        combined_rated_input = model.prob.get_val(
            "wind.rated_electricity_production", units="MW"
        ) + model.prob.get_val("solar.rated_electricity_production", units="MW")
        assert (
            pytest.approx(
                model.prob.get_val("combiner.rated_electricity_production", units="MW"), rel=1e-6
            )
            == combined_rated_input
        )
    with subtests.test("combiner weighted CF"):
        wind_weighted_cf = model.prob.get_val(
            "wind.rated_electricity_production", units="MW"
        ) * model.prob.get_val("wind.capacity_factor", units="unitless")
        solar_weighted_cf = model.prob.get_val(
            "solar.rated_electricity_production", units="MW"
        ) * model.prob.get_val("solar.capacity_factor", units="unitless")
        combined_cf = (wind_weighted_cf + solar_weighted_cf) / combined_rated_input
        assert (
            pytest.approx(
                model.prob.get_val("combiner.capacity_factor", units="unitless"),
                rel=1e-6,
            )
            == combined_cf
        )

    # Check levelized cost of methanol (LCOM)
    with subtests.test("Check CO2 Hydrogenation LCOM"):
        assert (
            pytest.approx(model.prob.get_val("methanol.LCOM", units="USD/kg")[0], rel=1e-6)
            == 1.728987041
        )


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("co2_hydrogenation_doc", None)])
def test_doc_methanol_example(subtests, temp_copy_of_integration_data):
    data_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(data_folder / "co2h_methanol_doc.yaml")

    # Run the model
    model.run()

    model.post_process()

    # Check levelized cost of methanol (LCOM)
    with subtests.test("Check CO2 Hydrogenation LCOM"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_default.LCOM", units="USD/kg")[0],
                rel=1e-4,
            )
            == 2.4863761983183603
        )


# docs fencepost start: DO NOT REMOVE
@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("mn_hydrogen_and_steel", None)])
def test_steel_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(example_folder / "onshore_steel_mn.yaml")
    # docs fencepost end: DO NOT REMOVE
    # Run the model
    model.run()

    model.post_process()
    # Subtests for checking specific values
    with subtests.test("Battery uses the configured set-point"):
        assert model.prob.get_val("battery.electricity_set_point", units="MW") == pytest.approx(
            np.full(8760, 720.0)
        )

    with subtests.test("Check total electricity produced"):
        assert (
            pytest.approx(
                model.prob.get_val("combiner.electricity_out", units="MW").sum(),
                rel=1e-3,
            )
            == 5751758.8188888505
        )

    with subtests.test("Check total adjusted CapEx (electricity)"):
        assert (
            pytest.approx(
                model.prob.get_val(
                    "finance_subgroup_electricity.total_capex_adjusted", units="USD"
                )[0],
                rel=1e-3,
            )
            == 4314364438.840067
        )
    with subtests.test("Check total adjusted OpEx (electricity)"):
        assert (
            pytest.approx(
                model.prob.get_val(
                    "finance_subgroup_electricity.total_opex_adjusted", units="USD/year"
                )[0],
                rel=1e-3,
            )
            == 75831805.27785796
        )

    with subtests.test("Check LCOE"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_electricity.LCOE", units="USD/(MW*h)")[0],
                rel=1e-3,
            )
            == 93.1813363926128
        )

    with subtests.test("Check H2 Storage capacity"):
        assert (
            pytest.approx(model.prob.get_val("h2_storage.storage_capacity", units="kg"), rel=1e-3)
            == 2277716.528289855
        )

    with subtests.test("Check LCOH"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_hydrogen.LCOH_delivered", units="USD/kg")[0],
                rel=1e-3,
            )
            == 8.224505016949733
        )

    with subtests.test("Check LCOS"):
        assert (
            pytest.approx(model.prob.get_val("steel.LCOS", units="USD/t")[0], rel=1e-3)
            == 1263.561367176459
        )

    with subtests.test("Check total adjusted CapEx"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_hydrogen.total_capex_adjusted", units="USD")[
                    0
                ],
                rel=1e-3,
            )
            == 5117176607.057962
        )

    with subtests.test("Check total adjusted OpEx"):
        assert (
            pytest.approx(
                model.prob.get_val(
                    "finance_subgroup_hydrogen.total_opex_adjusted", units="USD/year"
                )[0],
                rel=1e-3,
            )
            == 97500209.68817
        )

    with subtests.test("Check steel CapEx"):
        assert (
            pytest.approx(model.prob.get_val("steel.CapEx", units="USD"), rel=1e-3) == 5.78060014e08
        )

    with subtests.test("Check steel OpEx"):
        assert (
            pytest.approx(model.prob.get_val("steel.OpEx", units="USD/year"), rel=1e-3)
            == 1.0129052e08
        )


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("geo_h2", None)])
def test_natural_geoh2(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    h2i_nat = H2IntegrateModel(example_folder / "geo_h2_natural.yaml")
    h2i_nat.run()

    with subtests.test("H2 Production"):
        assert (
            pytest.approx(
                np.mean(h2i_nat.model.get_val("geoh2_well_subsurface.hydrogen_out", units="kg/h")),
                rel=1e-6,
            )
            == 606.1508855232839
        )

    with subtests.test("integrated LCOH"):
        assert (
            pytest.approx(
                h2i_nat.prob.get_val("finance_subgroup_h2.LCOH", units="USD/kg"), rel=1e-6
            )
            == 1.3089029
        )
    with subtests.test("subsurface Capex"):
        assert (
            pytest.approx(
                h2i_nat.model.get_val("geoh2_well_subsurface.CapEx", units="USD"), rel=1e-6
            )
            == 7667341.11417252
        )
    with subtests.test("subsurface fixed Opex"):
        assert (
            pytest.approx(
                h2i_nat.model.get_val("geoh2_well_subsurface.OpEx", units="USD/year"), rel=1e-6
            )
            == 215100.7857875
        )
    with subtests.test("subsurface variable Opex"):
        assert (
            pytest.approx(
                h2i_nat.model.get_val("geoh2_well_subsurface.VarOpEx", units="USD/year"),
                rel=1e-6,
            )
            == 0.0
        )
    with subtests.test("subsurface adjusted opex"):
        adjusted_opex = h2i_nat.prob.get_val(
            "finance_subgroup_h2.opex_adjusted_geoh2_well_subsurface", units="USD/year"
        )
        assert pytest.approx(adjusted_opex, rel=1e-6) == 215100.7857875

    with subtests.test("surface Capex"):
        assert (
            pytest.approx(h2i_nat.model.get_val("geoh2_well_surface.CapEx", units="USD"), rel=1e-6)
            == 1800711.83796
        )
    with subtests.test("surface fixed Opex"):
        assert (
            pytest.approx(
                h2i_nat.model.get_val("geoh2_well_surface.OpEx", units="USD/year"), rel=1e-6
            )
            == 4567464
        )
    with subtests.test("surface variable Opex"):
        assert (
            pytest.approx(
                h2i_nat.model.get_val("geoh2_well_surface.VarOpEx", units="USD/year"), rel=1e-6
            )
            == 989213.8787
        )
    with subtests.test("surface adjusted opex"):
        surface_adjusted_opex = h2i_nat.prob.get_val(
            "finance_subgroup_h2.opex_adjusted_geoh2_well_surface", units="USD/year"
        )
        assert pytest.approx(surface_adjusted_opex, rel=1e-6) == 4798691.865


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("geo_h2", None)])
def test_stimulated_geoh2(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    h2i_stim = H2IntegrateModel(example_folder / "geo_h2_stimulated.yaml")
    h2i_stim.run()

    h2_prod = h2i_stim.model.get_val("geoh2_well_subsurface.hydrogen_out", units="kg/h")

    with subtests.test("H2 Production"):
        assert pytest.approx(np.mean(h2_prod), rel=1e-6) == 155.03934945719536

    with subtests.test("integrate LCOH"):
        lcoh = h2i_stim.prob.get_val("finance_subgroup_default.LCOH", units="USD/kg")
        assert lcoh == pytest.approx(
            2.29337734, 1e-6
        )  # previous val from custom finance model was 1.74903827

    # failure is expected because we are inflating using general inflation rather than CPI and CEPCI
    with subtests.test("Capex"):
        assert (
            pytest.approx(
                h2i_stim.model.get_val("geoh2_well_subsurface.CapEx", units="USD"), rel=1e-6
            )
            == 19520122.88478073
        )
    with subtests.test("fixed Opex"):
        assert (
            pytest.approx(
                h2i_stim.model.get_val("geoh2_well_subsurface.OpEx", units="USD/year"), rel=1e-6
            )
            == 215100.7857875
        )
    with subtests.test("variable Opex"):
        var_om_pr_h2 = h2i_stim.model.get_val(
            "geoh2_well_subsurface.VarOpEx", units="USD/year"
        ) / np.sum(h2_prod)
        assert pytest.approx(var_om_pr_h2, rel=1e-6) == 0.32105362
    with subtests.test("adjusted Opex"):
        adjusted_opex = h2i_stim.prob.get_val(
            "finance_subgroup_default.opex_adjusted_geoh2_well_subsurface", units="USD/year"
        )
        assert pytest.approx(adjusted_opex, rel=1e-6) == 215100.7857875


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("direct_ocean_capture", None)])
def test_wind_wave_doc_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(example_folder / "offshore_plant_doc.yaml")
    # Run the model
    model.run()

    model.post_process()

    # Subtests for checking specific values
    with subtests.test("Check LCOC"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_co2.LCOC", units="USD/kg")[0], rel=1e-3
            )
            == 1.8976416322036087
        )

    with subtests.test("Check LCOE"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_electricity.LCOE", units="USD/(MW*h)")[0],
                rel=1e-3,
            )
            == 287.8689484469207
        )


@pytest.mark.examples
@pytest.mark.parametrize(
    "data_folder,resource_data_folder", [("ocean_alkalinity_enhancement", None)]
)
def test_wind_wave_oae_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(example_folder / "offshore_plant_oae.yaml")

    # Run the model
    model.run()

    model.post_process()

    # Subtests for checking specific values
    with subtests.test("Check LCOC"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_co2.LCOC", units="USD/kg")[0], rel=1e-3
            )
            == 41.36241716032637
        )

    with subtests.test("Check LCOE"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_electricity.LCOE", units="USD/(MW*h)")[0],
                rel=1e-3,
            )
            == 263.130
        )


@pytest.mark.examples
@pytest.mark.parametrize(
    "data_folder,resource_data_folder",
    [("ocean_alkalinity_enhancement", None)],
)
def test_wind_wave_oae_example_with_finance(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(example_folder / "offshore_plant_oae_financials.yaml")

    # Run the model
    model.run()

    model.post_process()

    # Subtests for checking specific values
    with subtests.test("Check LCOE"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_electricity.LCOE", units="USD/(MW*h)")[0],
                rel=1e-3,
            )
            == 92.269663
        )

    with subtests.test("Check Carbon Credit"):
        assert (
            pytest.approx(model.prob.get_val("oae.carbon_credit_value", units="USD/t")[0], rel=1e-3)
            == 1087.6316247363743
        )


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("electrolyzer_om", None)])
def test_electrolyzer_om_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(example_folder / "electrolyzer_om.yaml")

    model.run()

    lcoe = model.prob.get_val("finance_subgroup_electricity.LCOE", units="USD/(MW*h)")[0]
    lcoh_with_lcoh_finance = model.prob.get_val(
        "finance_subgroup_hydrogen.LCOH_lcoh_financials", units="USD/kg"
    )[0]
    lcoh_with_lcoe_finance = model.prob.get_val(
        "finance_subgroup_hydrogen.LCOH_lcoe_financials", units="USD/kg"
    )[0]
    with subtests.test("Check LCOE"):
        assert pytest.approx(lcoe, rel=1e-4) == 39.98869
    with subtests.test("Check LCOH with lcoh_financials"):
        assert pytest.approx(lcoh_with_lcoh_finance, rel=2e-3) == 15.98660017
    with subtests.test("Check LCOH with lcoe_financials"):
        assert pytest.approx(lcoh_with_lcoe_finance, rel=2e-3) == 9.7432402021


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("dispatch_for_electrolyzer", None)])
def test_electrolyzer_demand(subtests, temp_copy_of_integration_data):
    from h2integrate import load_plant_yaml, load_driver_yaml

    example_folder = temp_copy_of_integration_data

    tech_config = load_tech_yaml(example_folder / "tech_config.yaml")
    plant_config = load_plant_yaml(example_folder / "plant_config.yaml")
    driver_config = load_driver_yaml(example_folder / "driver_config.yaml")

    # modify all the output folders to be full filepaths
    driver_config["general"]["folder_output"] = str(Path(example_folder / "outputs").absolute())
    tech_config["technologies"]["distributed_wind_plant"]["model_inputs"]["performance_parameters"][
        "cache_dir"
    ] = example_folder / "cache"

    input_config = {
        "plant_config": plant_config,
        "technology_config": tech_config,
        "driver_config": driver_config,
    }

    h2i = H2IntegrateModel(input_config)

    electrolyzer_capacity_MW = 60

    h2i.run()

    with subtests.test("Configured demand profiles are used"):
        assert h2i.prob.get_val("battery.electricity_set_point", units="MW") == pytest.approx(
            np.full(8760, 0.1 * electrolyzer_capacity_MW)
        )
        assert h2i.prob.get_val("elec_load_demand.electricity_demand", units="MW") == pytest.approx(
            np.full(8760, electrolyzer_capacity_MW)
        )

    lcoe_gen = h2i.prob.get_val("finance_subgroup_generated_electricity.LCOE", units="USD/(MW*h)")[
        0
    ]
    lcoe_sys = h2i.prob.get_val("finance_subgroup_electrical_system.LCOE", units="USD/(MW*h)")[0]
    lcoe_load = h2i.prob.get_val("finance_subgroup_electrical_load.LCOE", units="USD/(MW*h)")[0]
    lcoh = h2i.prob.get_val("finance_subgroup_hydrogen.LCOH", units="USD/kg")[0]

    with subtests.test("LCOE of electricity generated"):
        assert pytest.approx(121.66558068665938, rel=1e-6) == lcoe_gen

    with subtests.test("LCOE of electrical load (battery for min power)"):
        assert pytest.approx(135.76636056874776, rel=1e-6) == lcoe_load

    with subtests.test("LCOE of electrical system (battery for min power)"):
        assert pytest.approx(131.68316748483326, rel=1e-6) == lcoe_sys

    with subtests.test("LCOH (battery for min power)"):
        assert pytest.approx(9.022492480458581, rel=1e-3) == lcoh

    with subtests.test("Electrolyzer capacity factor (Year 0) (battery for min power)"):
        elec_cf_yr0 = h2i.prob.get_val("electrolyzer.capacity_factor", units="percent")[0]
        assert pytest.approx(43.430309930087155, rel=1e-3) == elec_cf_yr0

    with subtests.test("Electrical load capacity factor (battery for min power)"):
        load_cf = h2i.prob.get_val("elec_load_demand.capacity_factor", units="percent")[0]
        assert pytest.approx(42.26347029528633, rel=1e-6) == load_cf

    with subtests.test("Electricity to electrolyzer (battery for min power)"):
        electricity_to_electrolyzer = h2i.prob.get_val("electrolyzer.electricity_in", "MW").sum()
        assert pytest.approx(222136.79987202495, rel=1e-6) == electricity_to_electrolyzer
    # Re-run where we set the battery demand equal to the electrolyzer capacity

    h2i.prob.set_val("battery.electricity_set_point", electrolyzer_capacity_MW, units="MW")

    h2i.run()

    lcoe_sys = h2i.prob.get_val("finance_subgroup_electrical_system.LCOE", units="USD/(MW*h)")[0]
    lcoe_load = h2i.prob.get_val("finance_subgroup_electrical_load.LCOE", units="USD/(MW*h)")[0]
    lcoh = h2i.prob.get_val("finance_subgroup_hydrogen.LCOH", units="USD/kg")[0]

    with subtests.test("LCOE of electrical load (battery for full power)"):
        assert pytest.approx(132.9892815088089, rel=1e-6) == lcoe_load

    with subtests.test("LCOE of electrical system (battery for full power)"):
        assert pytest.approx(131.66092750719028, rel=1e-6) == lcoe_sys

    with subtests.test("LCOH (battery for full power)"):
        assert pytest.approx(9.128115424812469, rel=1e-6) == lcoh

    with subtests.test("Electrolyzer capacity factor (Year 0) (battery for full power)"):
        elec_cf_yr0 = h2i.prob.get_val("electrolyzer.capacity_factor", units="percent")[0]
        assert pytest.approx(43.78774804839158, rel=1e-6) == elec_cf_yr0

    with subtests.test("Electrical load capacity factor (battery for full power)"):
        load_cf = h2i.prob.get_val("elec_load_demand.capacity_factor", units="percent")[0]
        assert pytest.approx(43.146015091573176, rel=1e-6) == load_cf

    with subtests.test("Electricity to electrolyzer (battery for full power)"):
        electricity_to_electrolyzer = h2i.prob.get_val("electrolyzer.electricity_in", "MW").sum()
        assert pytest.approx(226775.45532130863, rel=1e-6) == electricity_to_electrolyzer


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("wind_hydrogen_dispatch", None)])
def test_hydrogen_dispatch_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(example_folder / "h2i_wind_to_h2_storage.yaml")

    model.run()

    model.post_process()

    with subtests.test("Check LCOE"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_electricity.LCOE", units="USD/(MW*h)")[0],
                rel=1e-5,
            )
            == 59.0962072084844
        )

    with subtests.test("Check all h2 total_hydrogen_produced"):
        all_h2_annual_prod = (
            model.prob.get_val(
                "finance_subgroup_all_hydrogen.rated_hydrogen_production", units="kg/h"
            )[0]
            * model.prob.get_val(
                "finance_subgroup_all_hydrogen.capacity_factor", units="unitless"
            ).mean()
            * 8760
        )
        assert (
            pytest.approx(
                all_h2_annual_prod,
                rel=1e-5,
            )
            == model.prob.get_val("electrolyzer.annual_hydrogen_produced", units="kg/year")[0]
        )

    with subtests.test("Check total_hydrogen_produced"):
        assert (
            pytest.approx(
                model.prob.get_val("electrolyzer.total_hydrogen_produced", units="kg")[0],
                rel=1e-5,
            )
            == 61656526.36295184
        )

    with subtests.test("Check annual hydrogen production"):
        assert (
            pytest.approx(
                model.prob.get_val("electrolyzer.annual_hydrogen_produced", units="kg/year")[0],
                rel=1e-5,
            )
            == 58458965.601815335
        )

    with subtests.test("Check all h2 LCOH"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_all_hydrogen.LCOH", units="USD/kg")[0],
                rel=1e-5,
            )
            == 5.513910360466343
        )

    with subtests.test("Check dispatched h2 LCOH"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_dispatched_hydrogen.LCOH", units="USD/kg")[0],
                rel=1e-5,
            )
            == 7.385559714538178
        )
    with subtests.test("Check LCOO"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_oxygen.LCOO", units="USD/kg")[0],
                rel=1e-5,
            )
            == 0.6494818721671509
        )


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("iron_mapping", None)])
@pytest.mark.skipif(importlib.util.find_spec("geopandas") is None, reason="`gis` not installed")
def test_iron_mapping_example(subtests, temp_copy_of_integration_data):
    import geopandas as gpd
    import matplotlib

    from h2integrate.postprocess.mapping import (
        plot_geospatial_point_heat_map,
        plot_straight_line_shipping_routes,
    )

    example_folder = temp_copy_of_integration_data

    # Define filepaths
    ex_dir = example_folder
    ex_out_dir = ex_dir / "ex_out"
    ore_prices_filepath = ex_dir / "example_ore_prices.csv"
    shipping_coords_filepath = ROOT_DIR / "converters/iron/simple_transport/shipping_coords.csv"
    shipping_prices_filepath = ex_out_dir / "cases_transport.csv"
    cases_csv_fpath = ex_out_dir / "cases_iron_plant.csv"
    ex_png_fpath = ex_out_dir / "example_iron_map.png"
    ex_png_fpath.unlink(missing_ok=True)

    # Plot LCOI results from cases.sql file, save sql data to csv
    fig, ax, _, lcoi_layer_gdf = plot_geospatial_point_heat_map(
        case_results_fpath=cases_csv_fpath,
        latitude_var_name="iron_transport.destination_latitude (deg)",
        longitude_var_name="iron_transport.destination_longitude (deg)",
        metric_to_plot="finance_subgroup_sponge_iron.LCOS (USD/t)",
        map_preferences={
            "figsize": (10, 8),
            "colorbar_label": "Levelized Cost of\nIron [$/t]",
            "colorbar_limits": (0.6, 1.0),
        },
    )
    # Add a layer for example ore cost prices from select mines
    fig, ax, _, ore_cost_layer_gdf = plot_geospatial_point_heat_map(
        case_results_fpath=ore_prices_filepath,
        metric_to_plot="ore_cost_per_tonne",
        map_preferences={
            "colormap": "Greens",
            "marker": "o",
            "colorbar_bbox_to_anchor": (0.025, 0.97, 1, 1),
            "colorbar_label": "Levelized Cost of\nIron Ore Pellets\n[$/kg ore]",
            "colorbar_limits": (0.11, 0.14),
        },
        fig=fig,
        ax=ax,
        base_layer_gdf=lcoi_layer_gdf,
    )
    # Add a layer for example waterway shipping cost from select mines to select ports
    fig, ax, _, shipping_cost_layer_gdf = plot_geospatial_point_heat_map(
        case_results_fpath=shipping_prices_filepath,
        latitude_var_name="iron_transport.destination_latitude (deg)",
        longitude_var_name="iron_transport.destination_longitude (deg)",
        metric_to_plot="iron_transport.iron_transport_cost (USD/t)",
        map_preferences={
            "colormap": "Greys",
            "marker": "d",
            "markersize": 80,
            "colorbar_bbox_to_anchor": (0.4, 0.97, 1, 1),
            "colorbar_label": "Waterway Shipping Cost\n[$/kg ore]",
            "colorbar_limits": (0.11, 0.14),
        },
        fig=fig,
        ax=ax,
        base_layer_gdf=[lcoi_layer_gdf, ore_cost_layer_gdf],
    )

    # Define example water way shipping routes for plotting straight line transport
    cleveland_route = [
        "Duluth",
        "Keweenaw",
        "Sault St Marie",
        "De Tour",
        "Lake Huron",
        "Port Huron",
        "Erie",
        "Cleveland",
    ]
    buffalo_route = [
        "Duluth",
        "Keweenaw",
        "Sault St Marie",
        "De Tour",
        "Lake Huron",
        "Port Huron",
        "Erie",
        "Cleveland",
        "Buffalo",
    ]
    chicago_route = [
        "Duluth",
        "Keweenaw",
        "Sault St Marie",
        "De Tour",
        "Mackinaw",
        "Manistique",
        "Chicago",
    ]

    # Add cleveland route as layer
    fig, ax, transport_layer1_gdf = plot_straight_line_shipping_routes(
        shipping_coords_fpath=shipping_coords_filepath,
        shipping_route=cleveland_route,
        map_preferences={},
        fig=fig,
        ax=ax,
        base_layer_gdf=[lcoi_layer_gdf, ore_cost_layer_gdf, shipping_cost_layer_gdf],
    )
    # Add buffalo route as layer
    fig, ax, transport_layer2_gdf = plot_straight_line_shipping_routes(
        shipping_coords_fpath=shipping_coords_filepath,
        shipping_route=buffalo_route,
        map_preferences={},
        fig=fig,
        ax=ax,
        base_layer_gdf=[
            lcoi_layer_gdf,
            ore_cost_layer_gdf,
            shipping_cost_layer_gdf,
            transport_layer1_gdf,
        ],
    )
    # Add chicago route as layer
    fig, ax, _transport_layer3_gdf = plot_straight_line_shipping_routes(
        shipping_coords_fpath=shipping_coords_filepath,
        shipping_route=chicago_route,
        map_preferences={"figure_title": "Example H2 DRI Iron Costs"},
        fig=fig,
        ax=ax,
        base_layer_gdf=[
            lcoi_layer_gdf,
            ore_cost_layer_gdf,
            shipping_cost_layer_gdf,
            transport_layer1_gdf,
            transport_layer2_gdf,
        ],
        save_plot_fpath=ex_png_fpath,
    )

    with subtests.test("Type check on fig, ax, and lcoi_layer_gdf"):
        assert isinstance(fig, matplotlib.figure.Figure), (
            f"Expected matplotlib.figure.Figure but got{type(fig)}"
        )
        assert isinstance(ax, matplotlib.axes._axes.Axes), (
            f"Expected matplotlib.axes._axes.Axes but got{type(ax)}"
        )
        assert isinstance(lcoi_layer_gdf, gpd.geodataframe.GeoDataFrame), (
            f"Expected gpd.geodataframe.GeoDataFrame but got{type(lcoi_layer_gdf)}"
        )
        assert isinstance(lcoi_layer_gdf, gpd.geodataframe.GeoDataFrame), (
            f"Expected gpd.geodataframe.GeoDataFrame but got{type(transport_layer1_gdf)}"
        )

    with subtests.test("Check example_28_iron_map.png was saved"):
        assert (ex_png_fpath).is_file(), "example_28_iron_map.png file not found"

    # Clean up any output files/dirs created
    ex_png_fpath.unlink(missing_ok=True)


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("iron_dri", None)])
def test_iron_dri_eaf_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    h2i = H2IntegrateModel(example_folder / "single_site_iron.yaml")

    h2i.run()

    with subtests.test("Value check on LCOI"):
        lcoi = h2i.model.get_val("finance_subgroup_iron_ore.LCOI", units="USD/t")[0]
        assert pytest.approx(lcoi, rel=1e-4) == 135.3741358811098

    with subtests.test("Value check on LCOS"):
        lcos = h2i.model.get_val("finance_subgroup_sponge_iron.LCOS", units="USD/t")[0]
        assert pytest.approx(lcos, rel=1e-4) == 350.75112

    with subtests.test("Value check on LCOS"):
        lcos = h2i.model.get_val("finance_subgroup_steel.LCOS", units="USD/t")[0]
        assert pytest.approx(lcos, rel=1e-4) == 520.9524


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("iron_dri", None)])
def test_iron_dri_nrri_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    h2i = H2IntegrateModel(example_folder / "single_site_iron_nrri.yaml")

    h2i.run()

    with subtests.test("Value check on LCOI"):
        lcoi = h2i.model.get_val("finance_subgroup_iron_ore.LCOI", units="USD/t")[0]
        assert pytest.approx(lcoi, rel=1e-4) == 129.083

    with subtests.test("Value check on LCOS"):
        lcos = h2i.model.get_val("finance_subgroup_sponge_iron.LCOS", units="USD/t")[0]
        assert pytest.approx(lcos, rel=1e-4) == 341.3828

    with subtests.test("Value check on LCOS"):
        lcos = h2i.model.get_val("finance_subgroup_steel.LCOS", units="USD/t")[0]
        assert pytest.approx(lcos, rel=1e-4) == 509.785


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("iron_electrowinning", None)])
def test_iron_electrowinning_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    model = H2IntegrateModel(example_folder / "iron_electrowinning.yaml")

    with subtests.test("Value check on AHE"):
        model.technology_config["technologies"]["iron_plant"]["model_inputs"]["shared_parameters"][
            "electrolysis_type"
        ] = "ahe"
        model.setup()
        model.run()
        lcoi = model.model.get_val("finance_subgroup_sponge_iron.LCOS", units="USD/t")[0]
        assert pytest.approx(lcoi, rel=1e-4) == 1033.6601

    with subtests.test("Value check on MSE"):
        model.technology_config["technologies"]["iron_plant"]["model_inputs"]["shared_parameters"][
            "electrolysis_type"
        ] = "mse"
        model.technology_config["technologies"]["ewin_NaOH_feedstock"]["model_inputs"][
            "performance_parameters"
        ]["rated_capacity"] = 0
        model.technology_config["technologies"]["ewin_CaCl2_feedstock"]["model_inputs"][
            "performance_parameters"
        ]["rated_capacity"] = 179.0

        model.setup()
        model.run()
        lcoi = model.model.get_val("finance_subgroup_sponge_iron.LCOS", units="USD/t")[0]
        assert pytest.approx(lcoi, rel=1e-4) == 2162.9239

    with subtests.test("Value check on MOE"):
        model.technology_config["technologies"]["iron_plant"]["model_inputs"]["shared_parameters"][
            "electrolysis_type"
        ] = "moe"
        model.technology_config["technologies"]["ewin_NaOH_feedstock"]["model_inputs"][
            "performance_parameters"
        ]["rated_capacity"] = 0
        model.setup()
        model.run()
        lcoi = model.model.get_val("finance_subgroup_sponge_iron.LCOS", units="USD/t")[0]
        assert pytest.approx(lcoi, rel=1e-4) == 1125.4852


@pytest.mark.examples
@pytest.mark.parametrize(
    "data_folder,resource_data_folder",
    [("iron_cmu_scrap_only", None)],
)
def test_cmu_eaf_scrap_only_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    h2i = H2IntegrateModel(example_folder / "single_site_steel.yaml")

    h2i.run()

    h2i.post_process()

    with subtests.test("EAF CapEx"):
        capex = h2i.model.get_val("steel_plant.CapEx", units="USD")
        assert pytest.approx(capex, rel=1e-4) == 646373205.11

    with subtests.test("EAF OpEx"):
        opex = h2i.model.get_val("steel_plant.OpEx", units="USD/year")
        assert pytest.approx(opex, rel=1e-4) == 43087594.23

    with subtests.test("LCOS"):
        lcos = h2i.model.get_val("finance_subgroup_steel.LCOS", units="USD/t")[0]
        assert pytest.approx(lcos, rel=1e-4) == 463.5817


@pytest.mark.examples
@pytest.mark.parametrize(
    "data_folder,resource_data_folder",
    [("iron_cmu_dri", None)],
)
def test_cmu_eaf_dri_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    h2i = H2IntegrateModel(example_folder / "single_site_steel.yaml")

    h2i.run()

    h2i.post_process()

    with subtests.test("EAF CapEx"):
        capex = h2i.model.get_val("steel_plant.CapEx", units="USD")
        assert pytest.approx(capex, rel=1e-4) == 646373205.11

    with subtests.test("EAF OpEx"):
        opex = h2i.model.get_val("steel_plant.OpEx", units="USD/year")
        assert pytest.approx(opex, rel=1e-4) == 43087594.23

    with subtests.test("LCOS"):
        lcos = h2i.model.get_val("finance_subgroup_steel.LCOS", units="USD/t")[0]
        assert pytest.approx(lcos, rel=1e-4) == 643.5510


@pytest.mark.examples
@pytest.mark.parametrize(
    "data_folder,resource_data_folder",
    [("solar_wind_ng_demand", None)],
)
def test_ng_demand_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    generic_demand_fpath = example_folder / "solar_wind_ng_demand.yaml"
    # Create a H2I model
    h2i_generic = H2IntegrateModel(generic_demand_fpath)
    h2i_generic.run()

    lcoe_renewables_generic = h2i_generic.prob.get_val(
        "finance_subgroup_renewables.LCOE_profast_lco", units="USD/(MW*h)"
    )
    npv_renewables_generic = h2i_generic.prob.get_val(
        "finance_subgroup_renewables.NPV_electricity_profast_npv", units="MUSD"
    )
    lcoe_ng_generic = h2i_generic.prob.get_val(
        "finance_subgroup_natural_gas.LCOE", units="USD/(MW*h)"
    )
    lcoe_electricity_generic = h2i_generic.prob.get_val(
        "finance_subgroup_electricity.LCOE", units="USD/(MW*h)"
    )

    with subtests.test("Renewables LCOE with generic demand"):
        assert pytest.approx(65.25367747, rel=1e-6) == lcoe_renewables_generic[0]
    with subtests.test("Renewables NPV with generic demand"):
        assert pytest.approx(-36.0408322, rel=1e-5) == npv_renewables_generic[0]
    with subtests.test("Natural gas LCOE with generic demand"):
        assert pytest.approx(60.30971126, rel=1e-6) == lcoe_ng_generic[0]
    with subtests.test("Electricity LCOE with generic demand"):
        assert pytest.approx(62.95948605, rel=1e-6) == lcoe_electricity_generic[0]

    # Run with the flexible load demand
    flexible_demand_fpath = example_folder / "solar_wind_ng_flexible_demand.yaml"
    h2i_flexible = H2IntegrateModel(flexible_demand_fpath)
    h2i_flexible.run()

    lcoe_renewables_flexible = h2i_flexible.prob.get_val(
        "finance_subgroup_renewables.LCOE_profast_lco", units="USD/(MW*h)"
    )
    npv_renewables_flexible = h2i_flexible.prob.get_val(
        "finance_subgroup_renewables.NPV_electricity_profast_npv", units="MUSD"
    )
    lcoe_ng_flexible = h2i_flexible.prob.get_val(
        "finance_subgroup_natural_gas.LCOE", units="USD/(MW*h)"
    )
    lcoe_electricity_flexible = h2i_flexible.prob.get_val(
        "finance_subgroup_electricity.LCOE", units="USD/(MW*h)"
    )

    with subtests.test("Renewables LCOE with flexible demand"):
        assert pytest.approx(65.25367747, rel=1e-6) == lcoe_renewables_flexible[0]
    with subtests.test("Renewables NPV with flexible demand"):
        assert pytest.approx(-36.0408322, rel=1e-5) == npv_renewables_flexible[0]
    with subtests.test("Natural gas LCOE with flexible demand"):
        assert pytest.approx(115.92792486, rel=1e-6) == lcoe_ng_flexible[0]
    with subtests.test("Electricity LCOE with flexible demand"):
        assert pytest.approx(76.39162926, rel=1e-6) == lcoe_electricity_flexible[0]


@pytest.mark.examples
@pytest.mark.skipif(importlib.util.find_spec("ard") is None, reason="ard is not installed")
@pytest.mark.parametrize("data_folder,resource_data_folder", [("wind_ard", None)])
def test_windard_pv_battery_dispatch_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    # Create the model
    model = H2IntegrateModel(example_folder / "wind_pv_battery.yaml")

    # Run the model
    model.run()

    # Post-process the results
    model.post_process()

    with subtests.test("Check wind generation"):
        # Wind should generate some electricity
        wind_electricity = model.prob.get_val("wind.electricity_out", units="GW")
        assert wind_electricity.sum() == pytest.approx(150.88490967164714, rel=1e-4)

    with subtests.test("Check solar generation"):
        # Solar should generate some electricity
        solar_electricity = model.prob.get_val("solar.electricity_out", units="GW")
        assert solar_electricity.sum() == pytest.approx(44.22139046811775, rel=1e-4)

    with subtests.test("Check battery gets wind and solar output"):
        # Wind plus solar electricity should match battery input (direct connection)
        battery_electricity_in = model.prob.get_val("battery.electricity_in", units="GW")
        assert wind_electricity.sum() + solar_electricity.sum() == pytest.approx(
            battery_electricity_in.sum(), rel=1e-6
        )

    with subtests.test("Check demand satisfaction"):
        dispatched_electricity = model.prob.get_val(
            "electrical_load_demand.electricity_out", units="MW"
        )
        # Demand should be met for the last part of the year
        assert np.allclose(
            dispatched_electricity[8700:],
            model.prob.get_val("battery.electricity_set_point", units="MW")[8700:],
        )

    # Subtest for LCOE
    with subtests.test("Check dispatched LCOE value"):
        lcoe = model.prob.get_val(
            "finance_subgroup_dispatched_electricity.LCOE", units="USD/(kW*h)"
        )[0]
        assert pytest.approx(lcoe, rel=1e-6) == 0.09289430342906849

    with subtests.test("Check generation LCOE value (excludes battery)"):
        lcoe = model.prob.get_val("finance_subgroup_produced_electricity.LCOE", units="USD/(kW*h)")[
            0
        ]
        assert pytest.approx(lcoe, rel=1e-6) == 0.07204429286793802

    # Subtest for total electricity produced
    with subtests.test("Check total electricity dispatched"):
        total_electricity_year_one = (
            model.prob.get_val(
                "finance_subgroup_dispatched_electricity.rated_electricity_production",
                units="MW",
            )[0]
            * model.prob.get_val(
                "finance_subgroup_dispatched_electricity.capacity_factor",
                units="unitless",
            )[0]
            * 8760
        )
        assert total_electricity_year_one == pytest.approx(dispatched_electricity.sum())

    # Subtest for electricity curtailed
    with subtests.test("Check electricity curtailed"):
        electricity_curtailed = model.prob.get_val(
            "electrical_load_demand.unused_electricity_out", units="MW"
        ).sum()

        assert electricity_curtailed == pytest.approx(20344.97639127703, rel=1e-6)

    # Subtest for missed load
    with subtests.test("Check electricity missed load"):
        electricity_missed_load = np.linalg.norm(
            model.prob.get_val("electrical_load_demand.unmet_electricity_demand_out", units="MW")
        )
        assert electricity_missed_load == pytest.approx(1403.5372787817894)


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("pyomo_optimized_dispatch", None)])
def test_pyomo_optimized_dispatch_example(subtests, temp_copy_of_integration_data):
    if shutil.which("glpsol") is None:
        pytest.skip("GLPK executable 'glpsol' is not available in PATH")

    example_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(example_folder / "pyomo_optimized_dispatch.yaml")

    # Run the model
    model.run()

    model.post_process()

    with subtests.test("Configured demand profiles are used"):
        assert model.prob.get_val("battery.electricity_set_point", units="MW") == pytest.approx(
            np.full(8760, 100.0)
        )
        assert model.prob.get_val(
            "electrical_load_demand.electricity_demand", units="MW"
        ) == pytest.approx(np.full(8760, 100.0))

    with subtests.test("Check wind total electricity produced"):
        wind_total = model.prob.get_val("wind.total_electricity_produced", units="kW*h")[0]
        assert wind_total == pytest.approx(781_472_811.8, rel=1e-3)

    with subtests.test("Check wind capacity factor"):
        wind_cf = model.prob.get_val("wind.capacity_factor", units="unitless")[0]
        assert wind_cf == pytest.approx(0.4299, rel=1e-3)

    with subtests.test("Check wind CapEx"):
        wind_capex = model.prob.get_val("wind.CapEx", units="USD")[0]
        assert wind_capex == pytest.approx(311_250_000.0, rel=1e-3)

    # Battery checks
    with subtests.test("Check battery total electricity produced"):
        battery_total = model.prob.get_val(
            "electrical_load_demand.total_electricity_produced", units="kW*h"
        )[0]
        assert battery_total == pytest.approx(645_787_407.02, rel=1e-3)

    with subtests.test("Check battery capacity factor"):
        battery_cf = model.prob.get_val("electrical_load_demand.capacity_factor", units="unitless")[
            0
        ]
        assert battery_cf == pytest.approx(0.7372, rel=1e-3)

    with subtests.test("Check battery CapEx"):
        battery_capex = model.prob.get_val("battery.CapEx", units="USD")[0]
        assert battery_capex == pytest.approx(155_100_000.0, rel=1e-3)

    with subtests.test("Check battery OpEx"):
        battery_opex = model.prob.get_val("battery.OpEx", units="USD/year")[0]
        assert battery_opex == pytest.approx(38_775_000.0, rel=1e-3)

    # Finance checks
    with subtests.test("Check LCOE"):
        lcoe = model.prob.get_val("finance_subgroup_all_electricity.LCOE", units="USD/(kW*h)")[0]
        assert lcoe == pytest.approx(0.134, rel=1e-3)

    with subtests.test("Check total adjusted CapEx"):
        total_capex = model.prob.get_val(
            "finance_subgroup_all_electricity.total_capex_adjusted", units="USD"
        )[0]
        assert total_capex == pytest.approx(490_282_207.03, rel=1e-3)

    with subtests.test("Check total adjusted OpEx"):
        total_opex = model.prob.get_val(
            "finance_subgroup_all_electricity.total_opex_adjusted", units="USD/year"
        )[0]
        assert total_opex == pytest.approx(48_830_466.21, rel=1e-3)

    with subtests.test("Check total electricity produced"):
        total_electricity = (
            model.prob.get_val(
                "finance_subgroup_all_electricity.rated_electricity_production",
                units="kW",
            )[0]
            * model.prob.get_val(
                "finance_subgroup_all_electricity.capacity_factor",
                units="unitless",
            ).mean()
            * 8760
        )
        assert total_electricity == pytest.approx(781_472_811.8, rel=1e-3)

    with subtests.test("Check electricity price"):
        price = model.prob.get_val(
            "finance_subgroup_all_electricity.price_electricity", units="USD/(kW*h)"
        )[0]
        assert price == pytest.approx(0.134, rel=1e-3)


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("plm_optimized_dispatch", None)])
def test_plm_optimized_dispatch_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(example_folder / "plm_optimized_dispatch.yaml")
    model.setup()

    # Run the model
    model.run()

    battery_power = model.prob.get_val("battery.storage_electricity_discharge", units="kW")
    battery_charge = model.prob.get_val("battery.storage_electricity_charge", units="kW")
    soc_pct = model.prob.get_val("battery.SOC", units="percent")
    dt_hours = model.plant_config["plant"]["simulation"]["dt"] / 3600

    with subtests.test("Check battery power is discharging at some point"):
        assert (battery_power >= 0).all()
        assert (battery_power > 1e-3).any()

    with subtests.test("Check SOC is between 10 and 90%"):
        assert (soc_pct >= 10 - 1e-2).all()
        assert (soc_pct <= 90 + 1e-2).all()

    with subtests.test("Check battery CAPEX"):
        battery_capex = model.prob.get_val("battery.CapEx", units="USD")[0]
        assert pytest.approx(battery_capex, rel=1e-6) == 929700.0

    with subtests.test("Check battery OPEX"):
        battery_opex = model.prob.get_val("battery.OpEx", units="USD/year")[0]
        assert pytest.approx(battery_opex, rel=1e-1) == 23242.5

    with subtests.test("Check number of discharge timesteps"):
        num_discharge_timesteps = np.sum(battery_power > 1e-3)
        assert num_discharge_timesteps == 2204

    # Reference energies reflect the example's tighter solver tolerance. (AI)
    with subtests.test("Check total energy discharged"):
        dt_hours = model.plant_config["plant"]["simulation"]["dt"] / 3600
        total_energy_discharged = battery_power.sum() * dt_hours
        assert pytest.approx(total_energy_discharged, rel=1e-2) == 610126.25

    with subtests.test("Check total energy charged"):
        battery_charge = model.prob.get_val("battery.storage_electricity_charge", units="kW")
        total_energy_charged = battery_charge.sum() * dt_hours
        assert pytest.approx(total_energy_charged, rel=1e-3) == -674355.9557


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("paper_mill", None)])
def test_paper_mill_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    h2i = H2IntegrateModel(example_folder / "paper_mill_mn.yaml")

    h2i.run()

    h2i.post_process()

    paper_capacity = h2i.prob.get_val(
        "paper_mill.plant_capacity_mtpy",
        units="t/year",
    )[0]

    paper_capacity_factor = h2i.prob.get_val(
        "paper_mill.capacity_factor",
    )[0]

    saf_capacity = h2i.prob.get_val(
        "saf.plant_capacity_mtpy",
        units="t/year",
    )[0]

    saf_capacity_factor = h2i.prob.get_val(
        "saf.capacity_factor",
    )[0]

    lignin_in = h2i.prob.get_val(
        "saf.lignin_in",
        units="kg/h",
    )

    lignin_yield = 0.06  # t lignin/t paper
    pulp_yield = 1.1  # t pulp/t paper
    lignin_consumption = 1650  # kg lignin/t SAF

    with subtests.test("Paper Mill CapEx"):
        capex = h2i.prob.get_val("paper_mill.CapEx", units="USD")
        assert pytest.approx(capex, rel=1e-2) == 2500 * paper_capacity

    with subtests.test("Paper Mill OpEx"):
        opex = h2i.prob.get_val("paper_mill.OpEx", units="USD/year")
        assert pytest.approx(opex, rel=1e-2) == 1386000000

    with subtests.test("Paper Mill Variable OpEx"):
        varopex = h2i.prob.get_val("paper_mill.VarOpEx", units="USD/year")
        assert pytest.approx(varopex, rel=1e-2) == 705431159.4

    with subtests.test("Annual lignin production"):
        lignin = h2i.prob.get_val("paper_mill.annual_lignin_produced", units="kg/year")
        assert (
            pytest.approx(lignin, rel=1e-2)
            == paper_capacity * paper_capacity_factor * lignin_yield * 1000
        )

    with subtests.test("Annual pulp production"):
        pulp = h2i.prob.get_val("paper_mill.annual_pulp_out_produced", units="t/year")
        assert pytest.approx(pulp, rel=1e-2) == paper_capacity * paper_capacity_factor * pulp_yield

    expected_hourly_saf = np.minimum(
        saf_capacity * saf_capacity_factor / 8760,
        lignin_in / lignin_consumption,
    )

    with subtests.test("Annual SAF production"):
        saf = h2i.prob.get_val("saf.annual_saf_produced", units="t/year")
        assert pytest.approx(saf, rel=1e-2) == expected_hourly_saf.sum()

    with subtests.test("Paper mill lignin output is connected to SAF input"):
        lignin_out = h2i.prob.get_val("paper_mill.lignin_out", units="kg/h")
        lignin_in = h2i.prob.get_val("saf.lignin_in", units="kg/h")
        np.testing.assert_allclose(lignin_in, lignin_out, rtol=1e-6)


@pytest.mark.examples
@pytest.mark.parametrize(
    "data_folder,resource_data_folder,expected",
    [
        (
            "plm_converter_commodity_heuristic",
            None,
            {"command_sum": 778276.0, "command_max": 519.0, "nonzero_dispatch": 3648},
        ),
        (
            "plm_converter_price_heuristic",
            None,
            {"command_sum": 39615.0, "command_max": 140.0, "nonzero_dispatch": 516},
        ),
    ],
    ids=["commodity_peak_driven_mode", "price_peak_driven_mode"],
)
def test_plm_converter_heuristic_example(subtests, temp_copy_of_integration_data, expected):
    example_folder = temp_copy_of_integration_data

    model = H2IntegrateModel(example_folder / "plm_converter_heuristic.yaml")
    model.setup()
    model.run()

    command = model.prob.get_val("fuel_cell.electricity_command_value", units="kW")
    electricity_out = model.prob.get_val("fuel_cell.electricity_out", units="kW")
    unmet = model.prob.get_val("electrical_load_demand.unmet_electricity_demand_out", units="kW")
    grid_purchase = model.prob.get_val("grid_buy.electricity_out", units="kW")
    rated = model.prob.get_val("fuel_cell.rated_electricity_production", units="kW")

    with subtests.test("Fuel-cell command sum"):
        assert command.sum() == pytest.approx(expected["command_sum"], rel=1e-6)

    with subtests.test("Fuel-cell output matches command"):
        np.testing.assert_allclose(electricity_out, command, rtol=1e-9)

    with subtests.test("Fuel-cell command max"):
        assert command.max() == pytest.approx(expected["command_max"], rel=1e-6)

    with subtests.test("Unmet demand equals grid purchase"):
        assert unmet.sum() == pytest.approx(grid_purchase.sum(), rel=1e-9)

    with subtests.test("Rated fuel-cell production"):
        assert rated[0] == pytest.approx(1000.0, rel=1e-9)

    with subtests.test("Nonzero dispatch timesteps"):
        assert np.sum(command > 0) == expected["nonzero_dispatch"]


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("texas_ammonia", None)])
def test_simple_ammonia_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(example_folder / "texas_ammonia.yaml")

    # Run the model
    model.run()

    model.post_process()

    # Subtests for checking specific values
    with subtests.test("Check Wind+PV CapEx"):
        wind_pv_capex = (
            model.prob.get_val("wind.CapEx", units="USD")[0]
            + model.prob.get_val("solar.CapEx", units="USD")[0]
        )
        assert pytest.approx(wind_pv_capex, rel=1e-3) == 1.75469962e09

    with subtests.test("Check Wind+PV OpEx"):
        wind_pv_opex = (
            model.prob.get_val("wind.OpEx", units="USD/yr")[0]
            + model.prob.get_val("solar.OpEx", units="USD/yr")[0]
        )
        assert pytest.approx(wind_pv_opex, rel=1e-3) == 32953490.4

    with subtests.test("Check electrolyzer CapEx"):
        assert (
            pytest.approx(model.prob.get_val("electrolyzer.CapEx", units="USD"), rel=1e-3)
            == 6.00412524e08
        )

    with subtests.test("Check electrolyzer OpEx"):
        assert (
            pytest.approx(model.prob.get_val("electrolyzer.OpEx", units="USD/year"), rel=1e-3)
            == 14703155.39207595
        )

    with subtests.test("Check H2 storage CapEx"):
        assert (
            pytest.approx(model.prob.get_val("h2_storage.CapEx", units="USD")[0], rel=1e-3)
            == 69619932.33579609
        )

    with subtests.test("Check H2 storage OpEx"):
        assert (
            pytest.approx(model.prob.get_val("h2_storage.OpEx", units="USD/year")[0], rel=1e-3)
            == 3112736.4523414522
        )

    with subtests.test("Check ammonia CapEx"):
        assert (
            pytest.approx(model.prob.get_val("ammonia.CapEx", units="USD"), rel=1e-3)
            == 1.0124126e08
        )

    with subtests.test("Check ammonia OpEx"):
        assert (
            pytest.approx(model.prob.get_val("ammonia.OpEx", units="USD/year"), rel=1e-3)
            == 11178036.31197754
        )

    with subtests.test("Check total adjusted CapEx"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_hydrogen.total_capex_adjusted", units="USD")[
                    0
                ],
                rel=1e-3,
            )
            == 2581889781.7210965
        )

    with subtests.test("Check total adjusted OpEx"):
        assert (
            pytest.approx(
                model.prob.get_val(
                    "finance_subgroup_hydrogen.total_opex_adjusted", units="USD/year"
                )[0],
                rel=1e-3,
            )
            == 53993917.770878166
        )

    # Currently underestimated compared to the Reference Design Doc
    with subtests.test("Check LCOH"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_hydrogen.LCOH", units="USD/kg")[0],
                rel=1e-3,
            )
            == 4.162882441402767
        )

    with subtests.test("Check price of hydrogen"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_hydrogen.price_hydrogen", units="USD/kg")[0],
                rel=1e-3,
            )
            == 4.162882441402767
        )

    # Currently underestimated compared to the Reference Design Doc
    with subtests.test("Check LCOA"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_ammonia.LCOA", units="USD/kg")[0],
                rel=1e-3,
            )
            == 1.01876179397
        )

    # Check that the expected output files exist
    outputs_dir = example_folder / "outputs"
    assert (
        outputs_dir / "profast_output_finance_subgroup_ammonia-ammonia_config.yaml"
    ).is_file(), "profast_output_ammonia_ammonia_config.yaml not found"
    assert (
        outputs_dir / "profast_output_finance_subgroup_electricity-electricity_config.yaml"
    ).is_file(), "profast_output_electricity_electricity_config.yaml not found"
    assert (
        outputs_dir / "profast_output_finance_subgroup_hydrogen-hydrogen_config.yaml"
    ).is_file(), "profast_output_hydrogen_hydrogen_config.yaml not found"


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("floris", None)])
def test_floris_example(subtests, temp_copy_of_integration_data):
    example_folder = temp_copy_of_integration_data

    driver_config = load_yaml(example_folder / "driver_config.yaml")
    tech_config = load_yaml(example_folder / "tech_config.yaml")
    plant_config = load_yaml(example_folder / "plant_config.yaml")

    h2i_config = {
        "name": "H2Integrate_config",
        "system_summary": "",
        "driver_config": driver_config,
        "technology_config": tech_config,
        "plant_config": plant_config,
    }

    # Create a H2I model
    h2i = H2IntegrateModel(h2i_config)

    # Run the model
    h2i.run()

    with subtests.test("Distributed LCOE"):
        assert (
            pytest.approx(
                h2i.prob.get_val("finance_subgroup_distributed.LCOE", units="USD/MW/h")[0], rel=1e-6
            )
            == 94.86633261636857
        )
    with subtests.test("Utility LCOE"):
        assert (
            pytest.approx(
                h2i.prob.get_val("finance_subgroup_utility.LCOE", units="USD/MW/h")[0], rel=1e-6
            )
            == 54.2709437311
        )

    with subtests.test("Total LCOE"):
        assert (
            pytest.approx(
                h2i.prob.get_val("finance_subgroup_total_electricity.LCOE", units="USD/MW/h")[0],
                rel=1e-6,
            )
            == 57.39614177712789
        )

    with subtests.test("Distributed wind plant capacity"):
        assert (
            pytest.approx(
                h2i.prob.get_val("distributed_wind_plant.rated_electricity_production", units="MW"),
                rel=1e-6,
            )
            == 16.5
        )

    with subtests.test("Total distributed electricity production"):
        assert (
            pytest.approx(
                np.sum(
                    h2i.prob.get_val(
                        "distributed_wind_plant.total_electricity_produced", units="MW*h"
                    )
                ),
                rel=1e-6,
            )
            == 33938.129582746864
        )

    with subtests.test("Total utility electricity production"):
        assert (
            pytest.approx(
                h2i.prob.get_val("utility_wind_plant.electricity_out", units="MW").sum(), rel=1e-6
            )
            == 406908.03381618496
        )

    with subtests.test("Distributed wind capacity factor"):
        assert (
            pytest.approx(
                h2i.prob.get_val("distributed_wind_plant.capacity_factor", units="percent")[0],
                rel=1e-6,
            )
            == 23.480095186624368
        )

    with subtests.test("Utility wind plant capacity"):
        assert (
            pytest.approx(
                h2i.prob.get_val("utility_wind_plant.rated_electricity_production", units="MW"),
                rel=1e-6,
            )
            == 120.0
        )

    with subtests.test("Distributed wind site location"):
        assert (
            pytest.approx(h2i.prob.get_val("distributed_wind_site.latitude", units="deg"), rel=1e-6)
            == 44.04218
        )
        assert (
            pytest.approx(
                h2i.prob.get_val("distributed_wind_site.longitude", units="deg"), rel=1e-6
            )
            == -95.19757
        )

    with subtests.test("Distributed wind plant resource location"):
        assert (
            pytest.approx(
                h2i.prob.get_val("distributed_wind_plant.wind_resource_data")["site_lat"], abs=1e-2
            )
            == 44.04218
        )
        assert (
            pytest.approx(
                h2i.prob.get_val("distributed_wind_plant.wind_resource_data")["site_lon"], abs=1e-2
            )
            == -95.19757
        )

    with subtests.test("Utility wind site location"):
        assert (
            pytest.approx(h2i.prob.get_val("utility_wind_site.latitude", units="deg"), rel=1e-6)
            == 35.2018863
        )
        assert (
            pytest.approx(h2i.prob.get_val("utility_wind_site.longitude", units="deg"), rel=1e-6)
            == -101.945027
        )

    with subtests.test("Utility wind plant resource location"):
        assert (
            pytest.approx(
                h2i.prob.get_val("utility_wind_plant.wind_resource_data")["site_lat"], abs=1e-2
            )
            == 35.2018863
        )
        assert (
            pytest.approx(
                h2i.prob.get_val("utility_wind_plant.wind_resource_data")["site_lon"], abs=1e-2
            )
            == -101.945027
        )
