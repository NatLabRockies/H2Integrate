"""
FLORIS Wind Plant
=================

Running FLORIS within H2Integrate.

Longer Description.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "floris", "pysam", "meteo-historical", "resource", "profast", "grid"]  # noqa: E501
# sphinx_gallery_end_ignore

from h2integrate import EXAMPLE_DIR, H2IntegrateModel, load_yaml
from h2integrate.core.file_utils import temp_chdir


example_path = EXAMPLE_DIR / "misc_tools/floris"

driver_config = load_yaml(example_path / "driver_config.yaml")
tech_config = load_yaml(example_path / "tech_config.yaml")
plant_config = load_yaml(example_path / "plant_config.yaml")

h2i_config = {
    "name": "H2Integrate_config",
    "system_summary": "",
    "driver_config": driver_config,
    "technology_config": tech_config,
    "plant_config": plant_config,
}

# Create and run a H2I model
with temp_chdir(example_path):
    h2i = H2IntegrateModel(h2i_config)
    h2i.run()

h2i.post_process()
