"""
Creating Ammonia, in Texas
==========================

Reference hybrid plant in Texas producing ammonia.

Longer Description.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "solar", "battery", "electrolyzer", "hydrogen", "salt-cavern", "ammonia", "profast", "pysam", "pyomo"]  # noqa: E501
# sphinx_gallery_end_ignore

import numpy as np

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir
from h2integrate.postprocess.sql_timeseries_to_csv import save_case_timeseries_as_csv


data_path = EXAMPLE_DIR / "chemicals/texas_ammonia"

with temp_chdir(data_path):
    # Create a H2Integrate model
    model = H2IntegrateModel(data_path / "texas_ammonia.yaml")

    # Set battery demand profile to electrolyzer capacity
    # TODO: Update with demand module once it is developed
    demand_profile = np.ones(8760) * 640.0
    model.setup()
    model.prob.set_val("battery.electricity_set_point", demand_profile, units="MW")

    # Run the model
    model.run()

model.post_process()

# Save all timeseries data to a csv file
with temp_chdir(data_path):
    timeseries_data = save_case_timeseries_as_csv(model.recorder_path)

    # Get a subset of timeseries data
    vars_to_save = [
        "electrolyzer.hydrogen_out",
        "combiner.electricity_out",
        "ammonia.ammonia_out",
        "h2_storage.hydrogen_out",
    ]

    # Don't save subset of timeseries to a csv file using save_to_file=False
    timeseries_data = save_case_timeseries_as_csv(
        model.recorder_path, vars_to_save=vars_to_save, save_to_file=False
    )
