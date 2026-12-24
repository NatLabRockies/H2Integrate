"""
Wind Plant Electrolysis
=======================

Thumbnail Alt Text.

Longer Description.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "hydrogen", "electrolyzer", "pysam", "nlr-wtk", "resource", "cobyla", "optimization", "profast"]  # noqa: E501
# sphinx_gallery_end_ignore

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


with temp_chdir(EXAMPLE_DIR / "design_studies/wind_h2_opt"):
    h2i = H2IntegrateModel("wind_plant_electrolyzer.yaml")
    h2i.run()

h2i.post_process()
