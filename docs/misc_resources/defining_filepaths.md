# Specifying Filepaths in H2I

You can specify filepaths in H2I in several ways. The `find_file()` method used in H2I searches for files in this order:

1. With respect to a specified root folder
2. With respect to the current working directory (cwd)
3. With respect to the H2Integrate package root. This folder includes subdirectories of `examples`, `resource_files`, `docs` and `h2integrate`.
4. As an absolute filepath

## Main Input Files

The main input files to H2Integrate (`plant_config`, `tech_config` and `driver_config`) are defined in a top-level config file. In many examples, these files live in the same folder as the python run script.

The main input files are searched for in H2I in the following order (with examples):

1. Relative to the folder containing the top-level config file, e.g.:

    ```yaml
    plant_config: "plant_config.yaml"
    technology_config: "tech_config.yaml"
    driver_config: "driver_config.yaml"
    ```

2. Relative to the current working directory (suppose our cwd is `examples/getting_started/`):

    ```yaml
    plant_config: "wind_solar_electrolyzer/plant_config.yaml"
    technology_config: "wind_solar_electrolyzer/tech_config.yaml"
    driver_config: "wind_solar_electrolyzer/driver_config.yaml"
    ```

3. Relative to the H2Integrate root directory:

    ```yaml
    plant_config: "examples/getting_started/wind_solar_electrolyzer/plant_config.yaml"
    technology_config: "examples/getting_started/wind_solar_electrolyzer/tech_config.yaml"
    driver_config: "examples/getting_started/wind_solar_electrolyzer/driver_config.yaml"
    ```

4. As an absolute filepath:

    ```yaml
    plant_config: "/Users/myname/H2Integrate/examples/getting_started/wind_solar_electrolyzer/plant_config.yaml"
    technology_config: "/Users/myname/H2Integrate/examples/getting_started/wind_solar_electrolyzer/tech_config.yaml"
    driver_config: "/Users/myname/H2Integrate/examples/getting_started/wind_solar_electrolyzer/driver_config.yaml"
    ```

> **Note:** If none of the search methods find a single matching file (search methods find multiple files with matching names or no files with a matching name), H2I will raise an error. A filepath is only returned if exactly one matching file is found for a given search method.

## Recommendations

1. Change your current working directory to the folder containing your input files. This is how most examples are setup.

    ```bash
    cd examples/getting_started/
    python run_wind_solar_electrolyzer.py
    ```

2. Specify full filepaths instead of relative filepaths.
3. Use unique filenames if specifying filepaths relative to the H2Integrate package root.
4. Check the filepaths are correct:

    ```python
    model = H2IntegrateModel(Path.cwd() / "wind_solar_electrolyzer/wind_solar_electrolyzer.yaml")
    print(f"Driver config file: {model.driver_config_path}")
    print(f"Tech config file: {model.tech_config_path}")
    print(f"Plant config file: {model.plant_config_path}")
    ```
