import numpy as np
import pytest

from h2integrate import H2IntegrateModel


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("smr", None)])
def test_smr_methanol_example(subtests, temp_copy_of_integration_data):
    data_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(data_folder / "smr_methanol.yaml")

    # Run the model
    model.run()

    model.post_process()

    # Check levelized cost of methanol (LCOM)
    with subtests.test("Check SMR LCOM"):
        assert (
            pytest.approx(model.prob.get_val("methanol.LCOM", units="USD/kg"), rel=1e-6)
            == 0.22116813
        )


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("co2_hydrogenation", None)])
def test_co2h_methanol_example(subtests, temp_copy_of_integration_data):
    data_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(data_folder / "co2h_methanol.yaml")

    # Run the model
    model.run()

    model.post_process()

    # Below is used as an integration test for the combiner
    with subtests.test("combiner rated production"):
        combined_rated_input = model.prob.get_val(
            "wind.rated_electricity_production", units="MW"
        ) + model.prob.get_val("solar.rated_electricity_production", units="MW")
        assert (
            pytest.approx(
                model.prob.get_val("combiner.rated_electricity_production", units="MW"), rel=1e-6
            )
            == combined_rated_input
        )
    with subtests.test("combiner weighted CF"):
        wind_weighted_cf = model.prob.get_val(
            "wind.rated_electricity_production", units="MW"
        ) * model.prob.get_val("wind.capacity_factor", units="unitless")
        solar_weighted_cf = model.prob.get_val(
            "solar.rated_electricity_production", units="MW"
        ) * model.prob.get_val("solar.capacity_factor", units="unitless")
        combined_cf = (wind_weighted_cf + solar_weighted_cf) / combined_rated_input
        assert (
            pytest.approx(
                model.prob.get_val("combiner.capacity_factor", units="unitless"),
                rel=1e-6,
            )
            == combined_cf
        )

    # Check levelized cost of methanol (LCOM)
    with subtests.test("Check CO2 Hydrogenation LCOM"):
        assert (
            pytest.approx(model.prob.get_val("methanol.LCOM", units="USD/kg")[0], rel=1e-6)
            == 1.728987041
        )


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("co2_hydrogenation_doc", None)])
def test_doc_methanol_example(subtests, temp_copy_of_integration_data):
    data_folder = temp_copy_of_integration_data

    # Create a H2Integrate model
    model = H2IntegrateModel(data_folder / "co2h_methanol_doc.yaml")

    # Run the model
    model.run()

    model.post_process()

    # Check levelized cost of methanol (LCOM)
    with subtests.test("Check CO2 Hydrogenation LCOM"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_default.LCOM", units="USD/kg")[0],
                rel=1e-4,
            )
            == 2.4863761983183603
        )


# docs fencepost start: DO NOT REMOVE
@pytest.mark.examples
@pytest.mark.parametrize(
    "example_folder,resource_example_folder", [("hybrid_to_steel/mn_hydrogen_and_steel", None)]
)
def test_steel_example(subtests, temp_copy_of_example):
    example_folder = temp_copy_of_example

    # Create a H2Integrate model
    model = H2IntegrateModel(example_folder / "onshore_steel_mn.yaml")
    # docs fencepost end: DO NOT REMOVE
    # Run the model
    model.run()

    model.post_process()
    # Subtests for checking specific values
    with subtests.test("Battery uses the configured set-point"):
        assert model.prob.get_val("battery.electricity_set_point", units="MW") == pytest.approx(
            np.full(8760, 720.0)
        )

    with subtests.test("Check total electricity produced"):
        assert (
            pytest.approx(
                model.prob.get_val("combiner.electricity_out", units="MW").sum(),
                rel=1e-3,
            )
            == 5751758.8188888505
        )

    with subtests.test("Check total adjusted CapEx (electricity)"):
        assert (
            pytest.approx(
                model.prob.get_val(
                    "finance_subgroup_electricity.total_capex_adjusted", units="USD"
                )[0],
                rel=1e-3,
            )
            == 4314364438.840067
        )
    with subtests.test("Check total adjusted OpEx (electricity)"):
        assert (
            pytest.approx(
                model.prob.get_val(
                    "finance_subgroup_electricity.total_opex_adjusted", units="USD/year"
                )[0],
                rel=1e-3,
            )
            == 75831805.27785796
        )

    with subtests.test("Check LCOE"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_electricity.LCOE", units="USD/(MW*h)")[0],
                rel=1e-3,
            )
            == 93.1813363926128
        )

    with subtests.test("Check H2 Storage capacity"):
        assert (
            pytest.approx(model.prob.get_val("h2_storage.storage_capacity", units="kg"), rel=1e-3)
            == 2277716.528289855
        )

    with subtests.test("Check LCOH"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_hydrogen.LCOH_delivered", units="USD/kg")[0],
                rel=1e-3,
            )
            == 8.224505016949733
        )

    with subtests.test("Check LCOS"):
        assert (
            pytest.approx(model.prob.get_val("steel.LCOS", units="USD/t")[0], rel=1e-3)
            == 1263.561367176459
        )

    with subtests.test("Check total adjusted CapEx"):
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_hydrogen.total_capex_adjusted", units="USD")[
                    0
                ],
                rel=1e-3,
            )
            == 5117176607.057962
        )

    with subtests.test("Check total adjusted OpEx"):
        assert (
            pytest.approx(
                model.prob.get_val(
                    "finance_subgroup_hydrogen.total_opex_adjusted", units="USD/year"
                )[0],
                rel=1e-3,
            )
            == 97500209.68817
        )

    with subtests.test("Check steel CapEx"):
        assert (
            pytest.approx(model.prob.get_val("steel.CapEx", units="USD"), rel=1e-3) == 5.78060014e08
        )

    with subtests.test("Check steel OpEx"):
        assert (
            pytest.approx(model.prob.get_val("steel.OpEx", units="USD/year"), rel=1e-3)
            == 1.0129052e08
        )


# docs fencepost end: DO NOT REMOVE
