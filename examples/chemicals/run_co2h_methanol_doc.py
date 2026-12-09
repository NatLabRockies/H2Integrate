"""
Direct Ocean Capture CO2 Hydrogenation for Methanol
===================================================

Thumbnail Alt Text.

Longer Description.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "solar", "electrolyzer", "hydrogen", "co2-hydrogenation", "direct-ocean-capture", "methanol", "pysam"]  # noqa: E501
# sphinx_gallery_end_ignore

from examples.chemicals.data.co2_hydrogenation_doc.plot_co2h_methanol_doc import plot_methanol

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


# Create and run an H2I model
with temp_chdir(EXAMPLE_DIR / "chemicals/co2_hydrogenation_doc/"):
    h2i = H2IntegrateModel("co2h_methanol_doc.yaml")
    h2i.run()

h2i.post_process()

# Plot major in/out flows
plot_methanol(h2i.prob.model)
