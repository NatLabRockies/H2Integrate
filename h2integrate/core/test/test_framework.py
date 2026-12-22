import shutil
from pathlib import Path
from unittest.mock import patch

import yaml
import numpy as np
import pytest
import openmdao.api as om
from openmdao.utils.om_warnings import UnitsWarning, PromotionWarning

import h2integrate.postprocess.reporting as reporting_module
import h2integrate.core.h2integrate_model as h2i_model_module
from h2integrate import (
    ROOT_DIR,
    EXAMPLE_DIR,
    H2IntegrateModel,
    load_yaml,
    load_tech_yaml,
    load_plant_yaml,
    load_driver_yaml,
)
from h2integrate.core.model_checks import (
    check_model_time_step,
    check_model_is_steppable,
    check_time_marching_config,
    check_model_control_classifier,
)
from h2integrate.core.model_baseclass import PerformanceModelBaseClass
from h2integrate.core.connection_utils import (
    create_technology_graph,
    check_dispatch_connections,
    validate_technology_interconnections,
)
from h2integrate.feedstocks.feedstocks import FeedstockPerformanceModel
from h2integrate.postprocess.reporting import create_xdsm


@pytest.mark.integration
@pytest.mark.parametrize("example_folder,resource_example_folder", [("01_onshore_steel_mn", None)])
def test_missing_tech_interconnections(subtests, temp_copy_of_example):
    example_folder = temp_copy_of_example
    plant_config = load_plant_yaml(example_folder / "plant_config.yaml")
    driver_config = load_driver_yaml(example_folder / "driver_config.yaml")
    tech_config = load_tech_yaml(example_folder / "tech_config.yaml")
    # remove technology interconnections
    plant_config.pop("technology_interconnections")
    top_level_config = {
        "plant_config": plant_config,
        "technology_config": tech_config,
        "driver_config": driver_config,
    }

    expected_error_start = (
        "9 technologies have been defined in the technology config but are not connected"
    )

    with subtests.test("Commodity not input to destination"):
        with pytest.raises(ValueError) as excinfo:
            H2IntegrateModel(top_level_config)
        err = str(excinfo.value)
        assert expected_error_start in err


@pytest.mark.integration
@pytest.mark.parametrize("example_folder,resource_example_folder", [("01_onshore_steel_mn", None)])
def test_combiner_naming_dependency(temp_copy_of_example):
    example_folder = temp_copy_of_example
    plant_config = load_plant_yaml(example_folder / "plant_config.yaml")
    driver_config = load_driver_yaml(example_folder / "driver_config.yaml")
    tech_config = load_tech_yaml(example_folder / "tech_config.yaml")
    combiner_tech_names = [
        k
        for k, v in tech_config["technologies"].items()
        if v.get("performance_model", {}).get("model") == "GenericCombinerPerformanceModel"
    ]
    assert combiner_tech_names
    combiner_tech_renames = {k: k.replace("combiner", "unnamed") for k in combiner_tech_names}

    # rename combiners in technology_interconnections
    new_tech_connections = []
    for tech_connection in plant_config["technology_interconnections"]:
        if len(tech_connection) == 4:
            source, dest, cmod, transport = tech_connection
            if source in combiner_tech_names:
                source = combiner_tech_renames[source]
            if dest in combiner_tech_renames:
                dest = combiner_tech_renames[dest]
            new_connection = [source, dest, cmod, transport]
            new_tech_connections.append(new_connection)
        else:
            new_tech_connections.append(tech_connection)
    plant_config["technology_interconnections"] = new_tech_connections
    # rename combiners in tech_to_dispatch_connections
    for i, dispatch_connection in enumerate(plant_config["tech_to_dispatch_connections"]):
        if dispatch_connection[0] in combiner_tech_names:
            plant_config["tech_to_dispatch_connections"][i] = [
                combiner_tech_renames[dispatch_connection[0]],
                dispatch_connection[1],
            ]

    # rename combiners in finance_subgroups
    for subgroup_name, subgroup_params in plant_config["finance_parameters"][
        "finance_subgroups"
    ].items():
        if subgroup_params["commodity_stream"] in combiner_tech_names:
            plant_config["finance_parameters"]["finance_subgroups"][subgroup_name][
                "commodity_stream"
            ] = combiner_tech_renames[subgroup_params["commodity_stream"]]

    # update tech config
    new_tech_config = {v: tech_config["technologies"][k] for k, v in combiner_tech_renames.items()}
    new_tech_config |= {
        k: v for k, v in tech_config["technologies"].items() if k not in combiner_tech_names
    }

    top_level_config = {
        "plant_config": plant_config,
        "technology_config": {"technologies": new_tech_config},
        "driver_config": driver_config,
    }

    h2i = H2IntegrateModel(top_level_config)
    h2i.setup()
    h2i.run()
    for original, renamed in combiner_tech_renames.items():
        inputs = tech_config["technologies"][original]["model_inputs"]
        commodity = (
            inputs.get("performance_parameters", {}) | inputs.get("shared_parameters", {})
        )["commodity"]
        assert np.any(h2i.prob.get_val(f"{renamed}.{commodity}_out") > 0)


@pytest.mark.integration
@pytest.mark.parametrize(
    "example_folder,resource_example_folder", [("17_splitter_wind_doc_h2", None)]
)
def test_use_commodity_stream_timeseries_finances_error(subtests, temp_copy_of_example):
    example_folder = temp_copy_of_example
    plant_config = load_plant_yaml(example_folder / "plant_config.yaml")
    driver_config = load_driver_yaml(example_folder / "driver_config.yaml")
    tech_config = load_tech_yaml(example_folder / "tech_config.yaml")

    # Remove commodity_stream_output from finace subgroup
    plant_config["finance_parameters"]["finance_subgroups"]["electricity_doc"].pop(
        "commodity_stream_output"
    )
    top_level_config = {
        "plant_config": plant_config,
        "technology_config": tech_config,
        "driver_config": driver_config,
    }

    with pytest.raises(ValueError) as excinfo:
        H2IntegrateModel(top_level_config)
    err = str(excinfo.value)
    with subtests.test("Commodity stream name is missing error message parts"):
        assert "`commodity_stream_output` is a required input" in err
        assert "`use_commodity_stream_timeseries` is True" in err
        assert "finance subgroup `electricity_doc`" in err


@pytest.mark.integration
@pytest.mark.parametrize("example_folder,resource_example_folder", [("01_onshore_steel_mn", None)])
def test_check_tech_interconnections(subtests, temp_copy_of_example):
    example_folder = temp_copy_of_example
    plant_config = load_plant_yaml(example_folder / "plant_config.yaml")
    driver_config = load_driver_yaml(example_folder / "driver_config.yaml")
    tech_config = load_tech_yaml(example_folder / "tech_config.yaml")
    tech_interconnections = plant_config["technology_interconnections"].copy()
    idx_electrolyzer_connect = [
        i
        for i, connection in enumerate(tech_interconnections)
        if connection[0] == "electrolyzer" and len(connection) == 4
    ]
    idx_electrolyzer_to_combiner = [
        i for i in idx_electrolyzer_connect if tech_interconnections[i][1] == "h2_combiner"
    ]
    # update so that trying to connect oxygen out of electrolyzer to h2_combiner
    # should get error because h2_combiner doesn't have an input for oxygen
    tech_interconnections[idx_electrolyzer_to_combiner[0]] = [
        "electrolyzer",
        "h2_combiner",
        "oxygen",
        "pipe",
    ]
    plant_config["technology_interconnections"] = tech_interconnections
    top_level_config = {
        "plant_config": plant_config,
        "technology_config": tech_config,
        "driver_config": driver_config,
    }
    h2i = H2IntegrateModel(top_level_config)

    with subtests.test("Commodity not input to destination"):
        with pytest.raises(ValueError) as excinfo:
            h2i.setup()
        err = str(excinfo.value)
        assert "do not accept their specified input commodity" in err
        assert "`h2_combiner` <- `oxygen`" in err
        assert "Update `technology_interconnections`" in err

    # Fix the plant config from the previous test
    tech_interconnections[idx_electrolyzer_to_combiner[0]] = [
        "electrolyzer",
        "h2_combiner",
        "hydrogen",
        "pipe",
    ]
    idx_h2_storage_connect = [
        i
        for i, connection in enumerate(tech_interconnections)
        if connection[0] == "h2_storage" and len(connection) == 4
    ]
    # Update so that steel (which has no existing L4 connections and does not output
    # hydrogen) is connected to h2_combiner. This tests that _check_tech_connections
    # raises a commodity error without triggering the storage topology check that
    # would fire if we used battery (a storage tech that already has an out-stream).
    tech_interconnections[idx_h2_storage_connect[0]] = [
        "steel",
        "h2_combiner",
        "hydrogen",
        "pipe",
    ]
    plant_config["technology_interconnections"] = tech_interconnections
    top_level_config = {
        "plant_config": plant_config,
        "technology_config": tech_config,
        "driver_config": driver_config,
    }
    h2i = H2IntegrateModel(top_level_config)

    with subtests.test("Commodity not output from source"):
        with pytest.raises(ValueError) as excinfo:
            h2i.setup()
        err = str(excinfo.value)
        assert "do not output their specified commodity" in err
        assert "`steel` -> `hydrogen`" in err
        assert "Update `technology_interconnections`" in err


@pytest.mark.integration
@pytest.mark.parametrize("example_folder,resource_example_folder", [("01_onshore_steel_mn", None)])
def test_validate_technology_interconnections(subtests, temp_copy_of_example):
    example_folder = temp_copy_of_example
    plant_config = load_plant_yaml(example_folder / "plant_config.yaml")
    driver_config = load_driver_yaml(example_folder / "driver_config.yaml")
    tech_config = load_tech_yaml(example_folder / "tech_config.yaml")
    base_interconnections = plant_config["technology_interconnections"].copy()

    def _make_model(interconnections):
        cfg = {
            "plant_config": {**plant_config, "technology_interconnections": interconnections},
            "technology_config": tech_config,
            "driver_config": driver_config,
        }
        return H2IntegrateModel(cfg)

    # --- Check 1: discouraged length-3 [commodity_out, commodity_in] connection ---
    with subtests.test("length-3 _out/_in pair raises error"):
        bad_connections = [
            *base_interconnections,
            ["electrolyzer", "steel", ["hydrogen_out", "hydrogen_in"]],
        ]
        h2i = _make_model(bad_connections)
        with pytest.raises(ValueError) as excinfo:
            h2i.setup()
        err = str(excinfo.value)
        assert "Use a length-4 connection instead" in err
        assert "hydrogen" in err

    # --- Check 2a: storage tech with 0 inputs raises error ---
    with subtests.test("storage tech with no inputs raises error"):
        # Remove the connection that feeds h2_storage
        no_input_connections = [
            c
            for c in base_interconnections
            if not (c[0] == "electrolyzer" and c[1] == "h2_storage")
        ]
        h2i = _make_model(no_input_connections)
        with pytest.raises(ValueError) as excinfo:
            h2i.setup()
        err = str(excinfo.value)
        assert "h2_storage" in err
        assert "has no input connections in" in err
    with subtests.test("storage tech with 2 outputs raises error"):
        extra_out_connections = [
            *base_interconnections,
            ["h2_storage", "steel", "hydrogen", "pipe"],
        ]
        h2i = _make_model(extra_out_connections)
        with pytest.raises(ValueError) as excinfo:
            h2i.setup()
        err = str(excinfo.value)
        assert "h2_storage" in err
        assert "but should have at most 1." in err

    # --- Check 2c: upstream of storage with >2 outputs raises error ---
    with subtests.test("upstream tech of storage with >2 outputs raises error"):
        extra_upstream_connections = [
            *base_interconnections,
            ["electrolyzer", "steel", "hydrogen", "pipe"],
        ]
        h2i = _make_model(extra_upstream_connections)
        with pytest.raises(ValueError) as excinfo:
            h2i.setup()
        err = str(excinfo.value)
        assert "electrolyzer" in err
        assert "feeds storage technology" in err
        assert "at most 2 output streams" in err
    with subtests.test("technology with 2 outputs (no storage) raises error"):
        # Add a second output from wind (which is not a splitter and not upstream of storage)
        extra_wind_connections = [
            *base_interconnections,
            ["wind", "h2_combiner", "electricity", "cable"],
        ]
        h2i = _make_model(extra_wind_connections)
        with pytest.raises(ValueError) as excinfo:
            h2i.setup()
        err = str(excinfo.value)
        assert "wind" in err
        assert "Consider using a splitter component." in err
    with subtests.test("technology with 2 inputs raises error"):
        # Use h2_combiner as the second source so that the source itself (being a combiner)
        # is excluded from check #3, allowing the per-commodity source check to fire on
        # electrolyzer (which already receives electricity from elec_combiner).
        extra_input_connections = [
            *base_interconnections,
            ["h2_combiner", "electrolyzer", "electricity", "cable"],
        ]
        h2i = _make_model(extra_input_connections)
        with pytest.raises(ValueError) as excinfo:
            h2i.setup()
        err = str(excinfo.value)
        assert "electrolyzer" in err
        assert "Consider using a combiner component." in err


# ---------------------------------------------------------------------------
# Lightweight unit tests for _validate_technology_interconnections
#
# These tests bypass OpenMDAO setup entirely by constructing a minimal fake
# model object that only carries the three attributes that the validator
# reads: ``plant_config``, ``technology_graph``, and
# ``tech_control_classifiers``.  This allows complex multi-commodity
# topologies to be exercised without needing real H2I component classes.
# ---------------------------------------------------------------------------

import types


def _make_fake_model(interconnections, classifiers):
    """Build a minimal stub for testing _validate_technology_interconnections.

    Args:
        interconnections: list of technology interconnection entries (same
            format as ``plant_config["technology_interconnections"]``).
        classifiers: dict mapping tech name to its ``_control_classifier``
            string (e.g. ``{"battery": "storage", "combiner": "combiner"}``).

    Returns:
        types.SimpleNamespace: object with ``plant_config``,
            ``technology_graph``, and ``tech_control_classifiers`` set.
    """
    fake = types.SimpleNamespace()
    fake.plant_config = {"technology_interconnections": interconnections}
    fake.technology_graph = create_technology_graph(interconnections)
    fake.tech_control_classifiers = classifiers
    return fake


def _run_interconnection_validation(fake):
    validate_technology_interconnections(
        fake.plant_config["technology_interconnections"],
        fake.technology_graph,
        fake.tech_control_classifiers,
    )


@pytest.mark.unit
def test_validate_interconnections_multi_commodity_storage(subtests):
    """Storage tech with two different-commodity inputs should be allowed.

    Models a future storage that accepts both electricity (for charging) and
    hydrogen (as the stored commodity) from two separate upstream technologies.
    Each commodity has exactly one source, so no error should be raised.
    """
    interconnections = [
        ["source_elec", "storage", "electricity", "cable"],
        ["source_h2", "storage", "hydrogen", "pipe"],
        ["storage", "h2_combiner", "hydrogen", "pipe"],
    ]
    classifiers = {
        "storage": "storage",
        "h2_combiner": "combiner",
    }
    fake = _make_fake_model(interconnections, classifiers)

    with subtests.test("two-commodity storage passes validation"):
        _run_interconnection_validation(fake)  # must not raise

    # Same commodity (hydrogen) from two different sources into storage must fail.
    bad_interconnections = [
        ["source_h2_a", "storage", "hydrogen", "pipe"],
        ["source_h2_b", "storage", "hydrogen", "pipe"],
    ]
    bad = _make_fake_model(bad_interconnections, {"storage": "storage"})

    with subtests.test("duplicate hydrogen sources into storage raises error"):
        with pytest.raises(ValueError) as excinfo:
            _run_interconnection_validation(bad)
        err = str(excinfo.value)
        assert "storage" in err
        assert "but should receive it from at most 1." in err


@pytest.mark.unit
def test_validate_interconnections_multi_in_multi_out_converter(subtests):
    """Converter with two different input commodities and two different output
    commodities should pass validation.

    Models an ammonia-synloop-style converter that consumes hydrogen and
    nitrogen and produces both ammonia and a purge-gas stream.  Each commodity
    flows from/to exactly one technology, so no topology error should occur.
    """
    interconnections = [
        ["h2_source", "converter", "hydrogen", "pipe"],
        ["n2_source", "converter", "nitrogen", "pipe"],
        ["converter", "ammonia_dest", "ammonia", "pipe"],
        ["converter", "purge_dest", "purge_gas", "pipe"],
    ]
    classifiers = {"converter": "dispatchable"}
    fake = _make_fake_model(interconnections, classifiers)

    with subtests.test("two-in two-out converter passes validation"):
        _run_interconnection_validation(fake)  # must not raise

    # Same commodity to two destinations without a splitter must fail.
    bad_interconnections = [
        ["h2_source", "converter", "hydrogen", "pipe"],
        ["n2_source", "converter", "nitrogen", "pipe"],
        ["converter", "dest_a", "ammonia", "pipe"],
        ["converter", "dest_b", "ammonia", "pipe"],  # ammonia goes to two places
    ]
    bad = _make_fake_model(bad_interconnections, {"converter": "dispatchable"})

    with subtests.test("same output commodity to two destinations raises error"):
        with pytest.raises(ValueError) as excinfo:
            _run_interconnection_validation(bad)
        err = str(excinfo.value)
        assert "converter" in err
        assert "Consider using a splitter component." in err

    # Same commodity from two sources into converter must also fail.
    bad_interconnections_in = [
        ["h2_source_a", "converter", "hydrogen", "pipe"],
        ["h2_source_b", "converter", "hydrogen", "pipe"],  # duplicate hydrogen source
        ["n2_source", "converter", "nitrogen", "pipe"],
        ["converter", "ammonia_dest", "ammonia", "pipe"],
    ]
    bad_in = _make_fake_model(bad_interconnections_in, {"converter": "dispatchable"})

    with subtests.test("same input commodity from two sources raises error"):
        with pytest.raises(ValueError) as excinfo:
            _run_interconnection_validation(bad_in)
        err = str(excinfo.value)
        assert "converter" in err
        assert "Consider using a combiner component." in err


@pytest.mark.unit
def test_validate_interconnections_splitter_combiner_exempt(subtests):
    """Splitter and combiner technologies are exempt from the per-commodity
    max-1 checks because by design they fan out or merge streams.

    A splitter sending the same commodity to multiple destinations, and a
    combiner receiving the same commodity from multiple sources, must both
    pass without error.
    """
    interconnections = [
        # splitter fans one hydrogen stream out to two consumers
        ["h2_source", "h2_splitter", "hydrogen", "pipe"],
        ["h2_splitter", "consumer_a", "hydrogen", "pipe"],
        ["h2_splitter", "consumer_b", "hydrogen", "pipe"],
        # combiner merges two electricity sources into one
        ["wind", "elec_combiner", "electricity", "cable"],
        ["solar", "elec_combiner", "electricity", "cable"],
        ["elec_combiner", "electrolyzer", "electricity", "cable"],
    ]
    classifiers = {
        "h2_splitter": "splitter",
        "elec_combiner": "combiner",
        "consumer_a": "dispatchable",
        "consumer_b": "dispatchable",
        "electrolyzer": "dispatchable",
    }
    fake = _make_fake_model(interconnections, classifiers)

    with subtests.test("splitter and combiner exempt from max-1 checks"):
        _run_interconnection_validation(fake)  # must not raise


@pytest.mark.unit
def test_validate_interconnections_storage_no_inputs_raises(subtests):
    """Storage technology with no L4 inputs must raise a clear error."""
    # Only an output connection; no input to storage
    interconnections = [
        ["storage", "combiner", "hydrogen", "pipe"],
    ]
    classifiers = {"storage": "storage", "combiner": "combiner"}
    fake = _make_fake_model(interconnections, classifiers)

    with subtests.test("storage with no inputs raises error"):
        with pytest.raises(ValueError) as excinfo:
            _run_interconnection_validation(fake)
        err = str(excinfo.value)
        assert "storage" in err
        assert "has no input connections in" in err


@pytest.mark.unit
def test_validate_interconnections_length3_commodity_pair_raises(subtests):
    """A length-3 connection whose parameter list matches [X_out, X_in] must
    raise an error directing the user to use the length-4 format."""
    interconnections = [
        ["wind", "electrolyzer", ["electricity_out", "electricity_in"]],
    ]
    classifiers = {"electrolyzer": "dispatchable"}
    fake = _make_fake_model(interconnections, classifiers)

    with subtests.test("length-3 _out/_in pair raises error"):
        with pytest.raises(ValueError) as excinfo:
            _run_interconnection_validation(fake)
        err = str(excinfo.value)
        assert "electricity" in err
        assert "Use a length-4 connection instead" in err


@pytest.mark.unit
def test_validate_interconnections_length3_commodity_pair_with_slices_raises(subtests):
    """A length-3 [X_out[...], X_in[...]] parameter pair must raise the
    same guidance to use a length-4 commodity connection."""
    interconnections = [
        ["wind", "electrolyzer", ["electricity_out[0:4]", "electricity_in[0:4]"]],
    ]
    classifiers = {"electrolyzer": "dispatchable"}
    fake = _make_fake_model(interconnections, classifiers)

    with subtests.test("length-3 _out/_in pair with slices raises error"):
        with pytest.raises(ValueError) as excinfo:
            _run_interconnection_validation(fake)
        err = str(excinfo.value)
        assert "electricity" in err
        assert "Use a length-4 connection instead" in err


@pytest.mark.unit
def test_validate_interconnections_demand_component_not_counted_as_destination(subtests):
    """A source sending a commodity to both a real consumer and a demand-classified
    reporting component must pass validation.

    Demand components are observers/sinks that report on a commodity stream
    but do not consume it in a topology sense. They should not count against
    the source's per-commodity output-destination limit, allowing a pattern like:

        wind -> electricity -> electrolyzer   (real consumer)
        wind -> electricity -> demand_reporter (reporting only)

    The two-real-consumer case (no demand component involved) must still fail.
    """
    interconnections_valid = [
        ["wind", "electrolyzer", "electricity", "cable"],
        ["wind", "demand_reporter", "electricity", "cable"],
    ]
    classifiers_valid = {
        "wind": "flexible",
        "electrolyzer": "dispatchable",
        "demand_reporter": "demand",
    }
    fake_valid = _make_fake_model(interconnections_valid, classifiers_valid)

    with subtests.test("source to real consumer + demand reporter passes validation"):
        _run_interconnection_validation(fake_valid)  # must not raise

    # Demand can pass UNUSED commodity to storage while the source also serves a
    # real consumer directly. This should be allowed and mirrors the pattern:
    # [demand_comp, battery, [unused_electricity_out, electricity_in]]
    interconnections_storage_passthrough = [
        ["wind", "electrolyzer", "electricity", "cable"],
        ["wind", "demand_reporter", "electricity", "cable"],
        ["grid", "battery", "electricity", "cable"],
        ["demand_reporter", "battery", ["unused_electricity_out", "electricity_in"]],
    ]
    classifiers_storage_passthrough = {
        "wind": "flexible",
        "grid": "dispatchable",
        "electrolyzer": "dispatchable",
        "demand_reporter": "demand",
        "battery": "storage",
    }
    fake_storage_passthrough = _make_fake_model(
        interconnections_storage_passthrough, classifiers_storage_passthrough
    )

    with subtests.test("source direct consumer plus demand unused_out->storage passes"):
        _run_interconnection_validation(fake_storage_passthrough)

    # Two real (non-demand) consumers of the same commodity from one source must still fail.
    interconnections_bad = [
        ["wind", "electrolyzer", "electricity", "cable"],
        ["wind", "grid", "electricity", "cable"],
    ]
    classifiers_bad = {
        "wind": "flexible",
        "electrolyzer": "dispatchable",
        "grid": "dispatchable",
    }
    fake_bad = _make_fake_model(interconnections_bad, classifiers_bad)

    with subtests.test("source to two real consumers still raises error"):
        with pytest.raises(ValueError) as excinfo:
            _run_interconnection_validation(fake_bad)
        err = str(excinfo.value)
        assert "wind" in err
        assert "Consider using a splitter component." in err

    # Sending to a demand component that re-emits to a real consumer is valid on its
    # own; wind routes all electricity through the demand component to grid_sell.
    interconnections_demand_passthrough = [
        ["wind", "demand_comp", "electricity", "cable"],
        ["demand_comp", "grid_sell", "electricity", "cable"],
    ]
    classifiers_demand_passthrough = {
        "wind": "flexible",
        "demand_comp": "demand",
        "grid_sell": "dispatchable",
    }
    fake_passthrough = _make_fake_model(
        interconnections_demand_passthrough, classifiers_demand_passthrough
    )

    with subtests.test("demand component acting as pass-through to real consumer passes"):
        _run_interconnection_validation(fake_passthrough)  # must not raise

    # Double-counting: wind sends electricity to electrolyzer directly AND through a
    # demand component to grid_sell. The same electricity is counted in both paths.
    interconnections_double_count = [
        ["wind", "electrolyzer", "electricity", "cable"],
        ["wind", "demand_reporter", "electricity", "cable"],
        ["demand_reporter", "grid_sell", "electricity", "cable"],
    ]
    classifiers_double_count = {
        "wind": "flexible",
        "electrolyzer": "dispatchable",
        "demand_reporter": "demand",
        "grid_sell": "dispatchable",
    }
    fake_double_count = _make_fake_model(interconnections_double_count, classifiers_double_count)

    with subtests.test("source to direct real consumer AND outputting demand raises error"):
        with pytest.raises(ValueError) as excinfo:
            _run_interconnection_validation(fake_double_count)
        err = str(excinfo.value)
        assert "wind" in err
        assert "double-count" in err

    # Daisy-chain through two demand components then to a real consumer is valid as
    # long as wind does not also have a competing direct path to a real consumer.
    interconnections_daisy_valid = [
        ["wind", "demand_reporter", "electricity", "cable"],
        ["demand_reporter", "nested_demand", "electricity", "cable"],
        ["nested_demand", "grid_sell", "electricity", "cable"],
    ]
    classifiers_daisy_valid = {
        "wind": "flexible",
        "demand_reporter": "demand",
        "nested_demand": "demand",
        "grid_sell": "dispatchable",
    }
    fake_daisy_valid = _make_fake_model(interconnections_daisy_valid, classifiers_daisy_valid)

    with subtests.test("daisy-chained demand components as sole path to real consumer passes"):
        _run_interconnection_validation(fake_daisy_valid)  # must not raise

    # Same daisy-chain but wind also has a direct real consumer - should fail.
    interconnections_daisy_double = [
        ["wind", "electrolyzer", "electricity", "cable"],
        ["wind", "demand_reporter", "electricity", "cable"],
        ["demand_reporter", "nested_demand", "electricity", "cable"],
        ["nested_demand", "grid_sell", "electricity", "cable"],
    ]
    classifiers_daisy_double = {
        "wind": "flexible",
        "electrolyzer": "dispatchable",
        "demand_reporter": "demand",
        "nested_demand": "demand",
        "grid_sell": "dispatchable",
    }
    fake_daisy_double = _make_fake_model(interconnections_daisy_double, classifiers_daisy_double)

    with subtests.test("daisy-chained demand with competing direct path raises error"):
        with pytest.raises(ValueError) as excinfo:
            _run_interconnection_validation(fake_daisy_double)
        err = str(excinfo.value)
        assert "wind" in err
        assert "double-count" in err


@pytest.mark.unit
@pytest.mark.parametrize(
    "example_folder,resource_example_folder", [("07_run_of_river_plant", None)]
)
def test_custom_resource_model(subtests, temp_copy_of_example):
    example_folder = temp_copy_of_example

    from h2integrate.resource.river import RiverResource

    resource_model_fpath_parts = [ROOT_DIR, *RiverResource.__module__.split(".")[1:]]
    resource_model_fpath_parts[-1] = f"{resource_model_fpath_parts[-1]}.py"

    # Make folder to hold custom resource model
    custom_resource_model_dir = temp_copy_of_example / "user_defined_resource"
    custom_resource_model_fpath = custom_resource_model_dir / "river_resource_model.py"
    Path(custom_resource_model_dir).mkdir(exist_ok=True)

    # Copy RiverResource model to custom resource model folder
    h2i_resource_model_fpath = Path(*resource_model_fpath_parts)
    shutil.copy(h2i_resource_model_fpath, custom_resource_model_fpath)

    # Change the name of the copied RiverResource model
    new_text = custom_resource_model_fpath.read_text().replace(
        "RiverResource", "CustomRiverResource"
    )
    custom_resource_model_fpath.write_text(new_text, encoding="utf-8")

    plant_config = load_plant_yaml(example_folder / "plant_config.yaml")
    driver_config = load_driver_yaml(example_folder / "driver_config.yaml")
    tech_config = load_tech_yaml(example_folder / "tech_config.yaml")

    # modify the plant config to use a custom resource
    custom_resource_model_inputs = {
        "resource_model": "CustomRiverResource",
        "resource_model_location": str(custom_resource_model_fpath.absolute()),
        "resource_parameters": plant_config["sites"]["site"]["resources"]["river_resource"][
            "resource_parameters"
        ],
    }
    plant_config["sites"]["site"]["resources"].update(
        {"river_resource": custom_resource_model_inputs}
    )

    top_level_config = {
        "plant_config": plant_config,
        "technology_config": tech_config,
        "driver_config": driver_config,
    }
    h2i = H2IntegrateModel(top_level_config)
    h2i.setup()
    h2i.run()

    assert len(h2i.prob.get_val("site.river_resource.discharge")) == 8760


@pytest.mark.unit
def test_custom_model_name_clash(temp_dir, subtests):
    # Path to the original tech_config.yaml and high-level yaml in the example directory
    orig_tech_config = EXAMPLE_DIR / "01_onshore_steel_mn" / "tech_config.yaml"
    temp_tech_config = temp_dir / "temp_tech_config.yaml"
    orig_highlevel_yaml = EXAMPLE_DIR / "01_onshore_steel_mn" / "01_onshore_steel_mn.yaml"
    temp_highlevel_yaml = temp_dir / "temp_01_onshore_steel_mn.yaml"

    driver_config = load_driver_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "driver_config.yaml")
    plant_config = load_plant_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "plant_config.yaml")

    # Copy the original tech_config.yaml and high-level yaml to temp files
    shutil.copy(orig_tech_config, temp_tech_config)
    shutil.copy(orig_highlevel_yaml, temp_highlevel_yaml)

    # Load the tech_config YAML content
    tech_config_data = load_tech_yaml(temp_tech_config)

    tech_config_data["technologies"]["electrolyzer"]["cost_model"] = {
        "model": "BasicElectrolyzerCostModel",
        "model_location": "dummy_path",  # path doesn't matter; just that `model_location` exists
    }

    # Save the modified tech_config YAML back
    with temp_tech_config.open("w") as f:
        yaml.safe_dump(tech_config_data, f)

    # Load the high-level YAML content
    with temp_highlevel_yaml.open() as f:
        highlevel_data = yaml.safe_load(f)
        highlevel_data["driver_config"] = driver_config
        highlevel_data["plant_config"] = plant_config

    # Modify the high-level YAML to point to the temp tech_config file
    highlevel_data["technology_config"] = str(temp_tech_config)

    # Save the modified high-level YAML back
    with temp_highlevel_yaml.open("w") as f:
        yaml.safe_dump(highlevel_data, f)

    with subtests.test("custom model name should not match built-in model names"):
        # Assert that a ValueError is raised with the expected message when running the model
        error_msg = (
            r"Custom model or model_location specified for '"
            r"BasicElectrolyzerCostModel', but 'BasicElectrolyzerCostModel' is a built-in "
            r"H2Integrate model\. "
            r"Using built-in model instead is not allowed\. "
            r"If you want to use a custom model, please rename it in your configuration\."
        )
        with pytest.raises(ValueError, match=error_msg):
            H2IntegrateModel(temp_highlevel_yaml)


@pytest.mark.unit
def test_custom_financial_model_grouping(temp_dir, subtests):
    example_dir = EXAMPLE_DIR / "01_onshore_steel_mn"
    temp_tech_config = temp_dir / "temp_tech_config.yaml"
    temp_highlevel_yaml = temp_dir / "temp_01_onshore_steel_mn.yaml"

    shutil.copy(example_dir / "tech_config.yaml", temp_tech_config)
    shutil.copy(example_dir / "01_onshore_steel_mn.yaml", temp_highlevel_yaml)

    tech_config_data = load_tech_yaml(temp_tech_config)
    tech_config_data["technologies"]["steel"]["finance_model"]["group"] = "test_financial_group"
    tech_config_data["technologies"]["electrolyzer"].pop("financial_model", None)
    with temp_tech_config.open("w") as f:
        yaml.safe_dump(tech_config_data, f)

    with temp_highlevel_yaml.open() as f:
        highlevel_data = yaml.safe_load(f)
    highlevel_data["driver_config"] = load_driver_yaml(example_dir / "driver_config.yaml")
    highlevel_data["plant_config"] = load_plant_yaml(example_dir / "plant_config.yaml")
    highlevel_data["technology_config"] = str(temp_tech_config)
    with temp_highlevel_yaml.open("w") as f:
        yaml.safe_dump(highlevel_data, f)

    model = H2IntegrateModel(temp_highlevel_yaml)

    with subtests.test("steel finance subgroup uses its technology-specific finance model"):
        steel_subgroup = model.finance_subgroups["steel"]
        assert steel_subgroup["is_system_finance_model"] is False
        assert "steel" in steel_subgroup["tech_configs"]


# docs fencepost start: DO NOT REMOVE
@pytest.mark.unit
def test_unsupported_simulation_parameters(temp_dir):
    orig_plant_config = EXAMPLE_DIR / "01_onshore_steel_mn" / "plant_config.yaml"
    temp_plant_config_ntimesteps = temp_dir / "temp_plant_config_ntimesteps.yaml"
    temp_plant_config_dt = temp_dir / "temp_plant_config_dt.yaml"

    shutil.copy(orig_plant_config, temp_plant_config_ntimesteps)
    shutil.copy(orig_plant_config, temp_plant_config_dt)

    # Load the plant_config YAML content
    plant_config_data_ntimesteps = load_plant_yaml(temp_plant_config_ntimesteps)
    plant_config_data_dt = load_plant_yaml(temp_plant_config_dt)
    # docs fencepost end: DO NOT REMOVE

    # Modify the n_timesteps entry for the temp_plant_config_ntimesteps
    plant_config_data_ntimesteps["plant"]["simulation"]["n_timesteps"] = 8759
    # Modify the dt entry for the temp_plant_config_dt
    plant_config_data_dt["plant"]["simulation"]["dt"] = 3601

    # Save the modified plant_configs YAML back
    with temp_plant_config_ntimesteps.open("w") as f:
        yaml.safe_dump(plant_config_data_ntimesteps, f)
    with temp_plant_config_dt.open("w") as f:
        yaml.safe_dump(plant_config_data_dt, f)

    # check that error is thrown when loading config with invalid number of timesteps
    with pytest.raises(ValueError, match="greater than 1-year"):
        load_plant_yaml(plant_config_data_ntimesteps)


@pytest.mark.unit
def test_check_time_step_with_model_bounds_allows_supported_dt():
    class DummyModel:
        _time_step_bounds = (900, 3600)

    check_model_time_step("DummyModel", DummyModel, 1800)


@pytest.mark.unit
def test_check_time_step_with_model_bounds_raises_for_unsupported_dt():
    class DummyModel:
        _time_step_bounds = (
            900,
            3600,
        )  # (min, max) time step lengths (in seconds) compatible with this model

    with pytest.raises(
        ValueError,
        match=(
            r"Model DummyModel is compatible with time steps between "
            r"900 \(s\) and 3600 \(s\), but a time step of 7200 \(s\) was specified"
        ),
    ):
        check_model_time_step("DummyModel", DummyModel, 7200)


@pytest.mark.unit
def test_check_control_classifier_only_requires_classifier_for_slc():
    class UnclassifiedModel:
        pass

    check_model_control_classifier("UnclassifiedModel", UnclassifiedModel, False)

    with pytest.raises(ValueError, match="missing a control classifier"):
        check_model_control_classifier("UnclassifiedModel", UnclassifiedModel, True)


@pytest.mark.unit
def test_check_control_classifier_accepts_classified_model():
    class ClassifiedModel:
        _control_classifier = "dispatchable"

    check_model_control_classifier("ClassifiedModel", ClassifiedModel, True)


@pytest.mark.unit
def test_check_model_is_steppable(subtests):

    class TechControllerSteppable:
        _is_steppable = True

        def __str__(self):
            return "TechControllerSteppable"

    class TechControllerNonSteppable:
        def __str__(self):
            return "TechControllerNonSteppable"

    class PerformanceModelSteppable:
        _is_steppable = True

        def __str__(self):
            return "PerformanceModelSteppable"

    class PerformanceModelNonSteppable:
        def __str__(self):
            return "PerformanceModelNonSteppable"

    with subtests.test("Steppable classes"):
        check_model_is_steppable(
            control_strategies=[TechControllerSteppable()],
            performance_models=[PerformanceModelSteppable()],
        )

    with subtests.test("Nonsteppable classes"):
        with pytest.raises(AttributeError):
            check_model_is_steppable(
                control_strategies=[TechControllerNonSteppable()],
                performance_models=[PerformanceModelSteppable(), PerformanceModelNonSteppable()],
            )

    with subtests.test("Nonsteppable system-level controller"):
        with pytest.raises(AttributeError, match="System level controller"):
            check_model_is_steppable([], [], TechControllerNonSteppable())


@pytest.mark.unit
def test_check_time_marching_config(subtests):
    with subtests.test("Valid window size enables time-marching"):
        assert check_time_marching_config(8760, 24, False, False) is True

    with subtests.test("Window size equal to n_timesteps is a normal simulation"):
        assert check_time_marching_config(8760, 8760, True, True) is False

    with subtests.test("Non-positive window size"):
        with pytest.raises(ValueError, match=r"must be positive"):
            check_time_marching_config(8760, 0, False, False)

    with subtests.test("Window size greater than n_timesteps"):
        with pytest.raises(ValueError, match=r"cannot be greater than n_timesteps \(8760\)"):
            check_time_marching_config(8760, 9000, False, False)

    with subtests.test("Window size does not divide n_timesteps"):
        with pytest.raises(ValueError, match=r"divisible by n_timesteps_window \(7\)"):
            check_time_marching_config(8760, 7, False, False)


@pytest.mark.unit
def test_technology_connections(temp_dir):
    # Path to the original plant_config.yaml and high-level yaml in the example directory
    orig_plant_config = EXAMPLE_DIR / "01_onshore_steel_mn" / "plant_config.yaml"
    temp_plant_config = temp_dir / "temp_plant_config.yaml"
    orig_highlevel_yaml = EXAMPLE_DIR / "01_onshore_steel_mn" / "01_onshore_steel_mn.yaml"
    temp_highlevel_yaml = temp_dir / "temp_01_onshore_steel_mn.yaml"

    driver_config = load_driver_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "driver_config.yaml")
    tech_config = load_tech_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "tech_config.yaml")

    shutil.copy(orig_plant_config, temp_plant_config)
    shutil.copy(orig_highlevel_yaml, temp_highlevel_yaml)

    # Load the plant_config YAML content
    plant_config_data = load_plant_yaml(temp_plant_config)

    new_connection = (["finance_subgroup_electricity", "steel", ("LCOE", "electricity_cost")],)
    new_tech_interconnections = (
        plant_config_data["technology_interconnections"][0:9]
        + list(new_connection)
        + [plant_config_data["technology_interconnections"][9]]
    )
    plant_config_data["technology_interconnections"] = new_tech_interconnections

    # Save the modified tech_config YAML back
    with temp_plant_config.open("w") as f:
        yaml.safe_dump(plant_config_data, f)

    # Load the high-level YAML content
    with temp_highlevel_yaml.open() as f:
        highlevel_data = yaml.safe_load(f)
        highlevel_data["driver_config"] = driver_config
        highlevel_data["technology_config"] = tech_config

    # Modify the high-level YAML to point to the temp tech_config file
    highlevel_data["plant_config"] = str(temp_plant_config.name)

    # Save the modified high-level YAML back
    with temp_highlevel_yaml.open("w") as f:
        yaml.safe_dump(highlevel_data, f)

    h2i_model = H2IntegrateModel(temp_highlevel_yaml)
    h2i_model.run()


@pytest.mark.unit
def test_resource_connection_error_missing_connection(temp_dir):
    # Path to the original plant_config.yaml and high-level yaml in the example directory
    orig_plant_config = EXAMPLE_DIR / "08_wind_electrolyzer" / "plant_config.yaml"
    temp_plant_config = temp_dir / "temp_plant_config.yaml"
    orig_highlevel_yaml = EXAMPLE_DIR / "08_wind_electrolyzer" / "wind_plant_electrolyzer.yaml"
    temp_highlevel_yaml = temp_dir / "temp_08_wind_electrolyzer.yaml"

    driver_config = load_driver_yaml(EXAMPLE_DIR / "08_wind_electrolyzer" / "driver_config.yaml")
    tech_config = load_tech_yaml(EXAMPLE_DIR / "08_wind_electrolyzer" / "tech_config.yaml")

    shutil.copy(orig_plant_config, temp_plant_config)
    shutil.copy(orig_highlevel_yaml, temp_highlevel_yaml)

    # Load the plant_config YAML content
    plant_config_data = load_plant_yaml(temp_plant_config)

    # Remove resource to tech connection
    plant_config_data.pop("site_to_tech_connections")

    # Save the modified tech_config YAML back
    with temp_plant_config.open("w") as f:
        yaml.safe_dump(plant_config_data, f)

    # Load the high-level YAML content
    with temp_highlevel_yaml.open() as f:
        highlevel_data = yaml.safe_load(f)
        highlevel_data["driver_config"] = driver_config
        highlevel_data["technology_config"] = tech_config

    # Modify the high-level YAML to point to the temp tech_config file
    highlevel_data["plant_config"] = str(temp_plant_config.name)

    # Save the modified high-level YAML back
    with temp_highlevel_yaml.open("w") as f:
        yaml.safe_dump(highlevel_data, f)

    with pytest.raises(ValueError) as excinfo:
        H2IntegrateModel(temp_highlevel_yaml)
    assert "Resource models ['site.wind_resource'] are not included" in str(excinfo.value)


@pytest.mark.unit
def test_resource_connection_error_missing_resource(temp_dir):
    # Path to the original plant_config.yaml and high-level yaml in the example directory
    orig_plant_config = EXAMPLE_DIR / "08_wind_electrolyzer" / "plant_config.yaml"
    temp_plant_config = temp_dir / "temp_plant_config.yaml"
    orig_highlevel_yaml = EXAMPLE_DIR / "08_wind_electrolyzer" / "wind_plant_electrolyzer.yaml"
    temp_highlevel_yaml = temp_dir / "temp_08_wind_electrolyzer.yaml"

    driver_config = load_driver_yaml(EXAMPLE_DIR / "08_wind_electrolyzer" / "driver_config.yaml")
    tech_config = load_tech_yaml(EXAMPLE_DIR / "08_wind_electrolyzer" / "tech_config.yaml")

    shutil.copy(orig_plant_config, temp_plant_config)
    shutil.copy(orig_highlevel_yaml, temp_highlevel_yaml)

    # Load the plant_config YAML content
    plant_config_data = load_plant_yaml(temp_plant_config)

    # Remove resource
    plant_config_data["sites"]["site"]["resources"].pop("wind_resource")

    # Save the modified tech_config YAML back
    with temp_plant_config.open("w") as f:
        yaml.safe_dump(plant_config_data, f)

    # Load the high-level YAML content
    with temp_highlevel_yaml.open() as f:
        highlevel_data = yaml.safe_load(f)
        highlevel_data["driver_config"] = driver_config
        highlevel_data["technology_config"] = tech_config

    # Modify the high-level YAML to point to the temp tech_config file
    highlevel_data["plant_config"] = str(temp_plant_config.name)

    # Save the modified high-level YAML back
    with temp_highlevel_yaml.open("w") as f:
        yaml.safe_dump(highlevel_data, f)

    with pytest.raises(ValueError) as excinfo:
        H2IntegrateModel(temp_highlevel_yaml)
    assert "Missing resource(s) are ['site.wind_resource']." in str(excinfo.value)

    # Clean up temporary YAML files
    temp_plant_config.unlink(missing_ok=True)
    temp_highlevel_yaml.unlink(missing_ok=True)


@pytest.mark.unit
def test_no_resource_connection_error_resource_to_multiple_techs(temp_dir):
    # Path to the original plant_config.yaml and high-level yaml in the example directory

    driver_config = load_driver_yaml(EXAMPLE_DIR / "08_wind_electrolyzer" / "driver_config.yaml")
    tech_config = load_tech_yaml(EXAMPLE_DIR / "08_wind_electrolyzer" / "tech_config.yaml")
    plant_config = load_plant_yaml(EXAMPLE_DIR / "08_wind_electrolyzer" / "plant_config.yaml")
    # Add a second wind technology
    wind_tech = tech_config["technologies"]["wind"]
    tech_config["technologies"].update({"wind_plant2": wind_tech})
    site_to_tech_connections = [
        ["site.wind_resource", "wind", "wind_resource_data"],
        ["site.wind_resource", "wind_plant2", "wind_resource_data"],
    ]
    plant_config["site_to_tech_connections"] = site_to_tech_connections
    input_config = {
        "plant_config": plant_config,
        "technology_config": tech_config,
        "driver_config": driver_config,
    }
    h2i_model = H2IntegrateModel(input_config)
    h2i_model.setup()
    # Need to call final_setup to trigger the potential error related to the resource connections
    h2i_model.prob.final_setup()
    assert True


@pytest.mark.unit
def test_reports_turned_off(temp_dir):
    # Path to the original config files in the example directory
    orig_plant_config = EXAMPLE_DIR / "07_run_of_river_plant" / "plant_config.yaml"
    orig_driver_config = EXAMPLE_DIR / "07_run_of_river_plant" / "driver_config.yaml"
    orig_tech_config = EXAMPLE_DIR / "07_run_of_river_plant" / "tech_config.yaml"
    orig_highlevel_yaml = EXAMPLE_DIR / "07_run_of_river_plant" / "07_run_of_river.yaml"
    orig_csv = EXAMPLE_DIR / "07_run_of_river_plant" / "river_data.csv"

    # Create temporary config files
    temp_plant_config = temp_dir / "temp_plant_config.yaml"
    temp_driver_config = temp_dir / "temp_driver_config.yaml"
    temp_tech_config = temp_dir / "temp_tech_config.yaml"
    temp_highlevel_yaml = temp_dir / "temp_07_run_of_river.yaml"
    temp_csv = temp_dir / "river_data.csv"

    # Copy the original config files to temp files
    shutil.copy(orig_highlevel_yaml, temp_highlevel_yaml)
    shutil.copy(orig_plant_config, temp_plant_config)
    shutil.copy(orig_driver_config, temp_driver_config)
    shutil.copy(orig_tech_config, temp_tech_config)
    shutil.copy(orig_csv, temp_csv)

    # Load and modify the driver config to turn off reports
    with temp_driver_config.open() as f:
        driver_data = yaml.safe_load(f)

    if "general" not in driver_data:
        driver_data["general"] = {}
    driver_data["general"]["create_om_reports"] = False

    # Save the modified driver config
    with temp_driver_config.open("w") as f:
        yaml.safe_dump(driver_data, f)

    # Load the high-level YAML content and point to temp config files
    with temp_plant_config.open("r") as f:
        plant_data = yaml.safe_load(f)
        plant_data["sites"]["site"]["resources"]["river_resource"]["resource_parameters"][
            "filename"
        ] = str(temp_csv)

    with temp_plant_config.open("w") as f:
        yaml.safe_dump(plant_data, f)

    with temp_highlevel_yaml.open() as f:
        highlevel_data = yaml.safe_load(f)

    # Modify the high-level YAML to point to the temp config files
    highlevel_data["plant_config"] = str(temp_plant_config.name)
    highlevel_data["driver_config"] = str(temp_driver_config.name)
    highlevel_data["technology_config"] = str(temp_tech_config.name)

    # Save the modified high-level YAML back
    with temp_highlevel_yaml.open("w") as f:
        yaml.safe_dump(highlevel_data, f)

    # Record initial files before running the model
    initial_files = set(Path.cwd().rglob("*"))

    # Run the model
    h2i_model = H2IntegrateModel(temp_highlevel_yaml)
    h2i_model.run()

    # Check that no OpenMDAO report directories were created
    final_files = set(Path.cwd().rglob("*"))
    new_files = final_files - initial_files
    report_dirs = [f for f in new_files if f.is_dir() and "reports" in f.name.lower()]

    # Assert that no report directories were created due to create_om_reports=False
    assert len(report_dirs) == 0, (
        f"Report directories were created despite create_om_reports=False: {report_dirs}"
    )


@pytest.mark.unit
def test_invalid_site_to_tech_connections(subtests):
    driver_config = load_driver_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "driver_config.yaml")
    tech_config = load_tech_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "tech_config.yaml")
    plant_config = load_plant_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "plant_config.yaml")
    valid_connection = plant_config.pop("site_to_tech_connections")

    invalid_connection = ["site", "wind", ["latitude", "dest_longitude"]]
    plant_config["site_to_tech_connections"] = [*valid_connection, invalid_connection]
    h2i_config = {
        "driver_config": driver_config,
        "technology_config": tech_config,
        "plant_config": plant_config,
    }

    with subtests.test("Test invalid connection of latitude to longitude"):
        expected_msg_part = "Invalid connection of latitude to longitude"
        with pytest.raises(ValueError) as excinfo:
            H2IntegrateModel(h2i_config)
        assert expected_msg_part in str(excinfo.value)

    # Connecting latitude but missing connection for longitude
    valid_but_missing_connection = ["site", "wind", ["latitude", "dest_latitude"]]
    plant_config["site_to_tech_connections"] = [*valid_connection, valid_but_missing_connection]
    h2i_config["plant_config"]["site_to_tech_connections"]

    with subtests.test("Test missing connection for longitude (3rd element is list)"):
        expected_msg_part = "latitude is connected between site and wind, but longitude is not."
        with pytest.raises(ValueError) as excinfo:
            H2IntegrateModel(h2i_config)
        assert expected_msg_part in str(excinfo.value)

    # Connecting latitude but missing connection for longitude
    valid_but_missing_connection = ["site", "wind", "longitude"]
    plant_config["site_to_tech_connections"] = [*valid_connection, valid_but_missing_connection]
    h2i_config["plant_config"]["site_to_tech_connections"]

    with subtests.test("Test missing connection for latitude"):
        expected_msg_part = "longitude is connected between site and wind, but latitude is not."
        with pytest.raises(ValueError) as excinfo:
            H2IntegrateModel(h2i_config)
        assert expected_msg_part in str(excinfo.value)


@pytest.mark.unit
def test_invalid_finance_group_combination(subtests):
    driver_config = load_driver_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "driver_config.yaml")
    tech_config = load_tech_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "tech_config.yaml")
    plant_config = load_plant_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "plant_config.yaml")

    invalid_finance_subgroup = {
        "commodity": "steel",
        "commodity_stream": "steel",
        "finance_groups": ["steel", "profast_model"],
        "technologies": ["steel"],
    }

    plant_config["finance_parameters"]["finance_subgroups"].update(
        {"steel_buggy": invalid_finance_subgroup}
    )

    h2i_config = {
        "name": "H2I",
        "system_summary": "",
        "driver_config": driver_config,
        "technology_config": tech_config,
        "plant_config": plant_config,
    }

    with subtests.test("Test invalid finance groups"):
        expected_msg = (
            "Cannot run a tech-specific finance model (['steel']) in the "
            "same finance subgroup as a system-level finance model "
            "(['profast_model']). Please modify the finance_groups in finance "
            "subgroup steel_buggy."
        )

        with pytest.raises(ValueError) as excinfo:
            h2i = H2IntegrateModel(h2i_config)
            h2i.setup()
        assert expected_msg == str(excinfo.value)


@pytest.mark.unit
def test_finance_subgroup_missing_commodity_stream_raises(subtests):
    """A finance subgroup missing ``commodity_stream`` must raise a clear error.

    ``commodity_stream`` is a required field on every finance subgroup; if it
    is omitted the framework must raise ``ValueError`` with a clear message
    rather than letting ``commodity_stream`` remain ``None`` (which would later
    produce ``None.rated_*_production`` connection errors from OpenMDAO).
    """
    driver_config = load_driver_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "driver_config.yaml")
    tech_config = load_tech_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "tech_config.yaml")

    expected_msg = (
        r"Finance subgroup 'electricity' \(commodity 'electricity'\) is "
        r"missing the required `commodity_stream` field\. Please specify "
        r"which technology's output should be used as the commodity stream "
        r"for this subgroup\."
    )

    scenarios = {
        "no producing tech in subgroup": ["electrolyzer", "h2_storage"],
        "multiple producing techs in subgroup": ["wind", "solar", "battery"],
    }

    for label, technologies in scenarios.items():
        with subtests.test(label):
            plant_config = load_plant_yaml(
                EXAMPLE_DIR / "01_onshore_steel_mn" / "plant_config.yaml"
            )
            plant_config["finance_parameters"]["finance_subgroups"]["electricity"].pop(
                "commodity_stream", None
            )
            plant_config["finance_parameters"]["finance_subgroups"]["electricity"][
                "technologies"
            ] = technologies

            h2i_config = {
                "name": "H2I",
                "system_summary": "",
                "driver_config": driver_config,
                "technology_config": tech_config,
                "plant_config": plant_config,
            }

            with pytest.raises(ValueError, match=expected_msg):
                H2IntegrateModel(h2i_config)


@pytest.mark.unit
def test_system_order(subtests):
    driver_config = load_driver_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "driver_config.yaml")
    tech_config = load_tech_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "tech_config.yaml")
    plant_config = load_plant_yaml(EXAMPLE_DIR / "01_onshore_steel_mn" / "plant_config.yaml")

    h2i_config = {
        "name": "H2I",
        "system_summary": "",
        "driver_config": driver_config,
        "technology_config": tech_config,
        "plant_config": plant_config,
    }

    h2i = H2IntegrateModel(h2i_config)
    h2i.setup()

    expected_names = [
        "wind",
        "electricity_wind_to_combiner_cable",
        "solar",
        "electricity_solar_to_combiner_cable",
        "combiner",
        "electricity_combiner_to_elec_combiner_cable",
        "electricity_combiner_to_battery_cable",
        "battery",
        "electricity_battery_to_elec_combiner_cable",
        "elec_combiner",
        "electricity_elec_combiner_to_electrolyzer_cable",
        "electrolyzer",
        "hydrogen_electrolyzer_to_h2_combiner_pipe",
        "hydrogen_electrolyzer_to_h2_storage_pipe",
        "h2_storage",
        "hydrogen_h2_storage_to_h2_combiner_pipe",
        "h2_combiner",
        "steel",
        "finance_subgroup_electricity",
        "finance_subgroup_hydrogen",
        "finance_subgroup_steel",
    ]

    names = [sys.name for sys in h2i.model.plant.system_iter(include_self=False, recurse=False)]
    with subtests.test("Test expected names are all present"):
        assert sorted(names) == sorted(expected_names)

    with subtests.test("Test expected names are in the correct order"):
        assert names == expected_names


@pytest.mark.unit
def test_no_sites_entry(temp_dir, monkeypatch):
    """Verify that a model can set up and run without a ``sites`` entry in the plant config.

    Uses Example 32 (multivariable streams), whose plant_config intentionally
    omits the ``sites`` key.
    """
    example_folder = EXAMPLE_DIR / "32_multivariable_streams"
    shutil.copytree(example_folder, temp_dir / "32_multivariable_streams", dirs_exist_ok=True)

    monkeypatch.chdir(temp_dir / "32_multivariable_streams")

    model = H2IntegrateModel(
        temp_dir / "32_multivariable_streams" / "32_multivariable_streams.yaml"
    )
    model.run()

    # Smoke-check: combiner output flow should be the sum of the two producers
    flow_out = model.prob.get_val("gas_combiner.wellhead_gas_mixture:mass_flow_out", units="kg/h")
    assert flow_out.mean() > 0.0


@pytest.mark.unit
def test_create_xdsm_uses_default_outfile():
    plant_config = {"technology_interconnections": [("wind", "electrolyzer", "electricity")]}

    with patch.object(reporting_module, "XDSM") as mock_xdsm:
        create_xdsm(plant_config)

    mock_xdsm.return_value.write.assert_called_once_with("connections_xdsm", quiet=True)


@pytest.mark.unit
def test_create_xdsm_uses_custom_outfile():
    plant_config = {"technology_interconnections": [("wind", "electrolyzer", "electricity")]}
    outfile = "my_custom_xdsm"

    with patch.object(reporting_module, "XDSM") as mock_xdsm:
        create_xdsm(plant_config, outfile=outfile)

    mock_xdsm.return_value.write.assert_called_once_with(outfile, quiet=True)


@pytest.mark.unit
def test_create_xdsm_raises_when_no_interconnections():
    plant_config = {"technology_interconnections": []}

    with patch.object(reporting_module, "XDSM") as mock_xdsm:
        with pytest.raises(ValueError, match="requires technology interconnections"):
            create_xdsm(plant_config)

    mock_xdsm.assert_not_called()


@pytest.mark.unit
def test_create_xdsm_raises_when_interconnections_key_missing():
    plant_config = {}

    with patch.object(reporting_module, "XDSM") as mock_xdsm:
        with pytest.raises(ValueError, match="requires technology interconnections"):
            create_xdsm(plant_config)

    mock_xdsm.assert_not_called()


@pytest.mark.unit
def test_create_xdsm_propagates_file_not_found_error():
    plant_config = {"technology_interconnections": [("wind", "electrolyzer", "electricity")]}

    with patch.object(
        reporting_module,
        "XDSM",
        side_effect=FileNotFoundError("latex not found"),
    ):
        with pytest.raises(FileNotFoundError, match="latex not found"):
            create_xdsm(plant_config)


@pytest.mark.unit
def test_post_process_print_results_flag_calls_reporting_utility():
    model = object.__new__(H2IntegrateModel)
    model.state = h2i_model_module.State.RUN
    model.prob = types.SimpleNamespace(model=object())
    model.recorder_path = None
    model.performance_models = []

    with patch.object(h2i_model_module, "print_model_results") as mock_print_results:
        model.post_process(print_results=True)

    mock_print_results.assert_called_once_with(
        model.prob.model,
        excludes=["*resource_data"],
    )


# ---------------------------------------------------------------------------
# Lightweight unit tests for _check_dispatch_connections
#
# These bypass OpenMDAO entirely by constructing a minimal fake model object
# carrying only the attributes the validator reads: ``technology_config``,
# ``plant_config``, ``supported_models``, and ``technology_graph``.
# ---------------------------------------------------------------------------


class _FakeOpenLoopController:
    """Stand-in for an open-loop `control_strategy` class (not Pyomo-based)."""


def _make_dispatch_fake_model(technologies, tech_to_dispatch_connections, interconnections=None):
    """Build a minimal stub for testing `_check_dispatch_connections`.

    Args:
        technologies (dict): value for `technology_config["technologies"]`.
        tech_to_dispatch_connections (list | None): value for
            `plant_config["tech_to_dispatch_connections"]`. Omitted from `plant_config`
            entirely if ``None``.
        interconnections (list, optional): `technology_interconnections` entries used to
            build the technology graph. Defaults to an empty list.

    Returns:
        types.SimpleNamespace: stub with `technology_config`, `plant_config`,
            `supported_models`, and `technology_graph` set.
    """
    from h2integrate.control.control_strategies.pyomo_storage_controller_baseclass import (
        PyomoStorageControllerBaseClass,
    )

    class _FakePyomoStorageController(PyomoStorageControllerBaseClass):
        pass

    fake = types.SimpleNamespace()
    fake.technology_config = {"technologies": technologies}
    plant_config = {}
    if tech_to_dispatch_connections is not None:
        plant_config["tech_to_dispatch_connections"] = tech_to_dispatch_connections
    fake.plant_config = plant_config
    fake.supported_models = {
        "PyomoStorageController": _FakePyomoStorageController,
        "OpenLoopController": _FakeOpenLoopController,
    }
    fake.technology_graph = create_technology_graph(interconnections or [])
    return fake


def _run_dispatch_connection_check(fake):
    check_dispatch_connections(
        fake.technology_config,
        fake.plant_config.get("tech_to_dispatch_connections"),
        fake.supported_models,
        fake.technology_graph,
    )


@pytest.mark.unit
def test_check_dispatch_connections_valid_heuristic_style_passes():
    """combiner (dispatch_rule_set) -> battery (dispatch_rule_set + Pyomo controller),
    both registered in `tech_to_dispatch_connections`, must not raise."""
    technologies = {
        "combiner": {"dispatch_rule_set": {"model": "PyomoDispatchGenericConverter"}},
        "battery": {
            "dispatch_rule_set": {"model": "PyomoRuleStorageBaseclass"},
            "control_strategy": {"model": "PyomoStorageController"},
        },
    }
    interconnections = [["combiner", "battery", "electricity", "cable"]]
    fake = _make_dispatch_fake_model(
        technologies,
        [["combiner", "battery"], ["battery", "battery"]],
        interconnections,
    )
    _run_dispatch_connection_check(fake)  # must not raise


@pytest.mark.unit
def test_check_dispatch_connections_valid_standalone_pyomo_controller_passes():
    """A Pyomo storage controller that needs no `dispatch_rule_set` anywhere (e.g.
    optimization-based controllers) is valid as long as it is listed."""
    technologies = {
        "feedstock": {"performance_model": {"model": "FeedstockPerformanceModel"}},
        "battery": {"control_strategy": {"model": "PyomoStorageController"}},
    }
    fake = _make_dispatch_fake_model(
        technologies,
        [["feedstock", "battery"], ["battery", "battery"]],
    )
    _run_dispatch_connection_check(fake)  # must not raise


@pytest.mark.unit
def test_check_dispatch_connections_no_op_when_key_absent():
    """No `tech_to_dispatch_connections` and no `dispatch_rule_set` should be a no-op."""
    technologies = {"wind": {"performance_model": {"model": "SomeWindModel"}}}
    fake = _make_dispatch_fake_model(technologies, None)
    _run_dispatch_connection_check(fake)  # must not raise


@pytest.mark.unit
def test_check_dispatch_connections_extraneous_raises():
    """A dispatching tech using an open-loop controller (no `dispatch_rule_set`, no Pyomo
    `control_strategy`) left over in `tech_to_dispatch_connections` must raise."""
    technologies = {
        "combiner": {"dispatch_rule_set": {"model": "PyomoDispatchGenericConverter"}},
        "battery": {"control_strategy": {"model": "OpenLoopController"}},
    }
    interconnections = [["combiner", "battery", "electricity", "cable"]]
    fake = _make_dispatch_fake_model(
        technologies,
        [["combiner", "battery"], ["battery", "battery"]],
        interconnections,
    )
    with pytest.raises(ValueError) as excinfo:
        _run_dispatch_connection_check(fake)
    err = str(excinfo.value)
    assert "plant config references ['battery'], but this technology does not" in err
    assert "corresponding entries for ['battery'] from `tech_to_dispatch_connections`" in err


@pytest.mark.unit
def test_check_dispatch_connections_missing_raises():
    """A technology declaring `dispatch_rule_set` but missing from
    `tech_to_dispatch_connections` must raise and suggest the expected connection."""
    technologies = {
        "combiner": {"dispatch_rule_set": {"model": "PyomoDispatchGenericConverter"}},
        "battery": {
            "dispatch_rule_set": {"model": "PyomoRuleStorageBaseclass"},
            "control_strategy": {"model": "PyomoStorageController"},
        },
    }
    interconnections = [["combiner", "battery", "electricity", "cable"]]
    fake = _make_dispatch_fake_model(
        technologies,
        [["battery", "battery"]],  # missing the [combiner, battery] entry
        interconnections,
    )
    with pytest.raises(ValueError) as excinfo:
        _run_dispatch_connection_check(fake)
    err = str(excinfo.value)
    assert "Technology ['combiner'] declare a `dispatch_rule_set` but" in err
    assert "(at least): [['combiner', 'battery']]." in err


@pytest.mark.unit
def test_check_dispatch_connections_missing_key_entirely_raises():
    """A technology declaring `dispatch_rule_set` with `tech_to_dispatch_connections`
    missing entirely from the plant config must also raise."""
    technologies = {
        "wave": {"dispatch_rule_set": {"model": "PyomoDispatchGenericConverter"}},
        "combiner": {"dispatch_rule_set": {"model": "PyomoDispatchGenericConverter"}},
        "battery": {
            "dispatch_rule_set": {"model": "PyomoRuleStorageBaseclass"},
            "control_strategy": {"model": "PyomoStorageController"},
        },
    }
    interconnections = [
        ["wave", "combiner", "electricity", "cable"],
        ["combiner", "battery", "electricity", "cable"],
    ]
    fake = _make_dispatch_fake_model(technologies, None, interconnections)
    with pytest.raises(ValueError) as excinfo:
        _run_dispatch_connection_check(fake)
    err = str(excinfo.value)
    assert "Technologies ['battery', 'combiner', 'wave'] declare a `dispatch_rule_set` but" in err
    assert (
        "(at least): [['battery', 'battery'], ['combiner', 'battery'], "
        "['wave', 'combiner']]." in err
    )


class QuadPerfModel(PerformanceModelBaseClass):
    """Simple quadratic performance model for setup guard tests."""

    _time_step_bounds = (3600, 3600)

    def setup(self):
        self.commodity = "electricity"
        self.commodity_rate_units = "kW"
        self.commodity_amount_units = "kW*h"
        super().setup()
        self.add_input("x", val=5.0, units="unitless")
        self.add_output("y", val=0.0, units="unitless")

    def compute(self, inputs, outputs):
        outputs["y"] = (inputs["x"] - 2.0) ** 2 + 1.0


@pytest.fixture
def make_setup_guard_model(tmp_path, monkeypatch):
    """Create independent setup guard models, optionally with optimization enabled."""
    monkeypatch.setitem(h2i_model_module.supported_models, "QuadPerfModel", QuadPerfModel)

    def make_model(optimize=False):
        driver_config = {
            "general": {
                "folder_output": str(tmp_path / "outputs"),
                "create_om_reports": False,
            },
        }
        if optimize:
            driver_config["driver"] = {
                "optimization": {
                    "flag": True,
                    "solver": "SLSQP",
                    "tol": 1.0e-6,
                    "max_iter": 25,
                    "step_size": 1.0e-5,
                }
            }
            driver_config["design_variables"] = {
                "quad": {
                    "x": {
                        "flag": True,
                        "lower": -10.0,
                        "upper": 10.0,
                        "units": "unitless",
                    }
                }
            }
            driver_config["objective"] = {"name": "quad.y"}

        plant_config = {
            "plant": {
                "plant_life": 30,
                "simulation": {
                    "n_timesteps": 8760,
                    "dt": 3600,
                },
            }
        }
        tech_config = {
            "technologies": {
                "quad": {
                    "performance_model": {"model": "QuadPerfModel"},
                    "model_inputs": {},
                }
            }
        }
        return H2IntegrateModel(
            {
                "name": "setup_guard_test",
                "system_summary": "Lightweight model for testing setup guard",
                "driver_config": driver_config,
                "plant_config": plant_config,
                "technology_config": tech_config,
            }
        )

    return make_model


@pytest.mark.unit
def test_setup_guard_blocks_direct_execution(subtests, make_setup_guard_model):
    """Bypassing `h2i.setup()` via `h2i.prob.setup()` must block model/driver execution."""
    h2i = make_setup_guard_model()

    with subtests.test("Problem is not subclassed"):
        assert type(h2i.prob) is om.Problem

    h2i.prob.setup()

    with subtests.test("Direct run_model after prob.setup raises"):
        with pytest.raises(RuntimeError, match=r"H2IntegrateModel\.setup\(\)"):
            h2i.prob.run_model()

    with subtests.test("Direct run_driver after prob.setup raises"):
        with pytest.raises(RuntimeError, match=r"H2IntegrateModel\.setup\(\)"):
            h2i.prob.run_driver()

    with subtests.test("Direct final_setup after prob.setup raises"):
        with pytest.raises(RuntimeError, match=r"H2IntegrateModel\.setup\(\)"):
            h2i.prob.final_setup()


@pytest.mark.unit
def test_setup_guard_blocks_after_failed_h2i_setup(subtests, make_setup_guard_model):
    """If H2I validation fails inside `h2i.setup()`, execution must remain blocked."""
    h2i = make_setup_guard_model()

    with patch.object(
        h2i_model_module,
        "check_technology_connections",
        side_effect=ValueError("Simulated validation failure"),
    ):
        with pytest.raises(ValueError, match="Simulated validation failure"):
            h2i.setup()

    with subtests.test("State remains INITIALIZED after failed setup"):
        assert h2i.state == h2i_model_module.State.INITIALIZED

    with subtests.test("run_model blocked after failed h2i.setup"):
        with pytest.raises(RuntimeError, match=r"H2IntegrateModel\.setup\(\)"):
            h2i.prob.run_model()

    with subtests.test("run_driver blocked after failed h2i.setup"):
        with pytest.raises(RuntimeError, match=r"H2IntegrateModel\.setup\(\)"):
            h2i.prob.run_driver()


@pytest.mark.unit
def test_setup_guard_allows_normal_setup_and_execution(subtests, make_setup_guard_model):
    """Normal `h2i.setup()` allows `h2i.run()`, `prob.run_model()`, and `prob.run_driver()`."""
    h2i = make_setup_guard_model()
    h2i.setup()

    with subtests.test("prob.run_model succeeds after h2i.setup"):
        h2i.prob.set_val("quad.x", 5.0)
        h2i.prob.run_model()
        assert float(h2i.prob.get_val("quad.y")[0]) == pytest.approx(10.0)

    with subtests.test("prob.run_driver succeeds after h2i.setup"):
        h2i.prob.set_val("quad.x", 4.0)
        h2i.prob.run_driver()
        assert float(h2i.prob.get_val("quad.y")[0]) == pytest.approx(5.0)

    with subtests.test("h2i.run auto-sets up and succeeds"):
        h2i_auto = make_setup_guard_model()
        h2i_auto.run()
        assert float(h2i_auto.prob.get_val("quad.y")[0]) == pytest.approx(10.0)


@pytest.mark.unit
def test_setup_guard_with_optimization_and_finite_differences(subtests, make_setup_guard_model):
    """Guard works with driver optimization and finite-difference total derivatives."""
    with subtests.test("Optimization blocked when bypassing h2i.setup"):
        h2i_bypass = make_setup_guard_model(optimize=True)
        h2i_bypass.prob.setup()
        with pytest.raises(RuntimeError, match=r"H2IntegrateModel\.setup\(\)"):
            h2i_bypass.prob.run_driver()

    with subtests.test("Finite differences work after h2i.setup"):
        h2i_fd = make_setup_guard_model()
        h2i_fd.prob.model.approx_totals(method="fd", step=1.0e-5)
        h2i_fd.setup()
        h2i_fd.prob.set_val("quad.x", 5.0)
        h2i_fd.prob.run_model()
        totals = h2i_fd.prob.compute_totals(of=["quad.y"], wrt=["quad.x"])
        assert float(totals[("quad.y", "quad.x")][0, 0]) == pytest.approx(6.0, rel=1e-4)

    with subtests.test("Optimization with finite differences converges after h2i.setup"):
        h2i_opt = make_setup_guard_model(optimize=True)
        h2i_opt.setup()
        h2i_opt.run()
        assert float(h2i_opt.prob.get_val("quad.x")[0]) == pytest.approx(2.0, abs=1e-4)
        assert float(h2i_opt.prob.get_val("quad.y")[0]) == pytest.approx(1.0, abs=1e-4)


@pytest.mark.unit
def test_setup_guard_repeated_setup(subtests, make_setup_guard_model):
    """Repeated `h2i.setup()` works and direct `prob.setup()` re-arms the guard."""
    h2i = make_setup_guard_model()

    with subtests.test("Repeated h2i.setup before and after run succeeds"):
        h2i.setup()
        h2i.setup()
        h2i.run()
        assert float(h2i.prob.get_val("quad.y")[0]) == pytest.approx(10.0)
        h2i.setup()
        h2i.prob.set_val("quad.x", 3.0)
        h2i.prob.run_model()
        assert float(h2i.prob.get_val("quad.y")[0]) == pytest.approx(2.0)

    with subtests.test("Direct prob.setup after valid h2i.setup re-arms guard"):
        h2i.prob.setup()
        assert h2i.state == h2i_model_module.State.INITIALIZED
        with pytest.raises(RuntimeError, match=r"H2IntegrateModel\.setup\(\)"):
            h2i.prob.run_model()
        with pytest.raises(RuntimeError, match=r"H2IntegrateModel\.setup\(\)"):
            h2i.prob.run_driver()

    with subtests.test("h2i.run recovers after direct prob.setup by re-running h2i.setup"):
        h2i.run()
        assert float(h2i.prob.get_val("quad.y")[0]) == pytest.approx(10.0)


@pytest.fixture
def demand_threshold_config():
    n_timesteps = 8760
    return {
        "driver_config": {"name": "driver_config", "description": "", "general": {}},
        "technology_config": {
            "name": "technology_config",
            "description": "",
            "technologies": {
                "electrical_load_demand": {
                    "performance_model": {"model": "GenericDemandComponent"},
                    "model_inputs": {
                        "performance_parameters": {
                            "commodity": "electricity",
                            "commodity_rate_units": "MW",
                            "demand_profile": 10.0,
                        },
                    },
                },
                "threshold_stats": {
                    "performance_model": {"model": "ThresholdStatisticsPerformanceModel"},
                    "model_inputs": {
                        "performance_parameters": {
                            "commodity": "electricity",
                            "commodity_rate_units": "MW",
                            "commodity_amount_units": "MW*h",
                        },
                    },
                },
                "second_threshold_stats": {
                    "performance_model": {"model": "ThresholdStatisticsPerformanceModel"},
                    "model_inputs": {
                        "performance_parameters": {
                            "commodity": "electricity",
                            "commodity_rate_units": "kW",
                            "commodity_amount_units": "kW*h",
                        },
                    },
                },
            },
        },
        "plant_config": {
            "name": "plant_config",
            "description": "",
            "plant": {"plant_life": 30, "simulation": {"n_timesteps": n_timesteps, "dt": 3600}},
            "technology_interconnections": [
                [
                    "electrical_load_demand",
                    "threshold_stats",
                    ["electricity_demand", "electricity_threshold"],
                ],
                [
                    "electrical_load_demand",
                    "second_threshold_stats",
                    ["electricity_demand", "electricity_threshold"],
                ],
            ],
        },
    }


@pytest.mark.unit
@pytest.mark.parametrize(
    "source,destination",
    [("electrical_load_demand", "threshold_stats"), ("threshold_stats", "electrical_load_demand")],
)
def test_observer_transport_rejected_before_wiring(demand_threshold_config, source, destination):
    # Reject transport connections before they can create invalid OpenMDAO wiring. (AI)
    demand_threshold_config["plant_config"]["technology_interconnections"].append(
        [source, destination, "electricity", "cable"]
    )
    with pytest.raises(ValueError, match=r"observer.*three-element"):
        H2IntegrateModel(demand_threshold_config)


@pytest.mark.integration
def test_observer_reads_custom_feedstock(demand_threshold_config, monkeypatch, temp_dir):
    # Custom feedstocks use their technology group, not the built-in source component. (AI)
    class CustomFeedstock(FeedstockPerformanceModel):
        _control_classifier = "feedstock"

    monkeypatch.setitem(h2i_model_module.supported_models, "CustomFeedstock", CustomFeedstock)
    monkeypatch.chdir(temp_dir)
    demand_threshold_config["technology_config"]["technologies"]["feed"] = {
        "performance_model": {"model": "CustomFeedstock"},
        "model_inputs": {
            "performance_parameters": {
                "commodity": "electricity",
                "commodity_rate_units": "MW",
                "rated_capacity": 10.0,
            }
        },
    }
    demand_threshold_config["plant_config"]["technology_interconnections"].append(
        ["feed", "threshold_stats", ["electricity_out", "electricity_in"]]
    )

    h2i = H2IntegrateModel(demand_threshold_config)
    h2i.run()
    np.testing.assert_allclose(h2i.prob.get_val("threshold_stats.electricity_in"), 10.0)


@pytest.mark.integration
@pytest.mark.parametrize(
    "example_folder,resource_example_folder", [("38_natural_gas_statistical", None)]
)
def test_observers_read_producer_feedstock_and_splitter(temp_copy_of_example, subtests):
    # Observers read physical streams without altering consumers or feedstock costs. (AI)
    plant_config = load_plant_yaml(temp_copy_of_example / "plant_config.yaml")
    tech_config = load_tech_yaml(temp_copy_of_example / "tech_config.yaml")
    driver_config = load_driver_yaml(temp_copy_of_example / "driver_config.yaml")
    technologies = tech_config["technologies"]
    technologies["split"] = {
        "performance_model": {"model": "GenericSplitterPerformanceModel"},
        "model_inputs": {
            "performance_parameters": {
                "split_mode": "fraction",
                "commodity": "electricity",
                "commodity_rate_units": "MW",
                "fraction_to_priority_tech": 0.5,
            }
        },
    }
    for tech_name in ("consumer_a", "consumer_b"):
        technologies[tech_name] = {
            "performance_model": {"model": "GenericDemandComponent"},
            "model_inputs": {
                "performance_parameters": {
                    "commodity": "electricity",
                    "commodity_rate_units": "MW",
                    "demand_profile": 100.0,
                }
            },
        }
    for tech_name, commodity, units in (
        ("split_stats", "electricity", "MW"),
        ("feed_stats", "natural_gas", "MMBtu/h"),
    ):
        technologies[tech_name] = {
            "performance_model": {"model": "SummaryStatisticsPerformanceModel"},
            "model_inputs": {
                "performance_parameters": {
                    "commodity": commodity,
                    "commodity_rate_units": units,
                }
            },
        }

    plant_config["technology_interconnections"].extend(
        [
            ["natural_gas_plant", "split", "electricity", "cable"],
            ["split", "consumer_a", "electricity", "cable"],
            ["split", "consumer_b", "electricity", "cable"],
            ["split", "split_stats", ["electricity_out1", "electricity_in"]],
            ["ng_feedstock", "feed_stats", ["natural_gas_out", "natural_gas_in"]],
        ]
    )
    h2i = H2IntegrateModel(
        {
            "plant_config": plant_config,
            "technology_config": tech_config,
            "driver_config": driver_config,
        }
    )
    h2i.run()
    producer = h2i.prob.get_val("natural_gas_plant.electricity_out", units="MW")
    with subtests.test("threshold statistics observe the producer"):
        np.testing.assert_allclose(h2i.prob.get_val("output_stats.electricity_in"), producer)
    with subtests.test("the splitter observer shares the first physical output"):
        split_out = h2i.prob.get_val("split.electricity_out1", units="MW")
        np.testing.assert_allclose(h2i.prob.get_val("split_stats.electricity_in"), split_out)
        np.testing.assert_allclose(h2i.prob.get_val("consumer_a.electricity_in"), split_out)
        np.testing.assert_allclose(
            h2i.prob.get_val("consumer_b.electricity_in"),
            h2i.prob.get_val("split.electricity_out2", units="MW"),
        )
    with subtests.test("the feedstock observer reads availability without duplicating costs"):
        np.testing.assert_allclose(
            h2i.prob.get_val("feed_stats.natural_gas_in"),
            h2i.prob.get_val("ng_feedstock_source.natural_gas_out"),
        )
        np.testing.assert_allclose(
            h2i.prob.get_val("ng_feedstock.natural_gas_consumed", units="MMBtu/h"),
            h2i.prob.get_val("natural_gas_plant.natural_gas_consumed", units="MMBtu/h"),
        )


@pytest.mark.integration
@pytest.mark.parametrize("example_folder,resource_example_folder", [("12_ammonia_synloop", None)])
def test_slc_observer_does_not_add_controlled_commodity(temp_copy_of_example):
    # Observing an unused commodity must not create another SLC set-point. (AI)
    ammonia = load_tech_yaml(temp_copy_of_example / "tech_config.yaml")["technologies"]["ammonia"]
    ammonia.pop("cost_model")
    ammonia["model_inputs"].pop("cost_parameters")
    config = {
        "driver_config": {"name": "driver_config", "description": "", "general": {}},
        "technology_config": {
            "name": "technology_config",
            "description": "",
            "technologies": {
                "ammonia": ammonia,
                "demand": {
                    "performance_model": {"model": "GenericDemandComponent"},
                    "model_inputs": {
                        "performance_parameters": {
                            "commodity": "ammonia",
                            "commodity_rate_units": "kg/h",
                            "demand_profile": 10.0,
                        }
                    },
                },
                "statistics": {
                    "performance_model": {"model": "SummaryStatisticsPerformanceModel"},
                    "model_inputs": {
                        "performance_parameters": {
                            "commodity": "electricity",
                            "commodity_rate_units": "kW",
                        }
                    },
                },
            },
        },
        "plant_config": {
            "name": "plant_config",
            "description": "",
            "plant": {"plant_life": 30, "simulation": {"n_timesteps": 8760, "dt": 3600}},
            "system_level_control": {
                "control_strategy": "DemandFollowingControl",
                "demand_component": "demand",
            },
            "technology_interconnections": [
                ["ammonia", "demand", "ammonia", "pipe"],
                ["ammonia", "statistics", ["electricity_out", "electricity_in"]],
            ],
        },
    }
    h2i = H2IntegrateModel(config)
    h2i.setup()
    h2i.prob.final_setup()
    assert h2i._classify_slc_technologies()["tech_to_commodity"] == {("ammonia", "ammonia")}


@pytest.mark.integration
@pytest.mark.parametrize(
    "demand_profile",
    [
        pytest.param(10.0, id="scalar"),
        pytest.param(10, id="integer_scalar"),
        pytest.param(10.0 * np.ones(8760), id="array"),
        pytest.param((np.arange(8760) % 24 + 1.0).tolist(), id="list"),
    ],
)
@pytest.mark.parametrize("demand_model", ["GenericDemandComponent", "FlexibleDemandComponent"])
def test_threshold_from_demand_component(
    demand_threshold_config, demand_profile, demand_model, subtests
):
    """Demand inputs share their configured default and runtime updates with thresholds."""
    n_timesteps = 8760
    demand = demand_threshold_config["technology_config"]["technologies"]["electrical_load_demand"]
    demand["performance_model"]["model"] = demand_model
    parameters = demand["model_inputs"].pop("performance_parameters")
    parameters["demand_profile"] = demand_profile
    demand["model_inputs"]["shared_parameters"] = parameters
    demand["model_inputs"]["performance_parameters"] = {}
    if demand_model == "FlexibleDemandComponent":
        demand["model_inputs"]["performance_parameters"].update(
            rated_demand=30.0,
            turndown_ratio=0.1,
            ramp_down_rate_fraction=1.0,
            ramp_up_rate_fraction=1.0,
            min_utilization=0.0,
        )

    h2i = H2IntegrateModel(demand_threshold_config)
    h2i.setup()

    expected_demand = np.broadcast_to(np.asarray(demand_profile, dtype=float), n_timesteps)
    electricity_in = np.full(n_timesteps, 6.0)
    h2i.prob.set_val("threshold_stats.electricity_in", electricity_in, units="MW")
    h2i.run()

    with subtests.test("threshold defaults to the demand profile"):
        assert h2i.prob.get_val("threshold_stats.electricity_threshold", units="MW") == (
            pytest.approx(expected_demand)
        )
        assert h2i.prob.get_val("second_threshold_stats.electricity_threshold", units="kW") == (
            pytest.approx(expected_demand * 1000)
        )

    with subtests.test("statistics use the demand profile as the threshold"):
        assert h2i.prob.get_val("threshold_stats.net_electricity_deficit", units="MW*h") == (
            pytest.approx(np.sum(np.maximum(0.0, expected_demand - electricity_in)))
        )

    with subtests.test("updating the demand input updates the threshold"):
        new_demand = np.full(n_timesteps, 3.0)
        h2i.prob.set_val("electrical_load_demand.electricity_demand", new_demand, units="MW")
        h2i.prob.run_model()
        assert h2i.prob.get_val("threshold_stats.electricity_threshold", units="MW") == (
            pytest.approx(new_demand)
        )
        assert h2i.prob.get_val("second_threshold_stats.electricity_threshold", units="kW") == (
            pytest.approx(new_demand * 1000)
        )
        assert h2i.prob.get_val("threshold_stats.net_electricity_deficit", units="MW*h") == (
            pytest.approx(0.0)
        )


@pytest.mark.unit
@pytest.mark.parametrize(
    "tech_name,parameter,expected",
    [
        ("electrical_load_demand", "electricity_demand", True),
        ("electrical_load_demand", "electricity_in", False),
        ("electrical_load_demand", "unmet_electricity_demand_out", False),
        ("threshold_stats", "electricity_threshold", False),
        ("missing_technology", "electricity_demand", False),
    ],
)
def test_is_demand_input_profile(demand_threshold_config, tech_name, parameter, expected):
    """Only demand-profile inputs receive automatic shared defaults."""
    h2i = H2IntegrateModel(demand_threshold_config)
    assert h2i._is_demand_input_profile(tech_name, parameter) is expected


@pytest.mark.integration
def test_demand_default_is_registered_once_on_source(demand_threshold_config):
    """One source default initializes multiple destinations with different input defaults."""
    with patch.object(
        om.Group, "set_input_defaults", autospec=True, side_effect=om.Group.set_input_defaults
    ) as set_defaults:
        h2i = H2IntegrateModel(demand_threshold_config)

    top_level_calls = [call for call in set_defaults.call_args_list if call.args[0] is h2i.model]
    assert len(top_level_calls) == 1
    assert top_level_calls[0].args[1] == "electrical_load_demand.electricity_demand"
    assert top_level_calls[0].kwargs["val"] == pytest.approx(np.full(8760, 10.0))
    assert top_level_calls[0].kwargs["units"] == "MW"

    h2i.run()
    assert h2i.prob.get_val("threshold_stats.electricity_threshold", units="MW") == (
        pytest.approx(np.full(8760, 10.0))
    )
    assert h2i.prob.get_val("second_threshold_stats.electricity_threshold", units="kW") == (
        pytest.approx(np.full(8760, 10000.0))
    )


@pytest.mark.integration
@pytest.mark.parametrize("update_before_first_run", [True, False])
def test_shared_demand_can_be_updated_through_destination(
    demand_threshold_config, update_before_first_run, subtests
):
    """A destination assignment updates the shared source, not an independent threshold."""
    h2i = H2IntegrateModel(demand_threshold_config)
    h2i.setup()
    if not update_before_first_run:
        h2i.run()

    h2i.prob.set_val(
        "second_threshold_stats.electricity_threshold", np.full(8760, 8000.0), units="kW"
    )
    h2i.run()

    with subtests.test("all inputs share the same Auto-IVC output"):
        demand_source = h2i.model.get_source("electrical_load_demand.electricity_demand")
        assert demand_source.startswith("_auto_ivc.")
        assert h2i.model.get_source("threshold_stats.electricity_threshold") == demand_source
        assert h2i.model.get_source("second_threshold_stats.electricity_threshold") == demand_source

    with subtests.test("destination updates reach demand and both thresholds"):
        for variable in (
            "electrical_load_demand.electricity_demand",
            "threshold_stats.electricity_threshold",
            "second_threshold_stats.electricity_threshold",
        ):
            assert h2i.prob.get_val(variable, units="MW") == pytest.approx(np.full(8760, 8.0))


@pytest.mark.integration
def test_threshold_from_connected_demand_input(demand_threshold_config, subtests):
    """An output driving demand takes precedence over the configured default."""
    technologies = demand_threshold_config["technology_config"]["technologies"]
    technologies["upstream_demand"] = {
        "performance_model": {"model": "GenericDemandComponent"},
        "model_inputs": {
            "performance_parameters": {
                "commodity": "electricity",
                "commodity_rate_units": "MW",
                "demand_profile": [4.0] + [12.0] * 8759,
            },
        },
    }
    demand_threshold_config["plant_config"]["technology_interconnections"].insert(
        0,
        [
            "upstream_demand",
            "electrical_load_demand",
            ["unmet_electricity_demand_out[0]", "electricity_demand[0:8760]"],
        ],
    )

    h2i = H2IntegrateModel(demand_threshold_config)
    h2i.run()

    with subtests.test("the upstream output drives the demand and both thresholds"):
        for variable in (
            "electrical_load_demand.electricity_demand",
            "threshold_stats.electricity_threshold",
            "second_threshold_stats.electricity_threshold",
        ):
            assert h2i.prob.get_val(variable, units="MW") == pytest.approx(np.full(8760, 4.0))


@pytest.mark.integration
def test_threshold_from_flexible_demand_output(demand_threshold_config):
    """Thresholds can follow adjusted flexible demand instead of the demand input."""
    demand = demand_threshold_config["technology_config"]["technologies"]["electrical_load_demand"]
    demand["performance_model"]["model"] = "FlexibleDemandComponent"
    demand["model_inputs"]["performance_parameters"].update(
        rated_demand=30.0,
        turndown_ratio=0.1,
        ramp_down_rate_fraction=1.0,
        ramp_up_rate_fraction=1.0,
        min_utilization=0.0,
    )
    connections = demand_threshold_config["plant_config"]["technology_interconnections"]
    connections[0][2][0] = "electricity_flexible_demand_profile"

    h2i = H2IntegrateModel(demand_threshold_config)
    h2i.setup()
    h2i.prob.set_val("electrical_load_demand.electricity_in", 6.0, units="MW")
    h2i.run()

    assert h2i.prob.get_val("electrical_load_demand.electricity_demand", units="MW") == (
        pytest.approx(np.full(8760, 10.0))
    )
    assert h2i.prob.get_val(
        "electrical_load_demand.electricity_flexible_demand_profile", units="MW"
    ) == pytest.approx(np.full(8760, 6.0))
    assert h2i.prob.get_val("threshold_stats.electricity_threshold", units="MW") == (
        pytest.approx(np.full(8760, 6.0))
    )
    assert h2i.prob.get_val("second_threshold_stats.electricity_threshold", units="MW") == (
        pytest.approx(np.full(8760, 10.0))
    )


@pytest.mark.integration
def test_non_demand_input_connection_requires_shared_defaults(demand_threshold_config, subtests):
    """Other input-to-input connections use explicitly configured OpenMDAO defaults."""
    connections = demand_threshold_config["plant_config"]["technology_interconnections"]
    connections[1] = [
        "threshold_stats",
        "second_threshold_stats",
        ["electricity_in", "electricity_threshold"],
    ]

    h2i = H2IntegrateModel(demand_threshold_config)
    with subtests.test("different units require an explicit shared default"):
        with pytest.warns(UnitsWarning), pytest.raises(RuntimeError, match="different units"):
            h2i.run()

    h2i = H2IntegrateModel(demand_threshold_config)
    h2i.model.set_input_defaults(
        "threshold_stats.electricity_in", val=np.full(8760, 7.0), units="MW"
    )
    h2i.run()
    with subtests.test("the explicit default is shared"):
        assert h2i.prob.get_val("second_threshold_stats.electricity_threshold", units="MW") == (
            pytest.approx(np.full(8760, 7.0))
        )

    h2i.prob.set_val("threshold_stats.electricity_in", 4.0, units="MW")
    h2i.prob.run_model()
    with subtests.test("runtime updates are shared"):
        assert h2i.prob.get_val("second_threshold_stats.electricity_threshold", units="MW") == (
            pytest.approx(np.full(8760, 4.0))
        )


@pytest.mark.integration
def test_shared_demand_default_can_be_overridden(demand_threshold_config):
    """Users can override the default before setup without changing the configured profile."""
    h2i = H2IntegrateModel(demand_threshold_config)
    with pytest.warns(PromotionWarning, match="override previously set defaults"):
        h2i.model.set_input_defaults(
            "electrical_load_demand.electricity_demand", val=np.full(8760, 8.0), units="MW"
        )
    h2i.run()
    assert h2i.prob.get_val("threshold_stats.electricity_threshold", units="MW") == (
        pytest.approx(np.full(8760, 8.0))
    )


@pytest.mark.integration
def test_hydrogen_demand_shared_default(demand_threshold_config):
    """The demand default works for commodities other than electricity."""
    technologies = demand_threshold_config["technology_config"]["technologies"]
    for tech in technologies.values():
        params = tech["model_inputs"]["performance_parameters"]
        params["commodity"] = "hydrogen"
        params["commodity_rate_units"] = "(kg/h)"
        if "commodity_amount_units" in params:
            params["commodity_amount_units"] = "kg"
    for connection in demand_threshold_config["plant_config"]["technology_interconnections"]:
        connection[2] = ["hydrogen_demand", "hydrogen_threshold"]

    h2i = H2IntegrateModel(demand_threshold_config)
    h2i.run()
    assert h2i.prob.get_val("threshold_stats.hydrogen_threshold", units="kg/h") == (
        pytest.approx(np.full(8760, 10.0))
    )


@pytest.mark.integration
def test_sliced_demand_input_connection(demand_threshold_config):
    """Source indices select the configured demand profile for a connected input."""
    demand = demand_threshold_config["technology_config"]["technologies"]["electrical_load_demand"]
    demand["model_inputs"]["performance_parameters"]["demand_profile"] = list(range(1, 8761))
    demand_threshold_config["plant_config"]["technology_interconnections"][0][2] = [
        "electricity_demand[0]",
        "electricity_threshold[0:8760]",
    ]

    h2i = H2IntegrateModel(demand_threshold_config)
    h2i.run()
    assert h2i.prob.get_val("threshold_stats.electricity_threshold", units="MW") == (
        pytest.approx(np.ones(8760))
    )
    assert h2i.prob.get_val("second_threshold_stats.electricity_threshold", units="MW") == (
        pytest.approx(np.arange(1, 8761))
    )


@pytest.mark.integration
@pytest.mark.parametrize("reverse_connections", [False, True])
def test_chained_demand_inputs(demand_threshold_config, reverse_connections):
    """The upstream demand owns the shared default regardless of connection order."""
    technologies = demand_threshold_config["technology_config"]["technologies"]
    technologies["intermediate_demand"] = {
        "performance_model": {"model": "GenericDemandComponent"},
        "model_inputs": {
            "performance_parameters": {
                "commodity": "electricity",
                "commodity_rate_units": "MW",
                "demand_profile": 20.0,
            },
        },
    }
    connections = [
        [
            "electrical_load_demand",
            "intermediate_demand",
            ["electricity_demand", "electricity_demand"],
        ],
        ["intermediate_demand", "threshold_stats", ["electricity_demand", "electricity_threshold"]],
        [
            "intermediate_demand",
            "second_threshold_stats",
            ["electricity_demand", "electricity_threshold"],
        ],
    ]
    if reverse_connections:
        connections.reverse()
    demand_threshold_config["plant_config"]["technology_interconnections"] = connections

    h2i = H2IntegrateModel(demand_threshold_config)
    h2i.run()
    for variable in (
        "intermediate_demand.electricity_demand",
        "threshold_stats.electricity_threshold",
        "second_threshold_stats.electricity_threshold",
    ):
        assert h2i.prob.get_val(variable, units="MW") == pytest.approx(np.full(8760, 10.0))

    h2i.prob.set_val("electrical_load_demand.electricity_demand", 3.0, units="MW")
    h2i.prob.run_model()
    assert h2i.prob.get_val("threshold_stats.electricity_threshold", units="MW") == (
        pytest.approx(np.full(8760, 3.0))
    )


@pytest.mark.integration
def test_invalid_shared_demand_profile_shape(demand_threshold_config):
    """A profile with the wrong length is rejected instead of silently reshaped."""
    demand = demand_threshold_config["technology_config"]["technologies"]["electrical_load_demand"]
    demand["model_inputs"]["performance_parameters"]["demand_profile"] = [1.0, 2.0]
    with pytest.raises(ValueError, match="broadcast"):
        H2IntegrateModel(demand_threshold_config)


@pytest.mark.unit
@pytest.mark.parametrize(
    "example_folder,resource_example_folder", [("36_nuclear_reactor_htse", None)]
)
def test_nonlinear_solver_options(subtests, temp_copy_of_example):
    example_folder = temp_copy_of_example
    plant_config = load_plant_yaml(example_folder / "plant_config.yaml")
    plant_config["plant"]["simulation"]["nl_solver_options"]["iprint"] = 0
    plant_config["plant"]["simulation"]["nl_solver_options"]["rtol"] = 1e-12
    plant_config["plant"]["simulation"]["nl_solver_options"].update({"debug_print": True})
    config = {
        "technology_config": example_folder / "tech_config.yaml",
        "driver_config": example_folder / "driver_config.yaml",
        "plant_config": plant_config,
    }

    h2i = H2IntegrateModel(config)
    with subtests.test("cyclic connections"):
        assert h2i._has_cycles

    with subtests.test("solver options are updated"):
        assert h2i.plant.nonlinear_solver.options["iprint"] == 0, "iprint"
        assert h2i.plant.nonlinear_solver.options["rtol"] == 1e-12, "rtol"
        assert h2i.plant.nonlinear_solver.options["debug_print"] is True, "debug_print"
        assert h2i.plant.nonlinear_solver.options["atol"] == 1e-10, "atol default"
        assert h2i.plant.nonlinear_solver.options["maxiter"] == 10, "maxiter default"

    plant_config["plant"]["simulation"]["nl_solver_options"].update(
        {"solver_option_kwargs": {"rtol": 1e-12}}
    )
    with pytest.raises(AttributeError) as excinfo:
        h2i = H2IntegrateModel(config)
    err = str(excinfo.value)
    assert "Duplicated definition of solver option(s): ['rtol']" in err


@pytest.mark.unit
@pytest.mark.parametrize(
    "example_folder,resource_example_folder", [("35_system_level_control/yes_hydrogen", None)]
)
@pytest.mark.parametrize("old_options", [{}, {"max_iter": 47, "convergence_tolerance": 0.001}])
def test_legacy_slc_solver_options_rejected(temp_copy_of_example, old_options):
    example_folder = temp_copy_of_example
    plant_config = load_yaml(example_folder / "plant_config.yaml")
    plant_config["system_level_control"]["solver_options"] = old_options

    with pytest.raises(
        ValueError, match=r"system_level_control\.solver_options.*nl_solver_options"
    ):
        plant_config = load_plant_yaml(plant_config)
