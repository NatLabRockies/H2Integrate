"""
CO2 Hydrogenation for Methanol
==============================

Thumbnail Alt Text.

Longer Description.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "solar", "electrolyzer", "hydrogen", "co2-hydrogenation", "methanol", "pysam"]  # noqa: E501
# sphinx_gallery_end_ignore

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


# Create and run an H2I model from the examples directory
with temp_chdir(EXAMPLE_DIR / "chemicals/co2_hydrogenation"):
    h2i = H2IntegrateModel("co2h_methanol.yaml")

    h2i.run()

h2i.post_process()
