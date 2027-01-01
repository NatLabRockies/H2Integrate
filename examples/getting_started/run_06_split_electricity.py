"""
06. Split electricity
========================

Split electricity generated from a wind plant to a produce hydrogen
and sell any remaining hydrogen to the grid

Key Takeaways
-------------

* **Connecting Site Location to Technologies**
  - Demonstrates how to use ``site_to_tech_connections`` to pass
    latitude and longitude to a technology model
* **Using a splitter**
  - Demonstrates how to use a splitter to split a profile
* **Including a Transport Cost Model**
  - Demonstrates how to use a generic transport cost model and
    include it in finance calculations

Supporting Documentation
------------------------
* :doc:`/user_guide/connecting_technologies` - section
    "Combiner and splitter connections" details splitter logic

"""

import numpy as np

from h2integrate import (
    EXAMPLE_DIR,
    H2I_LIBRARY_DIR,
    H2IntegrateModel,
    load_yaml,
    load_tech_yaml,
    load_plant_yaml,
    load_driver_yaml,
)


ex_folder = EXAMPLE_DIR / "getting_started" / "06_grid_with_splitter"
sell_price_profile_fpath = H2I_LIBRARY_DIR / "demand_profiles" / "lmp_profile.yaml"
sell_price_hourly = load_yaml(sell_price_profile_fpath)

driver_config = load_driver_yaml(ex_folder / "driver_config.yaml")
tech_config = load_tech_yaml(ex_folder / "tech_config.yaml")
plant_config = load_plant_yaml(ex_folder / "plant_config.yaml")

grid_config = tech_config["technologies"]["grid_sell"]["model_inputs"]
grid_config["cost_parameters"]["electricity_sell_price"] = sell_price_hourly[:8760]

h2i_config = {
    "driver_config": driver_config,
    "technology_config": tech_config,
    "plant_config": plant_config,
}

h2i = H2IntegrateModel(h2i_config)
h2i.setup()
h2i.prob.set_val("splitter.prescribed_commodity_to_priority_tech", np.full(8760, 100.0), units="MW")
h2i.run()
