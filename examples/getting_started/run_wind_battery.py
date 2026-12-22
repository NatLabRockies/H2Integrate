"""
Wind & Battery Dispatch Optimization
====================================

Wind plant with battery storage and a demand open loop controller.

Longer Description.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "battery", "storage", "combiner", "pysam", "pyomo", "dispatch", "demand"]  # noqa: E501
# sphinx_gallery_end_ignore

import matplotlib.pyplot as plt

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


with temp_chdir(EXAMPLE_DIR / "getting_started/simple_dispatch"):
    h2i = H2IntegrateModel("wind_battery_dispatch.yaml")
    h2i.run()

# %%
# Plot the Results
# ----------------

# Battery dispatch plotting
model = h2i
fig, ax = plt.subplots(2, 1, sharex=True)

start_hour = 0
end_hour = 200
demand_profile = model.prob.get_val("battery.electricity_set_point", units="MW")

ax[0].plot(
    range(start_hour, end_hour),
    model.prob.get_val("battery.SOC", units="percent")[start_hour:end_hour],
    label="SOC",
    linewidth=2,
)
ax[0].set_ylabel("SOC (%)")
ax[0].set_ylim([0, 110])

ax[1].plot(
    range(start_hour, end_hour),
    model.prob.get_val("battery.electricity_in", units="MW")[start_hour:end_hour],
    linestyle="-",
    label="Electricity In (MW)",
    linewidth=2,
)
ax[1].plot(
    range(start_hour, end_hour),
    model.prob.get_val("electrical_load_demand.unused_electricity_out", units="MW")[
        start_hour:end_hour
    ],
    linestyle=":",
    label="Unused Electricity commodity (MW)",
    linewidth=2,
)
ax[1].plot(
    range(start_hour, end_hour),
    model.prob.get_val("electrical_load_demand.unmet_electricity_demand_out", units="MW")[
        start_hour:end_hour
    ],
    linestyle=":",
    label="Electricity Unmet Demand (MW)",
    linewidth=2,
)
ax[1].plot(
    range(start_hour, end_hour),
    model.prob.get_val("battery.electricity_out", units="MW")[start_hour:end_hour],
    linestyle="-",
    label="Electricity Out (MW)",
    linewidth=2,
)
ax[1].plot(
    range(start_hour, end_hour),
    demand_profile[start_hour:end_hour],
    linestyle="--",
    label="Electricity Demand (MW)",
    linewidth=2,
)
ax[1].set_ylabel("Electricity Hourly (MW)")
ax[1].set_xlabel("Timestep (hr)")

plt.legend(ncol=2, frameon=False)
plt.tight_layout()
plt.show()
