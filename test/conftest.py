"""
Pytest configuration file.
"""

import os
import shutil

import pytest

from h2integrate import EXAMPLE_DIR, INTEGRATION_TEST_DIR
from h2integrate.resource.utilities.nlr_developer_api_keys import get_nlr_developer_api_credential


def pytest_sessionstart(session):
    initial_om_report_setting = os.getenv("OPENMDAO_REPORTS")
    if initial_om_report_setting is not None:
        os.environ["TMP_OPENMDAO_REPORTS"] = initial_om_report_setting

    os.environ["OPENMDAO_REPORTS"] = "none"

    # Set RESOURCE_DIR to None so pulls example files from default DIR
    initial_resource_dir = os.getenv("RESOURCE_DIR")
    # if user provided a resource directory, save it to a temp variable
    # this allows tests to run as expected while not causing
    # unexpected behavior afterwards
    if initial_resource_dir is not None:
        os.environ["TEMP_RESOURCE_DIR"] = f"{initial_resource_dir}"

    os.environ.pop("RESOURCE_DIR", None)

    # If the user provided an NLR_API_KEY, save it to a temp variable
    if (initial_nlr_api_key := os.getenv("NLR_API_KEY")) is not None:
        os.environ["TEMP_NLR_API_KEY"] = f"{initial_nlr_api_key}"

    # Set a dummy API key
    os.environ["NLR_API_KEY"] = "a" * 40
    _ = get_nlr_developer_api_credential(which="key", set_vars=True)


def pytest_sessionfinish(session, exitstatus):
    # if user provided a resource directory, load it from the temp variable
    # and reset the original environment variable
    # this prevents unexpected behavior after running tests

    user_dir = os.getenv("TEMP_RESOURCE_DIR")
    if user_dir is not None:
        os.environ["RESOURCE_DIR"] = user_dir
    os.environ.pop("TEMP_RESOURCE_DIR", None)

    # if the user provided an nlr_api_key, load it from the temp variable
    # and reset the original environment variable to prevent unexpected
    # behavior after running tests
    if (user_api_key := os.getenv("TEMP_NLR_API_KEY")) is not None:
        os.environ["NLR_API_KEY"] = user_api_key
    os.environ.pop("TEMP_NLR_API_KEY", None)

    initial_om_report_setting = os.getenv("TMP_OPENMDAO_REPORTS")
    if initial_om_report_setting is not None:
        os.environ["OPENMDAO_REPORTS"] = initial_om_report_setting
    os.environ.pop("TMP_OPENMDAO_REPORTS", None)


def pytest_collection_modifyitems(config, items):
    """Enforce the usage marking tests as either unit, regression, integration, hpc, or examples
    tests. This method will need to be imported into all subsequent ``contest.py`` files.
    """
    test_types = {"unit", "regression", "integration", "hpc", "examples"}
    missing_type_mark = [
        f"{item.path}::{item.name}"
        for item in items
        if not test_types.intersection([el.name for el in item.iter_markers()])
    ]
    if missing_type_mark:
        errors = "\n".join(missing_type_mark)
        msg = (
            "The following tests must be marked as either 'unit', 'regression', "
            f"'integration', 'hpc', or 'examples' tests using `@pytest.mark.<test-type>`:\n{errors}"
        )
        raise pytest.UsageError(msg)


@pytest.fixture(scope="function")
def temp_dir(tmp_path_factory):
    """Temp directory for YAML outputs."""
    temp_dir = tmp_path_factory.mktemp("temp_dir")
    yield temp_dir


@pytest.fixture(scope="module")
def temp_dir_module(tmp_path_factory):
    """Temp directory for YAML outputs."""
    temp_dir = tmp_path_factory.mktemp("temp_dir")
    yield temp_dir


@pytest.fixture(scope="function")
def temp_copy_of_example(temp_dir, example_folder, resource_example_folder, monkeypatch):
    original = EXAMPLE_DIR / example_folder
    shutil.copytree(original, temp_dir / example_folder, dirs_exist_ok=True)
    if resource_example_folder is not None:
        secondary = EXAMPLE_DIR / resource_example_folder
        shutil.copytree(secondary, temp_dir / resource_example_folder, dirs_exist_ok=True)
    monkeypatch.chdir(temp_dir / example_folder)
    return temp_dir / example_folder


@pytest.fixture(scope="function")
def temp_copy_of_integration_data(temp_dir, data_folder, resource_data_folder, monkeypatch):
    original = INTEGRATION_TEST_DIR / data_folder
    shutil.copytree(original, temp_dir / data_folder, dirs_exist_ok=True)
    if resource_data_folder is not None:
        secondary = EXAMPLE_DIR / resource_data_folder
        shutil.copytree(secondary, temp_dir / resource_data_folder, dirs_exist_ok=True)
    monkeypatch.chdir(temp_dir / data_folder)
    return temp_dir / data_folder


@pytest.fixture(scope="function")
def temp_copy_of_example_module_scope(
    temp_dir_module, example_folder, resource_example_folder, monkeypatch
):
    original = EXAMPLE_DIR / example_folder
    shutil.copytree(original, temp_dir_module / example_folder, dirs_exist_ok=True)
    if resource_example_folder is not None:
        secondary = EXAMPLE_DIR / resource_example_folder
        shutil.copytree(secondary, temp_dir_module / resource_example_folder, dirs_exist_ok=True)
    monkeypatch.chdir(temp_dir_module / example_folder)
    return temp_dir_module / example_folder
