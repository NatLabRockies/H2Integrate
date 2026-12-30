"""
Hybrid Hydrogen Plant
=================

Simulate a hydrogen system powered by renewables

Wind plant: 125 MWac
Solar plant: 400 MWdc (298.5 MWac)
425 MW of electricity generation
electrolyzer: 21 clusters, 15 MW each (rated efficiency of 51 kWh/kg)
315 MW electrolyzer could make 6 kg/h
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["tech: wind", "resource: nlr api", "tech: pv", "software: PySAM", "tech: electrolyzer", "tech: h2_storage", "finance: groups", "finance: ProFastLCO", "software: ProFAST"]  # noqa: E501
# sphinx_gallery_end_ignore

from h2integrate import (
    EXAMPLE_DIR,
    H2IntegrateModel,
    load_tech_yaml,
    load_plant_yaml,
    load_driver_yaml,
)


ex_folder = EXAMPLE_DIR / "getting_started" / "04_storage"

driver_config = load_driver_yaml(ex_folder / "driver_config.yaml")
tech_config = load_tech_yaml(ex_folder / "tech_config.yaml")
plant_config = load_plant_yaml(ex_folder / "plant_config.yaml")

h2i_config = {
    "driver_config": driver_config,
    "technology_config": tech_config,
    "plant_config": plant_config,
}

h2i = H2IntegrateModel(h2i_config)
h2i.setup()
h2i.run()
