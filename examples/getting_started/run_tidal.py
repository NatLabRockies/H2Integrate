"""
Tidal Power
===========

Tidal power plant demonstration.

Longer Description.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["tidal", "pysam", "profast"]
# sphinx_gallery_end_ignore

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


# Create and run an H2Integrate model
with temp_chdir(EXAMPLE_DIR / "getting_started/tidal"):
    h2i = H2IntegrateModel("tidal.yaml")
    h2i.run()

# Post-process the results
h2i.post_process()
