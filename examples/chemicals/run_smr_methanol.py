"""
Small Modular Nuclear Reactor for Methanol
==========================================

Thumbnail Alt Text.

Longer Description.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["nuclear", "small-modular-reactor"", "methanol"]
# sphinx_gallery_end_ignore

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


# Create and run an H2I model
with temp_chdir(EXAMPLE_DIR / "chemicals/smr/"):
    h2i = H2IntegrateModel("03_smr_methanol.yaml")
    h2i.run()

h2i.post_process()
