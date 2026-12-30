"""
Wind, Solar, and Natural Gas Load Demand
========================================

Electricity generation with wind, solar, and natural gas plant for a fixed electrical load demand.

Longer Description.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "solar", "natural-gas", "battery", "storage", "demand", "demand-following", "dispatch", "pysam", "meteo-historical", "nlr-wtk", "resource", "optimization", "profast"]  # noqa: E501
# sphinx_gallery_end_ignore

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


# Create and run an H2I model with a fixed electricity load demand
example_path = EXAMPLE_DIR / "system_level_control/yes_hydrogen"
with temp_chdir(example_path):
    h2i = H2IntegrateModel(example_path / "wind_ng_demand.yaml")
    h2i.setup()
    h2i.run()

# Post-process the results
h2i.post_process()
