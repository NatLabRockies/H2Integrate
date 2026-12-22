"""
Natural Gas Plant
=================

Thumbnail Alt Text.

Longer Description.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "solar", "hydrogen", "electrolyzer", "pysam", "finance", "feedstock", "grid", "demand", "connection"]  # noqa: E501
# sphinx_gallery_end_ignore

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


# Create and run an H2Integrate model
with temp_chdir(EXAMPLE_DIR / "getting_started/natural_gas"):
    h2i = H2IntegrateModel(EXAMPLE_DIR / "natgas.yaml")
    h2i.run()

# Post-process the results
h2i.post_process()
