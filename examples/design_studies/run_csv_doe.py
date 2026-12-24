"""
Design of Experiments via CSV
=============================

Minimal working example from the parameter sweep user guide docs.

Longer Description.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["solar", "hydrogen", "electrolyzer", "pysam", "goes-aggregated", "resource", "optimization"]  # noqa: E501
# sphinx_gallery_end_ignore

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.dict_utils import update_defaults
from h2integrate.core.file_utils import load_yaml, temp_chdir, check_file_format_for_csv_generator


# Load the configurations and run the model
example_path = EXAMPLE_DIR / "design_studies/solar_electrolyzer_doe"
config = load_yaml(example_path / "solar_electrolyzer_doe.yaml")

driver_config = load_yaml(example_path / config["driver_config"])
csv_config_fn = driver_config["driver"]["parameter_sweep"]["filename"]

try:
    with temp_chdir(example_path):
        model = H2IntegrateModel(config)
        model.run()
except UserWarning as e:
    print(f"Caught UserWarning: {e}")


# %%
# To fix the issue with the UserWarning, we'll take the following steps to try and fix
# the bug in our CSV file:
# 1. Run the `check_file_format_for_csv_generator` method mentioned in the UserWarning
#   and create a new csv file that is hopefully free of errors
# 2. Make a new driver config file that has "filename" point to the new csv file created
#   in Step 1.
# 3. Make a new top-level config file that points to the updated driver config file
#   created in Step 2.

# Step 1
new_csv_filename = check_file_format_for_csv_generator(
    example_path / csv_config_fn,
    driver_config,
    check_only=False,
    overwrite_file=False,
)

# Step 2
updated_driver = update_defaults(
    driver_config["driver"],
    "filename",
    new_csv_filename.name,
)
driver_config["driver"].update(updated_driver)
print(f"New parameter sweep driver CSV file: {new_csv_filename}")

# Step 3
config["driver_config"] = driver_config

# Rerun the model
with temp_chdir(example_path):
    model = H2IntegrateModel(config)
    model.run()
