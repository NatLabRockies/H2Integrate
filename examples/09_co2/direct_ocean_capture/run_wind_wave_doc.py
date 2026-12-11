"""
Direct Ocean Capture Powered by Wind & Wave
===========================================

Thumbnail Alt Text.

Longer Description.
"""

from h2integrate import EXAMPLE_DIR, H2IntegrateModel


example_path = EXAMPLE_DIR / "09_co2/direct_ocean_capture"
h2i_model = H2IntegrateModel(example_path / "offshore_plant_doc.yaml")

# Run the model
h2i_model.run()

# Post-process the results
h2i_model.post_process()
