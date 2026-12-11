"""
Ammonia Synloop
===============

Reference hybrid plant with an ammonia synthesis loop drawing from a hydrogen electrolyzer and
storage.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "solar", "battery", "electrolyzer", "hydrogen", "salt-cavern", "ammonia", "profast", "pysam", "pyomo"]  # noqa: E501
# sphinx_gallery_end_ignore

import numpy as np

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir
from h2integrate.tools.run_cases import modify_tech_config, load_tech_config_cases


data_path = EXAMPLE_DIR / "chemicals/data/ammonia_synloop"

with temp_chdir(data_path):
    # Create a H2Integrate model
    model = H2IntegrateModel("ammonia_synloop.yaml")

    # Load cases
    cases = load_tech_config_cases("hb_inputs.csv")

# Modify and run the model for different cases
case_list = [
    "Haber Bosch Big",
    "Haber Bosch Small",
]
for case_name in case_list:
    case = cases[case_name]
    model = modify_tech_config(model, case)
    # Set battery demand profile to electrolyzer capacity
    # TODO: Update with demand module once it is developed
    demand_profile = np.ones(8760) * 640.0
    model.setup()
    model.prob.set_val("battery.electricity_set_point", demand_profile, units="MW")
    model.run()
    model.post_process()
