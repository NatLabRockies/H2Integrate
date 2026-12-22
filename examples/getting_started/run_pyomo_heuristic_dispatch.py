"""
Pyomo Heuristic Dispatching
===========================

Hybrid energy generation and storage controlled for a specified load profile.

This hybrid plant contains wind and battery storage technologies. The system is designed to meet a
specific electrical load.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "battery", "combiner", "pysam", "pyomo", "dispatch"]
# sphinx_gallery_end_ignore

import numpy as np
from matplotlib import pyplot as plt

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


# Create and run an H2Integrate model
with temp_chdir(EXAMPLE_DIR / "getting_started/pyomo_heuristic_dispatch"):
    model = H2IntegrateModel("pyomo_heuristic_dispatch.yaml")

    # TODO: Update with demand module once it is developed
    model.setup()
    demand_profile = np.ones(8760) * 50.0
    model.prob.set_val("battery.electricity_set_point", demand_profile, units="MW")

    model.run()

# %%
# Plot the Results
# ----------------
#
fig, ax = plt.subplots(2, 1, sharex=True)

start_hour = 0
end_hour = 200

ax[0].plot(
    range(start_hour, end_hour),
    model.prob.get_val("battery.SOC", units="percent")[start_hour:end_hour],
    label="SOC",
)
ax[0].set_ylabel("SOC (%)")
ax[0].set_ylim([0, 110])
ax[0].axhline(y=90.0, linestyle=":", color="k", alpha=0.5, label="Max Charge")
ax[0].legend()

ax[1].plot(
    range(start_hour, end_hour),
    model.prob.get_val("battery.electricity_in", units="MW")[start_hour:end_hour],
    linestyle="-",
    label="Electricity In (MW)",
)
ax[1].plot(
    range(start_hour, end_hour),
    model.prob.get_val("electrical_load_demand.unused_electricity_out", units="MW")[
        start_hour:end_hour
    ],
    linestyle=":",
    label="Unused Electricity (MW)",
)
ax[1].plot(
    range(start_hour, end_hour),
    model.prob.get_val("electrical_load_demand.unmet_electricity_demand_out", units="MW")[
        start_hour:end_hour
    ],
    linestyle=":",
    label="Unmet Electrical Demand (MW)",
)
ax[1].plot(
    range(start_hour, end_hour),
    model.prob.get_val("battery.electricity_out", units="MW")[start_hour:end_hour],
    linestyle="-",
    label="Electricity Out (MW)",
)
ax[1].plot(
    range(start_hour, end_hour),
    (
        model.prob.get_val("battery.storage_electricity_discharge", units="MW")
        + model.prob.get_val("battery.storage_electricity_charge", units="MW")
    )[start_hour:end_hour],
    linestyle="-.",
    label="Battery Electricity Out (MW)",
)
ax[1].plot(
    range(start_hour, end_hour),
    demand_profile[start_hour:end_hour],
    linestyle="--",
    label="Electrical Demand (MW)",
)
ax[1].set_ylim([-7e2, 7e2])
ax[1].set_ylabel("Electricity Hourly (MW)")
ax[1].set_xlabel("Timestep (hr)")

plt.legend(ncol=2, frameon=False)
plt.tight_layout()
plt.savefig("plot.png", dpi=300)
