"""
Iron Mapping
============

Use built in H2I mapping tools to plot a 3-step iron mining, transport, and reduction process.

This example is focused not on the use of the main H2I model tools, but the post-processing mapping
functions. The H2I model has already been run over several locations, with the data saved and
tracked as a .csv in `./ex_28_out`. To run the model yourself, change the boolean `rerun_model` at
the top of the script to `True`.
Warning: this may take some time (up to a few minutes) depending on your PC's processing capability.

"""

import pandas as pd

from h2integrate import (
    ROOT_DIR,
    INTEGRATION_TEST_DIR,
    H2IntegrateModel,
    load_tech_yaml,
    load_plant_yaml,
    load_driver_yaml,
)
from h2integrate.tools.run_cases import modify_tech_config, load_tech_config_cases
from h2integrate.postprocess.mapping import (
    plot_geospatial_point_heat_map,
    plot_straight_line_shipping_routes,
)


# TODO: Pull ore/transport prices from separate runs, not static csvs - ALMOST THERE

# NOTE:
# If this example has already been run and the cases_transport.csv or cases_transport.sql file
# are saved in ./ex_28_out,
# you may leave rerun_model = False to save on run time.
# Otherwise, set rerun_model = True to produce the
# cases_iron_plant.csv + cases_transport.csv / cases_iron_plant.sql + cases_transport.sql results
rerun_model = True

# Define filepaths
ex_dir = INTEGRATION_TEST_DIR / "iron_mapping"
ex_out_dir = ex_dir / "ex_out"
save_plot_filepath = ex_out_dir / "example_iron_map.png"
save_plot_filepath.unlink(missing_ok=True)
ore_prices_filepath = ex_dir / "example_ore_prices.csv"
transport_results_filepath = ex_out_dir / "cases_transport.csv"
iron_plant_results_filepath = ex_out_dir / "cases_iron_plant.csv"
shipping_coords_filepath = ROOT_DIR / "converters/iron/simple_transport/shipping_coords.csv"
shipping_prices_filepath = ex_dir / "example_shipping_prices.csv"

# Set config inputs to create H2Integrate model
tech_config = load_tech_yaml(ex_dir / "tech_config.yaml")
plant_config = load_plant_yaml(ex_dir / "plant_config.yaml")
driver_config = load_driver_yaml(ex_dir / "driver_config.yaml")
input_config = {
    "name": "H2Integrate_config",
    "system_summary": "hybrid plant containing ammonia plant and electrolyzer",
    "driver_config": driver_config,
    "plant_config": plant_config,
    "technology_config": tech_config,
}

if rerun_model:
    # Run mine sweep
    mine_model = H2IntegrateModel(input_config)
    case_file = ex_dir / "mine_inputs.csv"
    cases = load_tech_config_cases(case_file)
    casenames = ["Northshore", "Hibbing", "United"]
    casenames = list(cases.keys())
    ore_prices = pd.read_csv(ore_prices_filepath, index_col=0)
    for casename in casenames:
        mine_model = modify_tech_config(mine_model, cases[casename])
        mine_model.run()
        ore_cost = float(
            mine_model.model.get_val("finance_subgroup_iron_ore.LCOI", units="USD/t")[0]
        )
        ore_prices.loc[casename, "ore_cost_per_tonne"] = ore_cost
        mine_model.post_process(summarize_sql=True)
    ore_prices.to_csv(ore_prices_filepath)

    # Run transport sweep
    input_config["driver_config"] = load_driver_yaml(ex_dir / "driver_transport.yaml")
    transport_model = H2IntegrateModel(input_config)
    transport_model.run()
    transport_model.post_process(summarize_sql=True)

    # Run iron plant sweep
    input_config["driver_config"] = load_driver_yaml(ex_dir / "driver_iron_plant.yaml")
    iron_plant_model = H2IntegrateModel(input_config)
    iron_plant_model.run()
    iron_plant_model.post_process(summarize_sql=True)

# Add a layer for example ore cost prices from select mines
fig, ax, _, ore_cost_layer_gdf = plot_geospatial_point_heat_map(
    case_results_fpath=ore_prices_filepath,
    metric_to_plot="ore_cost_per_tonne",
    metric_multiplier=1 / 1000,  # Convert from $/t to $/kg
    map_preferences={
        "figsize": (5, 4),
        "colormap": "Greens",
        "marker": "o",
        "colorbar_bbox_to_anchor": (0.1, 0.97, 1, 1),
        "colorbar_label": "Levelized Cost of\nIron Ore Pellets\n[$/kg ore]",
        "colorbar_limits": (0.12, 0.16),
        "colorbar_width": "35%",
        "colorbar_num_ticks": 3,
        "horz_alignment": ["left", "center", "right"],
        "vert_alignment": ["bottom", "top", "bottom"],
        "label_offset_x": [3, 0, -3],
        "label_offset_y": [3, -6, 3],
    },
)

# Add a layer for example waterway shipping cost from select mines to select ports
fig, ax, _, shipping_cost_layer_gdf = plot_geospatial_point_heat_map(
    case_results_fpath=transport_results_filepath,
    latitude_var_name="iron_transport.destination_latitude (deg)",
    longitude_var_name="iron_transport.destination_longitude (deg)",
    metric_to_plot="iron_transport.iron_transport_cost (USD/t)",
    metric_multiplier=1 / 1000,  # Convert from $/t to $/kg
    map_preferences={
        "figsize": (5, 4),
        "colormap": "Greys",
        "marker": "d",
        "markersize": 80,
        "colorbar_bbox_to_anchor": (0.6, 0.85, 1, 1),
        "colorbar_label": "Waterway\nShipping Cost\n[$/kg ore]",
        "colorbar_limits": (0.025, 0.029),
        "colorbar_width": "35%",
        "colorbar_num_ticks": 3,
        "horz_alignment": ["right", "left"],
        "label_offset_x": [-3, 3],
    },
    fig=fig,
    ax=ax,
    base_layer_gdf=ore_cost_layer_gdf,
)

# Plot the LCOI results with geopandas and contextily
fig, ax, _, lcoi_layer_gdf = plot_geospatial_point_heat_map(
    case_results_fpath=iron_plant_results_filepath,
    latitude_var_name="iron_transport.destination_latitude (deg)",
    longitude_var_name="iron_transport.destination_longitude (deg)",
    metric_to_plot="finance_subgroup_sponge_iron.LCOS (USD/t)",
    metric_multiplier=1 / 1000,  # Convert from $/t to $/kg
    map_preferences={
        "figsize": (5, 4),
        "colorbar_label": "Levelized Cost of\nIron [$/kg]",
        "colorbar_limits": (0.25, 0.45),
        "colorbar_width": "35%",
        "colorbar_num_ticks": 3,
        "colorbar_bbox_to_anchor": (0.6, 0.37, 1.0, 1.0),
        "horz_alignment": ["right", "left", "left", "right", "left"],
        "vert_alignment": ["top"],
        "label_offset_x": [3, 3, 3, -3, 3],
        "label_offset_y": [-6, -3, -3, -3, -3],
    },
    save_sql_file_to_csv=True,
    fig=fig,
    ax=ax,
    base_layer_gdf=[ore_cost_layer_gdf, shipping_cost_layer_gdf],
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
fig, ax, transport_layer3_gdf = plot_straight_line_shipping_routes(
    shipping_coords_fpath=shipping_coords_filepath,
    shipping_route=chicago_route,
    map_preferences={
        "figure_title": "Example Iron Costs",
        "figsize": (5, 4),
        "basemap_upperpad": 0.5,
        "basemap_lowerpad": 0.2,
        "basemap_leftpad": 0.05,
        "basemap_rightpad": 0.45,
        "basemap_zoom": 4,
    },
    fig=fig,
    ax=ax,
    base_layer_gdf=[
        lcoi_layer_gdf,
        ore_cost_layer_gdf,
        shipping_cost_layer_gdf,
        transport_layer1_gdf,
        transport_layer2_gdf,
    ],
    show_plot=True,
    save_plot_fpath=save_plot_filepath,
    save_plot_dpi=600,
)
