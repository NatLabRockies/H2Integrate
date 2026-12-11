from pathlib import Path

import pytest

from h2integrate import H2IntegrateModel
from h2integrate.tools.run_cases import modify_tech_config, load_tech_config_cases


@pytest.mark.regression
@pytest.mark.parametrize(
    "example_folder,resource_example_folder",
    [("hybrid_to_steel/data/wind_solar_electrolyzer", None)],
)
def test_tech_config_modifier(subtests, temp_copy_of_example):
    """Test cases for modifying and running tech_config from csv.
    Using 15 example as test case
    """

    # Make an H2I model from the 15 example
    example_yaml = "wind_solar_electrolyzer.yaml"
    model = H2IntegrateModel(example_yaml)

    # Modify using csv
    case_file = Path(__file__).resolve().parent / "test_inputs.csv"
    cases = load_tech_config_cases(case_file)
    with subtests.test("float"):
        case = cases["Float Test"]
        model = modify_tech_config(model, case)
        model.run()
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_hydrogen.LCOH", units="USD/kg")[0], rel=1e-3
            )
            == 5.147344701040896
        )
    with subtests.test("bool"):
        case = cases["Bool Test"]
        model = modify_tech_config(model, case)
        model.run()
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_hydrogen.LCOH", units="USD/kg")[0], rel=1e-3
            )
            == 5.05383210080611
        )
    with subtests.test("int"):
        case = cases["Int Test"]
        model = modify_tech_config(model, case)
        model.run()
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_hydrogen.LCOH", units="USD/kg")[0], rel=1e-3
            )
            == 5.26983835476
        )
    with subtests.test("str"):
        case = cases["Str Test"]
        model = modify_tech_config(model, case)
        model.run()
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_hydrogen.LCOH", units="USD/kg")[0], rel=1e-3
            )
            == 5.053832100806
        )
    with subtests.test("int repeat without run setup modify_tech_config"):
        case = cases["Int Test"]
        model = modify_tech_config(model, case, run_setup=False)
        model.run()
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_hydrogen.LCOH", units="USD/kg")[0], rel=1e-3
            )
            == 5.053832100806  # should still "str" test value
        )
    with subtests.test("int repeat with run setup outside modify_tech_config"):
        case = cases["Int Test"]
        model = modify_tech_config(model, case, run_setup=False)
        model.setup()
        model.run()
        assert (
            pytest.approx(
                model.prob.get_val("finance_subgroup_hydrogen.LCOH", units="USD/kg")[0], rel=1e-3
            )
            == 5.26983835476  # should still "int" test value
        )
