"""
Wind and PV Power Plant
=================

Simulate the performance of a wind and PV plant, comparing co-located
performance to non co-located performance.

Shows usage of `set_val`, initializing `H2IntegrateModel` from a dictionary,
and saving results to a .sql file
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["tech: wind", "resource: nlr api", "tech: pv", "software: PySAM"]  # noqa: E501
# sphinx_gallery_end_ignore

from h2integrate import (
    EXAMPLE_DIR,
    H2IntegrateModel,
    load_tech_yaml,
    load_plant_yaml,
    load_driver_yaml,
)


# %%
# Create and run an H2Integrate model with co-located wind and solar resource
# -----------------------------------

# First, run with plant config using resources defined for the same site
ex_folder = EXAMPLE_DIR / "getting_started" / "02_two_technologies"

driver_config = load_driver_yaml(ex_folder / "driver_config.yaml")
tech_config = load_tech_yaml(ex_folder / "tech_config.yaml")
plant_config_1site = load_plant_yaml(ex_folder / "plant_config_one_site.yaml")

# update the output folder for the driver config
driver_config["general"]["folder_output"] = ex_folder / "outputs"
driver_config["recorder"]["file"] = "cases_colocated.sql"
h2i_config = {
    "driver_config": driver_config,
    "technology_config": tech_config,
    "plant_config": plant_config_1site,
}
h2i = H2IntegrateModel(h2i_config)
h2i.setup()
h2i.run()
h2i.post_process(print_results=False, summarize_sql=True)


# %%
# Create and run an H2Integrate model with resources at different sites
# -----------------------------------

# Second, run with the plant config with resources at separate locations
plant_config_2sites = load_plant_yaml(ex_folder / "plant_config_two_sites.yaml")
# change the filename for the recorder
driver_config["recorder"]["file"] = "cases_2sites.sql"

h2i_config = {
    "driver_config": driver_config,
    "technology_config": tech_config,
    "plant_config": plant_config_2sites,
}
h2i = H2IntegrateModel(h2i_config)
h2i.setup()
# change the site of the solar resource to a different location
h2i.prob.set_val("solar_site.latitude", 34.22, units="deg")
h2i.prob.set_val("solar_site.longitude", -102.75, units="deg")
h2i.run()
h2i.post_process(print_results=False, summarize_sql=True)
