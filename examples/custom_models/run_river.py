"""
Run of River Hydropower
=======================

Thumbnail Alt Text.

Longer Description.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["run-of-river", "hydropower", "profast"]
# sphinx_gallery_end_ignore

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


example_path = EXAMPLE_DIR / "custom_models/run_of_river_plant"
with temp_chdir(example_path):
    # Create and run an H2I model
    h2i = H2IntegrateModel(example_path / "run_of_river.yaml")
    h2i.run()

# Post-process the results
h2i.post_process()
