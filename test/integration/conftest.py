import os
import shutil

import pytest

from h2integrate import ROOT_DIR
from h2integrate.resource.utilities.nlr_developer_api_keys import get_nlr_developer_api_credential

# ruff: disable[F401]
from test.conftest import (
    temp_dir,
    temp_dir_module,
    temp_copy_of_example,
    pytest_collection_modifyitems,
    temp_copy_of_example_module_scope,
)


# ruff: enable[F401]


@pytest.fixture(scope="function")
def temp_copy_of_data(temp_dir, data_folder, resource_data_folder, monkeypatch):  # noqa: F811
    source_parent = ROOT_DIR.parent / "test/integration"
    original = source_parent / data_folder
    shutil.copytree(original, temp_dir / data_folder, dirs_exist_ok=True)
    if resource_data_folder is not None:
        secondary = source_parent / data_folder
        shutil.copytree(secondary, temp_dir / resource_data_folder, dirs_exist_ok=True)
    monkeypatch.chdir(temp_dir / data_folder)
    return temp_dir / data_folder


def pytest_sessionstart(session):
    initial_om_report_setting = os.getenv("OPENMDAO_REPORTS")
    if initial_om_report_setting is not None:
        os.environ["TMP_OPENMDAO_REPORTS"] = initial_om_report_setting

    os.environ["OPENMDAO_REPORTS"] = "none"

    # NOTE: the rest of this function is required so that test_utilities.py
    # does not mess with a user's environment

    # if user provided a resource directory, save it to a temp variable
    # this allows tests to run as expected while not causing
    # unexpected behavior afterwards
    if (initial_resource_dir := os.getenv("RESOURCE_DIR")) is not None:
        os.environ["TEMP_RESOURCE_DIR"] = f"{initial_resource_dir}"

    # Set RESOURCE_DIR to None so pulls example files from default DIR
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
    if (user_dir := os.getenv("TEMP_RESOURCE_DIR")) is not None:
        os.environ["RESOURCE_DIR"] = user_dir
    os.environ.pop("TEMP_RESOURCE_DIR", None)

    # if the user provided an nlr_api_key, load it from the temp variable
    # and reset the original environment variable to prevent unexpected
    # behavior after running tests
    if (user_api_key := os.getenv("TEMP_NLR_API_KEY")) is not None:
        os.environ["NLR_API_KEY"] = user_api_key
    os.environ.pop("TEMP_NLR_API_KEY", None)

    # NOTE: the above code is required so that test_utilities.py does
    # not mess with a user's environment

    initial_om_report_setting = os.getenv("TMP_OPENMDAO_REPORTS")
    if initial_om_report_setting is not None:
        os.environ["OPENMDAO_REPORTS"] = initial_om_report_setting
    os.environ.pop("TMP_OPENMDAO_REPORTS", None)
