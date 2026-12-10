import re
import csv
import copy
from pathlib import Path
from functools import partial, update_wrapper

import yaml
import ruamel.yaml as ry
from yaml.nodes import ScalarNode
from yaml.composer import Composer
from yaml.resolver import BaseResolver

from h2integrate import ROOT_DIR, RESOURCE_DEFAULT_DIR, FEEDSTOCK_DEFAULT_DIR
from h2integrate.core.env_tools import get_environment_variables
from h2integrate.core.dict_utils import remove_numpy, dict_to_yaml_formatting


def get_path(path: str | Path) -> Path:
    """
    Convert a string or Path object to an absolute Path object, prioritizing different locations.

    This function attempts to find the existence of a path in the following order:
    1. As an absolute path.
    2. Relative to the current working directory.
    3. Relative to the H2Integrate package.

    Args:
        path (str | Path): The input path, either as a string or a Path object.

    Raises:
        FileNotFoundError: If the path is not found in any of the locations.

    Returns:
        Path: The absolute path to the file.
    """
    # Store the original path for reference in error messages.
    original_path = path

    # If the input is a string, convert it to a Path object.
    if isinstance(path, str):
        path = Path(path)

    # Check if the path exists as an absolute path.
    if path.exists():
        return path.absolute()

    # If not, try finding the path relative to the current working directory.
    relative_path = Path.cwd() / path
    path = relative_path

    # If the path still doesn't exist, attempt to find it relative to the H2Integrate package.
    if path.exists():
        return path.absolute()

    # Determine the path relative to the H2Integrate package.
    h2i_based_path = ROOT_DIR.parent / Path(original_path)

    path = h2i_based_path

    if path.exists():
        return path.absolute()

    # If the path still doesn't exist in any of the prioritized locations, raise an error.
    raise FileNotFoundError(
        f"File not found in absolute path: {original_path}, relative path: "
        f"{relative_path}, or H2Integrate-based path: "
        f"{h2i_based_path}"
    )


def find_file(filename: str | Path, root_folder: str | Path | None = None):
    """
    This function attempts to find a filepath matching `filename` from a variety of locations
    in the following order:

    1. Relative to the root_folder (if provided)
    2. Relative to the current working directory.
    3. Relative to the H2Integrate package.
    4. As an absolute path if `filename` is already absolute

    Args:
        filename (str | Path): Input filepath
        root_folder (str | Path, optional): Root directory to search for filename in.
            Defaults to None.

    Raises:
        FileNotFoundError: If the path is not found in any of the locations.

    Returns:
        Path: The absolute path to the file.
    """

    # 1. check for file in the root directory
    files = []
    if root_folder is not None:
        root_folder = Path(root_folder)
        # if the file exists in the root directory, return full path
        if Path(root_folder, filename).exists():
            return Path(root_folder, filename).absolute()

        # check for files within root directory
        files = list(Path(root_folder).glob(f"**/{filename}"))

        if len(files) == 1:
            return files[0].absolute()
        if len(files) > 1:
            raise FileNotFoundError(
                f"Found {len(files)} files in the root directory ({root_folder}) that have "
                f"filename {filename}"
            )

        filename_no_rel = "/".join(
            p
            for p in Path(root_folder, filename).resolve(strict=False).parts
            if p not in Path(root_folder).parts
        )
        files = list(Path(root_folder).glob(f"**/{filename_no_rel}"))
        if len(files) == 1:
            return files[0].absolute()

    # 2. check for file relative to the current working directory
    files_cwd = list(Path.cwd().glob(f"**/{filename}"))
    if len(files_cwd) == 1:
        return files_cwd[0].absolute()

    # 3. check for file relative to the H2Integrate package root
    files_h2i = list(ROOT_DIR.parent.glob(f"**/{filename}"))
    files_h2i = [file for file in files_h2i if "build" not in file.parts]
    if len(files_h2i) == 1:
        return files_h2i[0].absolute()

    # 4. check for as absolute path
    if Path(filename).is_absolute():
        return Path(filename)

    if len(files_cwd) == 0 and len(files_h2i) == 0:
        raise FileNotFoundError(
            f"Did not find any files matching {filename} in the current working directory "
            f"{Path.cwd()} or relative to the H2Integrate package {ROOT_DIR.parent}"
        )
    if root_folder is not None and len(files) == 0:
        raise FileNotFoundError(
            f"Did not find any files matching {filename} in the current working directory "
            f"{Path.cwd()}, relative to the H2Integrate package {ROOT_DIR.parent}, or relative to "
            f"the root directory {root_folder}."
        )
    raise ValueError(
        f"Cannot find unique file for {filename}: found {len(files_cwd)} files relative to cwd, "
        f"{len(files_h2i)} files relative to H2Integrate root directory, "
        f"{len(files)} files relative to the root folder."
    )


def load_component_config(config_value, config_path, validator_func):
    """Load and validate an embedded or file-based component configuration.

    Args:
        config_value (dict | str | Path): Embedded configuration or configuration path.
        config_path (Path | None): Path to the main configuration file, when available.
        validator_func (callable): Function used to load and validate the configuration.

    Returns:
        tuple: Validated configuration, resolved file path, and its parent directory.
    """
    if isinstance(config_value, dict):
        return validator_func(config_value), None, None

    file_path = (
        get_path(config_value)
        if config_path is None
        else find_file(config_value, config_path.parent)
    )
    return validator_func(file_path), file_path, file_path.parent


class DuplicateKeyError(Exception):
    """Exception raised when a duplicate YAML key is found.

    Args:
        message (:obj:str): The duplicate key error message to be displayed.
    """

    def __init__(self, message):
        self.message = message
        super().__init__(self.message)


class Loader(yaml.SafeLoader):
    def __init__(self, stream):
        # root is the parent directory of the parent yaml file
        self._root = get_path(Path(stream.name).parent)

        super().__init__(stream)

    def include(self, node):
        filename = find_file(node.value, self._root)

        return load_yaml(filename)

    def compose_node(self, parent, index):
        """Custom implementation to include line numbers that account for all lines, including
        blank spaces that align with user anticipated 1-indexing.
        """
        line = self.line
        node = Composer.compose_node(self, parent, index)
        node.__line__ = line + 1
        return node

    def construct_mapping(self, node, deep=False):
        """Hooks into the ``yaml.SafeLoader.construct_mapping`` routine to create line number
        mappings for all keys and values, which enables duplicate key error handling.

        Two copies of node are created to avoid errors when run through the validation schema as
        the ``__line__{key}`` and ``__line__`` keys in the key and value nodes are not represented
        by the schema, and therefore raise an error during validation.
        """
        # A shallow copy with a new value list is enough to keep the shadow nodes out of ``node``;
        # a deep copy is very slow for mappings that contain long sequences
        numbered_node = copy.copy(node)
        numbered_node.value = list(node.value)
        numbered_nodes = []
        for key_node, _ in numbered_node.value:
            shadow_key_node = ScalarNode(
                tag=BaseResolver.DEFAULT_SCALAR_TAG, value="__line__" + key_node.value
            )
            shadow_value_node = ScalarNode(
                tag=BaseResolver.DEFAULT_SCALAR_TAG, value=key_node.__line__
            )
            numbered_nodes.append((shadow_key_node, shadow_value_node))

        numbered_node.value += numbered_nodes
        mapping = self.check_duplicate_keys(numbered_node, node, deep)
        return mapping

    def check_duplicate_keys(self, numbered_node, node, deep=False):
        """Raises an error for duplicate keys and calls the ``SafeLoader.construct_mapping()``
        routine to create the final dictionary mappings.
        """
        unique_keys = set()
        for key_node, _ in numbered_node.value:
            if ":merge" in key_node.tag:
                continue
            key = self.construct_object(key_node, deep=deep)
            if key in unique_keys:
                raise DuplicateKeyError(f"Duplicate '{key}' key found at line {key_node.__line__}.")
            unique_keys.add(key)

        mapping = super().construct_mapping(node, deep)
        return mapping


Loader.add_constructor("!include", Loader.include)


def load_yaml(filename, loader=Loader) -> dict:
    if isinstance(filename, dict):
        return filename  # filename already yaml dict
    with Path.open(filename) as fid:
        try:
            return yaml.load(fid, loader)
        except DuplicateKeyError as e:
            raise ValueError(f"Duplicate key found in {filename}: {e.message}") from e


def write_yaml(
    instance: dict, foutput: str, convert_np: bool = True, check_formatting: bool = False
) -> None:
    """
    Writes a dictionary to a YAML file using the ruamel.yaml library.

    Args:
        instance (dict): Dictionary to be written to the YAML file.
        foutput (str): Path to the output YAML file.
        convert_np (bool): Whether to convert numpy objects to simple types. Defaults to True.
        check_formatting (bool): Whether to check formatting to convert numpy arrays to lists.
            Defaults to False.

    Returns:
        None
    """

    if convert_np:
        instance = remove_numpy(instance)
    if check_formatting:
        instance = dict_to_yaml_formatting(instance)
    # Write yaml with updated values
    yaml = ry.YAML()
    yaml.default_flow_style = None
    yaml.width = float("inf")
    yaml.indent(mapping=4, sequence=6, offset=3)
    yaml.allow_unicode = False
    with Path(foutput).open("w", encoding="utf-8") as f:
        yaml.dump(instance, f)


def write_readable_yaml(instance: dict, foutput: str | Path):
    """
    Writes a dictionary to a YAML file using the yaml library.

    Args:
        instance (dict): Dictionary to be written to the YAML file.
        foutput (str | Path): Path to the output YAML file.

    Returns:
        None
    """
    instance = dict_to_yaml_formatting(instance)

    with Path(foutput).open("w", encoding="utf-8") as f:
        yaml.dump(instance, f, sort_keys=False, encoding=None, default_flow_style=False)


def make_unique_case_name(folder, proposed_fname, fext):
    """Generate a filename that does not already exist in a user-defined folder.

    Args:
        folder (str | Path): directory that a file is expected to be created in.
        proposed_fname (str): filename (with extension) to check for existence and
            to use as the base file description of a new an unique file name.
        fext (str): file extension, such as ".csv", ".sql", ".yaml", etc.

    Returns:
        str: unique filename that does not yet exist in folder.
    """
    if "." not in fext:
        fext = f".{fext}"

    # if file(s) exist with the same base name, make a new unique filename
    file_base = proposed_fname.split(fext)[0]
    existing_files = [f for f in Path(folder).glob(f"**/*{fext}") if file_base in f.name]
    if len(existing_files) == 0:
        return proposed_fname

    # get past numbers that were used to make unique files by matching
    # filenames against the file base name followed by a number
    past_numbers = [
        int(re.findall(f"{file_base}[0-9]+", str(fname))[0].split(file_base)[-1])
        for fname in existing_files
        if len(re.findall(f"{file_base}[0-9]+", str(fname))) > 0
    ]

    if len(past_numbers) > 0:
        # if multiple files have the same basename followed by a number,
        # take the maximum unique number and add one
        unique_number = int(max(past_numbers) + 1)
        return f"{file_base}{unique_number}{fext}"
    else:
        # if no files have the same basename followed by a number,
        # but do have the same basename, then add a zero to the file basename
        return f"{file_base}0{fext}"


def check_file_format_for_csv_generator(
    csv_fpath, driver_config, check_only=True, overwrite_file=False
):
    """Check csv file format for the csv file used for the CSVGenerator generator.

    Note:
        Future development could include further checking the values within the rows
        of the csv file and more rigorous checking of columns with empty headers.

    Args:
        csv_fpath (str | Path): filepath to csv file used for 'csvgen' generator.
        driver_config (dict): driver configuration dictionary
        check_only (bool, optional): If True, only check if file is error-free and return a boolean.
          If False, also create a valid csv file if errors are found in the original csv file.
          Defaults to True.
        overwrite_file (bool, optional): If True, overwrites the input csv file with possible errors
            removed. If False, writes a new csv file with a unique name. Only used if check_only is
            False. Defaults to False.

    Raises:
        ValueError: If there are errors in the csv file beyond general formatting errors.

    Returns:
        bool | Path: returns a boolean if check_only is True, or a Path object is check_only is
            False. If check_only is True, returns True if the file appears error-free or False
            if errors are found. If check_only is False, returns the filepath of the new csv
            file that should not have errors.
    """
    design_vars = []
    for technology, variables in driver_config["design_variables"].items():
        for key, value in variables.items():
            if value["flag"]:
                design_var = f"{technology}.{key}"
                design_vars.append(design_var)

    name_map = {}

    # below is how OpenMDAO loads in the csv file and searches for invalid variables
    with Path(csv_fpath).open() as f:
        # map header names to absolute names if necessary
        names = re.sub(" ", "", f.readline()).strip().split(",")
        name_map = {name: name for name in names if name in design_vars}

    # make list of invalid design variables (which may be formatting issues)
    invalid_desvars = [name for name in names if name not in name_map]

    if check_only:
        if len(invalid_desvars) == 0:
            return True  # no invalid design variables
        else:
            return False  # found formatting issues/invalid design variables

    if len(invalid_desvars) == 0:  # didn't find errors
        return csv_fpath

    file_txt_to_remove = []
    remove_index = False

    for invalid_var in invalid_desvars:
        if invalid_var != "":
            # check if any invalid variables contain a design variable name
            # this could occur if "invisible" characters are attached to the column name
            contains_dvar = [d for d in design_vars if d in invalid_var]
            if len(contains_dvar) == 1:
                # only one column contains the design variable, but has formatting issue
                txt_to_remove = [
                    rm_txt for rm_txt in invalid_var.split(contains_dvar[0]) if rm_txt != ""
                ]
                file_txt_to_remove.extend(txt_to_remove)

            if len(contains_dvar) > 1:
                # duplicate definitions of the design variable
                msg = (
                    f"{invalid_var} is does not match a unique design variable. The design "
                    f"variables defined in the driver_config file are {design_vars}."
                    f" Please check the csv file {csv_fpath} to only have one column per "
                    "design variable included in the driver config file."
                )
                raise ValueError(msg)

            if len(contains_dvar) == 0:
                # the invalid_desvar column has a variable that isnt a design variable
                msg = (
                    f"{invalid_var} is an invalid design variable. The design "
                    f"variables defined in the driver_config file are {design_vars}."
                    f" Please check the csv file {csv_fpath} to only have the design "
                    "variables included in the driver config file."
                )
                raise ValueError(msg)

        else:
            # theres an empty index column, with a column name of ""
            remove_index = True
            with Path(csv_fpath).open() as f:
                reader = csv.DictReader(f)
                index_col = [i for i, n in enumerate(reader.fieldnames) if n == ""]

    original_file = Path(csv_fpath).open()
    lines = original_file.readlines()
    original_file.close()
    for f_remove in file_txt_to_remove:
        # remove characters that cause formatting issues
        lines = [line.replace(f_remove, "") for line in lines]
    if remove_index:
        # remove the columns that are index columns
        lines = [
            ",".join(lp for li, lp in enumerate(line.split(",")) if li not in index_col)
            for line in lines
        ]

    if not overwrite_file:
        # create a new file name with the same basename as the input csv file
        dirname = Path(csv_fpath).absolute().parent
        fname = Path(csv_fpath).name
        new_fname = make_unique_case_name(dirname, fname, ".csv")
        new_fpath = dirname / new_fname
    else:
        # use the same filepath as the csv file and overwrite it
        new_fpath = Path(csv_fpath).absolute()

    # join the separate lines into one string
    txt = "".join(line for line in lines)
    new_file = Path(new_fpath).open(mode="w+")

    # save the reformatted lines to the file
    new_file.write(txt)
    new_file.close()

    return new_fpath


def check_data_dir(data_type: str, data_dir: str | None = None, data_subdir: str | None = None):
    """Checks for a folder to contain data files (e.g. resource data files), or creates
    one if necessary. If :py:attr:`data_dir` is input, the logic is as follows:

    1) Check that :py:attr:`data_dir` exists, if it doesn't, then create a folder.

        Note: If data_dir is a relative filepath, it is assumed relative to the
        current working directory.

    2) If :py:attr:`data_subdir` is None, then return the full path :py:attr:`data_dir`.
        Otherwise, calls this function again with

        >>> check_data_dir(data_dir=str(data_dir / data_subdir))

    If :py:attr:`data_dir` is not input, the logic is as follows:

    3) Check for an environment variable named using an upper case :py:attr:`data_type`
        followed by ``_DIR``, such as ``"RESOURCE_DIR"`` or ``"FEEDSTOCK_DIR"``. If this
        environment variable exists, follow the logic in Steps 1-2.

    4) Use :py:attr:`data_type`'s default :py:attr:`data_dir` as the :py:attr:`data_dir` and follow
        the logic in Steps 1-2.

    Args:
        data_dir (Path | str, optional): Path of directory that has the :py:attr:`data_type` files.
            Defaults to None.
        data_subdir (str, optional): folder name within :py:attr:`data_dir`. Defaults to None.

    Returns:
        Path: valid directory to save or load :py:attr:`data_type` files.
    """
    data_type_map = {
        "resource": RESOURCE_DEFAULT_DIR,
        "feedstock": FEEDSTOCK_DEFAULT_DIR,
    }
    if not isinstance(data_type, str):
        raise TypeError(f"`data_type` should be one of: {', '.join(data_type_map)}.")

    data_type = data_type.lower()
    if (default_dir := data_type_map.get(data_type)) is None:
        raise ValueError(f"`data_type` should be one of: {', '.join(data_type_map)}.")

    # check for user-provided resource data_dir
    if data_dir is not None:
        if not Path(data_dir).is_dir():
            Path.mkdir(data_dir, exist_ok=True, parents=True)
        if data_subdir is None:
            return Path(data_dir).absolute()
        full_dir = Path(data_dir) / data_subdir
        full_dir = check_data_dir(data_type=data_type, data_dir=full_dir)
        return full_dir.absolute()

    # Check for user-defined environment variable with resource data_subdir
    data_env_vars = get_environment_variables(f"{data_type.upper()}_DIR")
    data_dir = data_env_vars.get(f"{data_type.upper()}_DIR")
    if data_dir is not None:
        if not Path(data_dir).is_dir():
            Path.mkdir(data_dir, parents=True, exist_ok=True)
        if data_subdir is None:
            return Path(data_dir).absolute()
        full_dir = Path(data_dir) / data_subdir
        full_dir = check_data_dir(data_type=data_type, data_dir=full_dir)
        return full_dir.absolute()

    # use default resource directory
    if data_subdir is None:
        return default_dir
    full_dir = default_dir / data_subdir
    full_dir = check_data_dir(data_type=data_type, data_dir=full_dir)
    return full_dir.absolute()


# Convenience wrappers to support existing default data directories
check_resource_dir = partial(check_data_dir, data_type="resource")
update_wrapper(check_resource_dir, check_data_dir)

check_feedstock_dir = partial(check_data_dir, data_type="feedstock")
update_wrapper(check_feedstock_dir, check_data_dir)


import os
from contextlib import contextmanager


@contextmanager
def temp_chdir(path: str | Path):
    """Set :py:attr:`path` as the new working directory within a context.

    Args:
        path (str | Path): Target directory for the new working directory.

    Yields:
        None
    """

    original = Path().absolute()
    try:
        os.chdir(path)
        yield
    finally:
        os.chdir(original)
