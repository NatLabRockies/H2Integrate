"""
Ocean Alkalinity Enhancement (OAE) powered by wind, with two cost modeling approaches.
======================================================================================

- `offshore_plant_oae.yaml`: offshore wind and a battery power the OAE system, which uses
  `OAECostModel` and is included in a ProFAST levelized cost of CO2 calculation.
- `offshore_plant_oae_financials.yaml`: a smaller wind plant in Puget Sound powers the OAE system,
  which uses `OAECostAndFinancialModel` to estimate the carbon credit value needed for viability.
"""

from h2integrate import EXAMPLE_DIR, H2IntegrateModel


##################################
# OAE with the OAE cost model and ProFAST finance
example_path = EXAMPLE_DIR / "09_co2/ocean_alkalinity_enhancement"
h2i_model = H2IntegrateModel("offshore_plant_oae.yaml")

# Run the model
h2i_model.run()

# Post-process the results
h2i_model.post_process()

##################################
# OAE with the OAE cost and financial model
h2i_financials = H2IntegrateModel("offshore_plant_oae_financials.yaml")

h2i_financials.run()

h2i_financials.post_process()
