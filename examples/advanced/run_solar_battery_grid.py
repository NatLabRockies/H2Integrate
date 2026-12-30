"""
Unified Solar Battery Grid System
=================================

Demonstrates a unified grid component with solar and battery, running all timesteps at once.

This example demonstrates a solar + battery + grid system that showcases the unified grid component.
The system can both buy electricity from the grid and sell excess electricity back to the grid using
separate grid connection instances.

.. include:: ../../../examples/advanced/solar_battery_grid/readme_insert.rst
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "solar", "battery", "storage", "pysam", "goes-aggregated", "profast", "resource", "profast", "grid", "demand", "open-loop"]  # noqa: E501
# sphinx_gallery_end_ignore

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


# Create and run an H2I model
with temp_chdir(EXAMPLE_DIR / "advanced/solar_battery_grid"):
    h2i = H2IntegrateModel("solar_battery_grid.yaml")
    h2i.run()

# Post-process the results
h2i.post_process()
