"""
Reference Hybrid Plant Producing Hydrogen and Steel
===================================================

Wind, solar, and battery with electrolysis and grid-connected steel plant.

Using a reference hybrid plant located in Minnesota consisting of wind and solar generation with
battery storage, this example demonstrates the production of hydrogen using an electrolyzer and
steel through a grid-connected plant.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "solar", "electrolyzer", "hydrogen", "battery", "steel", "profast", "pysam", "pyomo"]  # noqa: E501
# sphinx_gallery_end_ignore

import numpy as np

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


# Create a H2Integrate model within the data folder to ensure relative file references are found
data_path = EXAMPLE_DIR / "hybrid_to_steel/data/mn_hydrogen_and_steel"
with temp_chdir(data_path):
    model = H2IntegrateModel("onshore_steel_mn.yaml")

    # Set battery demand profile to electrolyzer capacity
    # TODO: Update with demand module once it is developed
    demand_profile = np.ones(8760) * 720.0
    model.setup()
    model.prob.set_val("battery.electricity_set_point", demand_profile, units="MW")

# Run the model
model.run()

model.post_process()
