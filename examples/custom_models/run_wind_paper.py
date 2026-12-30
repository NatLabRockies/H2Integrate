"""
Wind Plant Paper Production
===========================

Thumbnail Alt Text.

Longer Description.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "pysam", "paper-mill", "custom-technology", "nrel-wtk", "resource"]  # noqa: E501
# sphinx_gallery_end_ignore

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


with temp_chdir(EXAMPLE_DIR / "custom_models/wind_paper"):
    h2i = H2IntegrateModel("wind_plant_paper.yaml")
    h2i.run()

h2i.post_process()
