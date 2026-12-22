import pytest

from h2integrate import H2IntegrateModel


@pytest.mark.examples
@pytest.mark.parametrize("data_folder,resource_data_folder", [("smr", None)])
def test_smr_methanol_example(subtests, temp_copy_of_data):
    data_folder = temp_copy_of_data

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
def test_co2h_methanol_example(subtests, temp_copy_of_data):
    data_folder = temp_copy_of_data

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
def test_doc_methanol_example(subtests, temp_copy_of_data):
    data_folder = temp_copy_of_data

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
