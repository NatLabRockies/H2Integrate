"""
Creating Ammonia, in Texas
==========================

Thumbnail Alt Text.

Longer Description.
"""

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.postprocess.sql_timeseries_to_csv import save_case_timeseries_as_csv


# Create a H2Integrate model
model = H2IntegrateModel(EXAMPLE_DIR / "02_texas_ammonia/02_texas_ammonia.yaml")

# Run the model
model.run()

model.post_process()

# Save all timeseries data to a csv file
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
