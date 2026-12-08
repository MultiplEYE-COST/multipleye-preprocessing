import logging
import re
from pathlib import Path

import pytest
import yaml

from preprocessing.config import TEMPLATE_RELATIVE_PATH


@pytest.fixture
def settings_obj():
    from preprocessing.config import Settings

    return Settings()


@pytest.mark.parametrize(
    "attr, expected",
    [
        ("INCLUDE_PILOTS", False),
        ("DEVELOPMENT", False),
        ("EXPECTED_SAMPLING_RATE_HZ", 1000),
        ("FIXATION", "fixation"),
        ("SACCADE", "saccade"),
        ("ASC_FOLDER", Path("asc/")),
        ("FORCE_RECONVERT_ASC", False),
        ("RUN_FIXATION_CORRECTION", True),
        ("SANITY_CHECKS_FOLDER", Path("sanity_checks/")),
        ("METADATA_FOLDER", Path("metadata/")),
        ("DETECTION_EYE", "auto"),
        ("DATA_LOSS_MISSINGNESS_COLUMN", "pixel"),
        ("FIXATION_METHOD", "ivt"),
        ("FIXATION_MINIMUM_DURATION_MS", 100),
        ("FIXATION_VELOCITY_THRESHOLD", 20.0),
        ("FIXATION_DISPERSION_THRESHOLD", 1.0),
        ("FIXATION_INCLUDE_NAN", False),
        ("SACCADE_METHOD", "microsaccades"),
        ("SACCADE_MINIMUM_DURATION", 6),
        ("SACCADE_THRESHOLD", "engbert2015"),
        ("SACCADE_THRESHOLD_FACTOR", 6.0),
        ("SACCADE_MINIMUM_THRESHOLD", 1e-10),
        ("SACCADE_INCLUDE_NAN", False),
        ("VELOCITY_ESTIMATION_METHOD", "savitzky_golay"),
        ("VELOCITY_SMOOTHING_WINDOW_MS", 50),
        ("VELOCITY_POLYNOMIAL_DEGREE", 2),
        ("VELOCITY_PADDING", "nearest"),
        ("UOA_LEVEL", "white-space delimited"),
    ],
)
def test_settings_default_values(settings_obj, attr, expected):
    """Test that settings have expected default values."""
    assert getattr(settings_obj, attr) == expected


@pytest.mark.parametrize(
    "attr, value, expected_log",
    [
        (
            "DATA_COLLECTION_NAME",
            "NEW_VAL",
            "Changing setting DATA_COLLECTION_NAME: None -> NEW_VAL",
        ),
        ("INCLUDE_PILOTS", True, "Changing setting INCLUDE_PILOTS: False -> True"),
        ("NEW_ATTR", 42, "Setting new attribute NEW_ATTR: 42"),
    ],
)
def test_settings_direct_set_logging(settings_obj, caplog, attr, value, expected_log):
    """Test that setting attributes directly logs the changes."""
    settings_obj._loaded = True  # Avoid auto-loading
    with caplog.at_level(logging.DEBUG):
        setattr(settings_obj, attr, value)

    assert expected_log in caplog.text


def test_settings_setup_logging(settings_obj, tmp_path):
    """Test that setup_logging configures handlers correctly."""
    log_file = tmp_path / "test.log"
    settings_obj.CONSOLE_LOG_LEVEL = "ERROR"
    settings_obj.FILE_LOG_LEVEL = "DEBUG"
    settings_obj.setup_logging(log_file=log_file)

    logger = logging.getLogger("preprocessing")
    handlers = logger.handlers
    assert len(handlers) == 2

    stream_handler = next(h for h in handlers if isinstance(h, logging.StreamHandler))
    file_handler = next(h for h in handlers if isinstance(h, logging.FileHandler))

    assert stream_handler.level == logging.ERROR
    assert file_handler.level == logging.DEBUG
    assert str(file_handler.baseFilename) == str(log_file.resolve())


@pytest.mark.parametrize(
    "update_dict, expected_logs",
    [
        (
            {"data_collection_name": "ME_TEST"},
            ["Changing setting DATA_COLLECTION_NAME: None -> ME_TEST"],
        ),
        ({"include_pilots": True}, ["Changing setting INCLUDE_PILOTS: False -> True"]),
        ({"NEW_SETTING": 123}, ["Setting new attribute NEW_SETTING: 123"]),
    ],
)
def test_settings_update_logging(settings_obj, caplog, update_dict, expected_logs):
    """Test that updating settings logs the changes correctly."""
    settings_obj._loaded = True  # Avoid auto-loading
    with caplog.at_level(logging.DEBUG):
        settings_obj.update(update_dict)

    for log_msg in expected_logs:
        assert log_msg in caplog.text


@pytest.mark.parametrize(
    "config_data",
    [
        {
            "data_collection_name": "ME_EN_UK_LON_LAB1_2025",
            "expected_sampling_rate_hz": 500,
        },
    ],
)
def test_settings_load_from_yaml_logging(settings_obj, caplog, tmp_path, config_data):
    """Test that loading from YAML logs the path and changes."""
    config_file = tmp_path / "test_config.yaml"
    with open(config_file, "w") as f:
        yaml.dump(config_data, f)

    with caplog.at_level(logging.DEBUG):
        settings_obj.load(path=config_file)

    assert f"Loading config from: {config_file.resolve()}" in caplog.text
    assert (
        "Changing setting DATA_COLLECTION_NAME: None -> ME_EN_UK_LON_LAB1_2025"
        in caplog.text
    )
    assert "Changing setting EXPECTED_SAMPLING_RATE_HZ: 1000 -> 500" in caplog.text


@pytest.mark.parametrize(
    "update_dict, attr, expected",
    [
        ({"data_collection_name": "ME_TEST"}, "DATA_COLLECTION_NAME", "ME_TEST"),
        ({"include_pilots": True}, "INCLUDE_PILOTS", True),
        ({"EXPECTED_SAMPLING_RATE_HZ": 500}, "EXPECTED_SAMPLING_RATE_HZ", 500),
        (
            {"saccade_minimum_threshold": "1e-10"},
            "SACCADE_MINIMUM_THRESHOLD",
            1e-10,
        ),
        (
            {"fixation_velocity_threshold": "20.5"},
            "FIXATION_VELOCITY_THRESHOLD",
            20.5,
        ),
    ],
)
def test_settings_update(settings_obj, update_dict, attr, expected):
    """Test updating settings from a dictionary."""
    settings_obj.update(update_dict)
    assert getattr(settings_obj, attr) == expected


def test_template_scientific_notation_is_float(settings_obj):
    """The template uses float syntax for the saccade minimum threshold."""
    template = settings_obj._repo_root / TEMPLATE_RELATIVE_PATH
    values = yaml.safe_load(template.read_text(encoding="utf-8"))

    assert isinstance(values["saccade_minimum_threshold"], float)


@pytest.mark.parametrize(
    "block, attr, expected",
    [
        ({"node_id": "german"}, "LANGUAGE_NODE_ID", "german"),
        ({"node_path": "a/b/c"}, "LANGUAGE_TREE_PATH", "a/b/c"),
        ({"node_label": "German"}, "LANGUAGE_NODE_LABEL", "German"),
        ({"version": "2026.10"}, "LANGUAGE_TREE_VERSION", "2026.10"),
        ({"hash": "sha256:abc"}, "LANGUAGE_TREE_HASH", "sha256:abc"),
        ({"glottolog_check": False}, "LANGUAGE_TREE_GLOTTOG_CHECK", False),
        (
            {"glottolog_cache": "/tmp/glottolog"},
            "LANGUAGE_TREE_GLOTTOG_CACHE",
            "/tmp/glottolog",
        ),
    ],
)
def test_settings_nested_language_tree_mapping(settings_obj, block, attr, expected):
    """The nested language_tree block maps onto flat settings."""
    settings_obj._loaded = True
    settings_obj.update({"language_tree": block})

    assert getattr(settings_obj, attr) == expected


def test_settings_nested_language_tree_rejects_removed_snapshot(settings_obj):
    settings_obj._loaded = True

    with pytest.raises(TypeError, match="snapshot was removed"):
        settings_obj.update({"language_tree": {"snapshot": "tree.yaml"}})


def test_settings_nested_language_tree_rejects_non_mapping(settings_obj):
    settings_obj._loaded = True

    with pytest.raises(TypeError, match="language_tree config block"):
        settings_obj.update({"language_tree": "not a mapping"})


def test_settings_load_from_yaml(settings_obj, tmp_path):
    """Test loading settings from a YAML file."""
    config_file = tmp_path / "test_config.yaml"
    config_data = {
        "data_collection_name": "ME_EN_UK_LON_LAB1_2025",
        "expected_sampling_rate_hz": 500,
    }
    with open(config_file, "w") as f:
        yaml.dump(config_data, f)

    settings_obj.load(path=config_file)
    assert settings_obj.DATA_COLLECTION_NAME == "ME_EN_UK_LON_LAB1_2025"
    assert settings_obj.EXPECTED_SAMPLING_RATE_HZ == 500


def test_settings_validation_cases(settings_obj):
    """Test that missing required fields or placeholders do not raise errors during initial load."""
    settings_obj._validate()  # Should not raise initially
    settings_obj.DATA_COLLECTION_NAME = "REPLACE_WITH_YOUR_COLLECTION_NAME"
    settings_obj._validate()  # Should also not raise initially


def test_prepare_language_folder_none_error():
    """Test that prepare_language_folder raises a ValueError when name is None and no config."""
    import preprocessing
    from preprocessing.config import Settings
    from preprocessing.scripts.prepare_language_folder import prepare_language_folder

    # Use a fresh settings object without a config file
    s = Settings()
    s._loaded = True  # mock as loaded with no config found

    # Temporarily monkeypatch the global settings
    original_settings = preprocessing.settings
    preprocessing.settings = s
    try:
        with pytest.raises(ValueError, match="data_collection_name is None"):
            prepare_language_folder(None)
    finally:
        preprocessing.settings = original_settings


@pytest.mark.parametrize(
    "name, expected",
    [
        ("LANGUAGE", "EN"),
        ("COUNTRY", "UK"),
        ("CITY", "London"),
        ("LAB", "1"),
        ("YEAR", "2026"),
    ],
)
def test_settings_dynamic_properties(settings_obj, name, expected):
    """Test that dynamic properties are correctly computed."""
    settings_obj.DATA_COLLECTION_NAME = "MultiplEYE_EN_UK_London_1_2026"
    settings_obj._loaded = True  # Prevent auto-loading legacy config

    assert getattr(settings_obj, name) == expected
    assert "MultiplEYE_EN_UK_London_1_2026" in str(settings_obj.DATASET_DIR)


def test_settings_precedence_env_var(tmp_path, monkeypatch):
    """Test that environment variable has precedence over CWD default."""
    from preprocessing.config import Settings

    env_config = tmp_path / "env_config.yaml"
    with open(env_config, "w") as f:
        yaml.dump({"data_collection_name": "ENV_COLLECTION"}, f)

    monkeypatch.setenv("MULTIPLEYE_CONFIG", str(env_config))

    s = Settings()
    s.load()
    assert s.DATA_COLLECTION_NAME == "ENV_COLLECTION"


def test_settings_copies_template_silently(tmp_path, monkeypatch, caplog):
    """Test that missing config copies template silently during load."""
    from preprocessing.config import TEMPLATE_RELATIVE_PATH, Settings

    template_path = Settings()._repo_root / TEMPLATE_RELATIVE_PATH
    template_contents = template_path.read_text(encoding="utf-8")

    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("MULTIPLEYE_CONFIG", raising=False)

    s = Settings()
    with caplog.at_level(logging.ERROR):
        s.load()

    # load() should now be silent
    assert "CONFIGURATION REQUIRED" not in caplog.text
    assert s._is_template_loaded

    copied_path = tmp_path / "multipleye_settings_preprocessing.yaml"
    assert copied_path.exists()
    assert copied_path.read_text(encoding="utf-8") == template_contents

    # Now verify get_config_status_message returns the error
    msg = s.get_config_status_message()
    assert "CONFIGURATION REQUIRED" in msg
    assert str(copied_path) in msg


@pytest.mark.parametrize(
    "folder_name, expected_auto_filled, expected_msg_part",
    [
        (
            "MultiplEYE_DA_DK_Aalborg_1_2026",
            True,
            "The data collection name has been detected as 'MultiplEYE_DA_DK_Aalborg_1_2026'",
        ),
        (
            "Invalid_Folder_Name",
            False,
            "A template has been created for you at:",
        ),
    ],
)
def test_settings_template_auto_fill_behavior(
    tmp_path, monkeypatch, folder_name, expected_auto_filled, expected_msg_part
):
    """Test template generation behavior based on folder name compliance."""
    from preprocessing.config import Settings

    case_dir = tmp_path / folder_name
    case_dir.mkdir()

    monkeypatch.chdir(case_dir)
    monkeypatch.delenv("MULTIPLEYE_CONFIG", raising=False)

    s = Settings()
    s.load()

    assert s._is_template_loaded
    assert s._is_auto_filled == expected_auto_filled

    copied_path = case_dir / "multipleye_settings_preprocessing.yaml"
    assert copied_path.exists()
    content = copied_path.read_text(encoding="utf-8")

    if expected_auto_filled:
        assert f'data_collection_name: "{folder_name}"' in content
    else:
        assert 'data_collection_name: "REPLACE_WITH_YOUR_COLLECTION_NAME"' in content

    msg = s.get_config_status_message()
    assert "CONFIGURATION REQUIRED" in msg
    assert expected_msg_part in msg


def test_settings_placeholder_status_message(settings_obj):
    """Test that placeholder DATA_COLLECTION_NAME is reported in status message."""
    settings_obj.DATA_COLLECTION_NAME = "REPLACE_WITH_YOUR_COLLECTION_NAME"
    msg = settings_obj.get_config_status_message()
    assert "INVALID CONFIGURATION" in msg
    assert "Invalid DATA_COLLECTION_NAME" in msg
    assert "REPLACE_WITH_YOUR_COLLECTION_NAME" in msg
    assert "naming and configuration" in msg
    assert "https://" in msg
    assert "=" * 80 in msg


def test_settings_reactivity(settings_obj):
    """Test that dependent properties react to DATA_COLLECTION_NAME changes."""
    settings_obj.DATA_COLLECTION_NAME = "MultiplEYE_EN_UK_London_1_2026"
    assert settings_obj.LANGUAGE == "EN"
    assert settings_obj.COUNTRY == "UK"
    assert settings_obj.CITY == "London"
    assert settings_obj.LAB == "1"
    assert settings_obj.YEAR == "2026"
    assert "MultiplEYE_EN_UK_London_1_2026" in str(settings_obj.DATASET_DIR)
    assert "EN_UK_1" in str(settings_obj.PSYM_PARTICIPANT_CONFIGS)

    settings_obj.DATA_COLLECTION_NAME = "MultiplEYE_DE_DE_Berlin_2_2025"
    assert settings_obj.LANGUAGE == "DE"
    assert settings_obj.COUNTRY == "DE"
    assert settings_obj.CITY == "Berlin"
    assert settings_obj.LAB == "2"
    assert settings_obj.YEAR == "2025"
    assert "MultiplEYE_DE_DE_Berlin_2_2025" in str(settings_obj.DATASET_DIR)
    assert "DE_DE_2" in str(settings_obj.PSYM_PARTICIPANT_CONFIGS)


def test_settings_regex_reactivity(settings_obj):
    """Test that regexes react to column name changes."""
    settings_obj.TRIAL_COL = "my_trial"
    settings_obj.PAGE_COL = "my_page"

    pattern = settings_obj.START_RECORDING_REGEX.pattern
    assert "?P<my_trial>" in pattern
    assert "?P<my_page>" in pattern

    # Verify it works
    match = settings_obj.START_RECORDING_REGEX.match(
        "start_recording_trial_1_stimulus_Test_1_page_1"
    )
    assert match is not None
    assert match.group("my_trial") == "trial_1"
    assert match.group("my_page") == "page_1"


@pytest.mark.parametrize(
    "message",
    [
        "showing_subject_difficulty_screen",
        "showing_familiarity_rating_screen_1",
        "showing_familiarity_rating_screen_2",
        "validation_before_stimulus",
    ],
)
def test_experiment_msg_patterns_include_rating_and_validation(settings_obj, message):
    """Regression test: these messages were dropped from the message whitelist.

    PR #204 replaced full ASC message capture with EXPERIMENT_MSG_PATTERNS and
    omitted these messages, causing the sanity check to report every rating
    screen and pre-stimulus validation as missing even though they exist in the
    ASC file.
    """
    assert any(
        re.match(pattern, message) for pattern in settings_obj.EXPERIMENT_MSG_PATTERNS
    ), f"{message} is not matched by any EXPERIMENT_MSG_PATTERNS entry"


def test_settings_gaze_patterns_reactivity(settings_obj):
    """Test that GAZE_PATTERNS react to column name changes."""
    settings_obj.TRIAL_COL = "T"
    settings_obj.STIMULUS_COL = "S"
    settings_obj.PAGE_COL = "P"

    patterns = settings_obj.GAZE_PATTERNS
    # First pattern is the reading one
    assert "?P<T>" in patterns[0]
    assert "?P<S>" in patterns[0]
    assert "?P<P>" in patterns[0]

    # Dictionary patterns
    assert patterns[2]["column"] == "T"
    assert patterns[3]["column"] == "P"


def test_settings_manual_override(settings_obj):
    """Test that manual overrides take precedence over dynamic properties."""
    settings_obj.DATA_COLLECTION_NAME = "MultiplEYE_EN_UK_London_1_2026"
    assert settings_obj.LANGUAGE == "EN"

    settings_obj.LANGUAGE = "FR"
    assert settings_obj.LANGUAGE == "FR"

    # Changing collection name should not affect overridden LANGUAGE
    settings_obj.DATA_COLLECTION_NAME = "MultiplEYE_DE_DE_Berlin_2_2025"
    assert settings_obj.LANGUAGE == "FR"

    # But should affect other non-overridden ones
    assert settings_obj.COUNTRY == "DE"


@pytest.mark.parametrize(
    "key, value, attr",
    [
        ("expected_sampling_rate_hz", 1234, "EXPECTED_SAMPLING_RATE_HZ"),
        ("EXPECTED_SAMPLING_RATE_HZ", 4321, "expected_sampling_rate_hz"),
    ],
)
def test_settings_case_insensitivity(settings_obj, key, value, attr):
    """Test that settings can be accessed/updated with both cases."""
    settings_obj._loaded = True  # Prevent auto-loading legacy config
    settings_obj.update({key: value})
    assert getattr(settings_obj, attr) == value


def test_load_from_yaml_records_config_source(settings_obj, tmp_path):
    """Test that load_from_yaml stores the resolved absolute config path."""
    config_file = tmp_path / "some_config.yaml"
    config_file.write_text("data_collection_name: MultiplEYE_EN_UK_London_1_2026\n")

    settings_obj.load(path=config_file)

    assert settings_obj._config_source == config_file.resolve()


def test_load_from_yaml_config_source_none_before_load(settings_obj):
    """Test that _config_source starts as None before any load call."""
    assert settings_obj._config_source is None


def test_copy_config_to_writes_file(settings_obj, tmp_path):
    """Test that copy_config_to writes the config to the metadata subfolder."""
    config_file = tmp_path / "multipleye_settings_preprocessing.yaml"
    config_file.write_text("data_collection_name: MultiplEYE_EN_UK_London_1_2026\n")

    settings_obj.load(path=config_file)
    settings_obj.DATA_COLLECTION_NAME = "MultiplEYE_EN_UK_London_1_2026"
    output_dir = tmp_path / "preprocessed_data" / "MultiplEYE_EN_UK_London_1_2026"
    output_dir.mkdir(parents=True)

    dest = settings_obj.copy_config_to(output_dir)

    expected = output_dir / "metadata" / "multipleye_settings_preprocessing.yaml"
    assert dest == expected
    assert expected.exists()
    assert expected.read_text() == config_file.read_text()


def test_copy_config_to_overwrites_existing(settings_obj, tmp_path):
    """Test that a second call to copy_config_to overwrites the existing copy."""
    config_file = tmp_path / "my_config.yaml"
    config_file.write_text("data_collection_name: MultiplEYE_EN_UK_London_1_2026\n")

    settings_obj.load(path=config_file)
    output_dir = tmp_path / "preprocessed_data" / "MultiplEYE_EN_UK_London_1_2026"
    output_dir.mkdir(parents=True)

    settings_obj.copy_config_to(output_dir)
    config_file.write_text(
        "data_collection_name: MultiplEYE_EN_UK_London_1_2026\nnew_key: true\n"
    )
    settings_obj.copy_config_to(output_dir)

    dest = output_dir / "metadata" / "my_config.yaml"
    assert dest.read_text() == config_file.read_text()


def test_copy_config_to_no_source_logs_warning(tmp_path, caplog):
    """Test that copy_config_to warns when no config source was recorded."""
    from preprocessing.config import Settings

    s = Settings()
    with caplog.at_level(logging.WARNING):
        dest = s.copy_config_to(tmp_path)

    assert dest is None
    assert "No config source path recorded" in caplog.text


def test_stimulus_versions_defaults(settings_obj):
    """Stimulus version settings default to single-folder mode."""
    assert settings_obj.STIMULUS_VERSIONS_DEFAULT_VERSION is None
    assert settings_obj.STIMULUS_VERSIONS_PID_MAP == {}
    assert settings_obj.STIMULUS_PID_VERSION_MAP == {}


def test_stimulus_versions_load_from_yaml(settings_obj, tmp_path):
    """Test loading stimulus versions config from YAML."""
    config_file = tmp_path / "test_config.yaml"
    config_data = {
        "data_collection_name": "ME_EN_UK_LON_LAB1_2025",
        "stimulus_versions": {
            "default_version": "v2",
            "versions": {
                "v2": ["008", "010"],
                "v3": ["011", "012", "013"],
            },
        },
    }
    with open(config_file, "w") as f:
        yaml.dump(config_data, f)

    settings_obj.load(path=config_file)
    assert settings_obj.STIMULUS_VERSIONS_DEFAULT_VERSION == "v2"
    assert settings_obj.STIMULUS_VERSIONS_PID_MAP == {
        "v2": ["008", "010"],
        "v3": ["011", "012", "013"],
    }


def test_stimulus_pid_version_map_derived(settings_obj):
    """STIMULUS_PID_VERSION_MAP flattens version->pids into pid->version."""
    settings_obj._loaded = True
    settings_obj.STIMULUS_VERSIONS_PID_MAP = {
        "v2": ["008", "010"],
        "v3": ["011"],
    }
    assert settings_obj.STIMULUS_PID_VERSION_MAP == {
        "008": "v2",
        "010": "v2",
        "011": "v3",
    }


def test_stimulus_pid_version_map_empty(settings_obj):
    """Empty version config yields an empty pid map."""
    settings_obj._loaded = True
    settings_obj.STIMULUS_VERSIONS_PID_MAP = {}
    assert settings_obj.STIMULUS_PID_VERSION_MAP == {}


def test_stimulus_versions_duplicate_pid_raises(settings_obj):
    """A PID in multiple version buckets must raise during validation."""
    settings_obj._loaded = True
    settings_obj.STIMULUS_VERSIONS_PID_MAP = {
        "v2": ["008", "010"],
        "v3": ["008"],  # duplicate PID
    }
    with pytest.raises(ValueError, match="008"):
        settings_obj.validate_stimulus_versions()


def test_validate_participant_groups_accepts_valid(settings_obj):
    settings_obj.PARTICIPANT_GROUPS = [
        {"label": "006", "pids": ["006", "007"]},
        {"label": "010", "pids": ["010"], "sessions": ["010_EN_UK_1_ET1"]},
    ]

    settings_obj.validate_participant_groups()


@pytest.mark.parametrize(
    ("groups", "match"),
    [
        ([{"label": "6", "pids": ["006"]}], "3-digit"),
        ([{"label": "006", "pids": []}], "no PIDs"),
        (
            [
                {"label": "006", "pids": ["006"]},
                {"label": "007", "pids": ["006"]},
            ],
            "in both participant groups",
        ),
        (
            [{"label": "006", "pids": ["007"], "sessions": ["008_EN_UK_1_ET1"]}],
            "not in the group's pids",
        ),
        (
            [{"label": "006", "pids": ["006"], "sessions": ["invalid"]}],
            "Invalid session",
        ),
    ],
)
def test_validate_participant_groups_rejects_invalid(settings_obj, groups, match):
    settings_obj.PARTICIPANT_GROUPS = groups

    with pytest.raises(ValueError, match=match):
        settings_obj.validate_participant_groups()


def test_availability_overrides_default_annotation_fields(settings_obj):
    """The v1 annotation fields are unavailable by default."""
    assert settings_obj.AVAILABILITY_OVERRIDES == {
        "item.annotation_layers": ("false", "annotation_pending"),
        "item.annotation_package": ("false", "annotation_pending"),
    }


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"trial.trial_id": "true"}, ("true", "")),
        (
            {"trial.trial_id": [False, "missing_source"]},
            ("false", "missing_source"),
        ),
        (
            {"trial.trial_id": {"available": False, "reason": "missing_source"}},
            ("false", "missing_source"),
        ),
        (
            {"trial.trial_id": {"available": "not_applicable", "reason": "external"}},
            ("not_applicable", "external"),
        ),
    ],
)
def test_availability_overrides_load_from_yaml(
    settings_obj, tmp_path, overrides, expected
):
    """Availability overrides accept state strings, two item lists and mappings."""
    config_file = tmp_path / "test_config.yaml"
    with open(config_file, "w") as f:
        yaml.dump(
            {
                "data_collection_name": "ME_EN_UK_LON_LAB1_2025",
                "availability": {"overrides": overrides},
            },
            f,
        )

    settings_obj.load_from_yaml(config_file)

    assert settings_obj.AVAILABILITY_OVERRIDES["trial.trial_id"] == expected


def test_availability_overrides_override_annotation_defaults(settings_obj, tmp_path):
    """A collection can override one default annotation entry."""
    config_file = tmp_path / "test_config.yaml"
    with open(config_file, "w") as f:
        yaml.dump(
            {
                "data_collection_name": "ME_EN_UK_LON_LAB1_2025",
                "availability": {"overrides": {"item.annotation_layers": True}},
            },
            f,
        )

    settings_obj.load_from_yaml(config_file)

    assert settings_obj.AVAILABILITY_OVERRIDES["item.annotation_layers"] == ("true", "")
    assert settings_obj.AVAILABILITY_OVERRIDES["item.annotation_package"] == (
        "false",
        "annotation_pending",
    )


@pytest.mark.parametrize(
    ("value", "match"),
    [
        ("yes", "invalid availability state"),
        ("false", "reason is required"),
        (["false"], "must contain state and reason"),
        (["false", "unknown_reason"], "unknown availability reason"),
        (["true", "missing_source"], "reason must be empty"),
    ],
)
def test_availability_overrides_reject_invalid(settings_obj, tmp_path, value, match):
    """Invalid availability overrides fail while loading the config."""
    config_file = tmp_path / "test_config.yaml"
    with open(config_file, "w") as f:
        yaml.dump(
            {
                "data_collection_name": "ME_EN_UK_LON_LAB1_2025",
                "availability": {"overrides": {"trial.trial_id": value}},
            },
            f,
        )

    with pytest.raises(ValueError, match=match):
        settings_obj.load_from_yaml(config_file)


def test_availability_overrides_reject_unsupported_value(settings_obj, tmp_path):
    """Availability overrides reject values that are not states, lists or mappings."""
    config_file = tmp_path / "test_config.yaml"
    with open(config_file, "w") as f:
        yaml.dump(
            {
                "data_collection_name": "ME_EN_UK_LON_LAB1_2025",
                "availability": {"overrides": {"trial.trial_id": 42}},
            },
            f,
        )

    with pytest.raises(TypeError, match="must be a state"):
        settings_obj.load_from_yaml(config_file)


def test_psychometric_test_mapping_defaults(settings_obj):
    """The default mapping keeps the existing test folders and flags."""
    assert settings_obj.PSYCHOMETRIC_TEST_MAPPING == {
        "plab": "PLAB",
        "ran": "RAN",
        "stroop_flanker": "Stroop_Flanker",
        "wmc": "WMC",
        "wiki_vocab": "WikiVocab",
    }
    assert settings_obj.PSYCHOMETRIC_TEST_FOLDERS == [
        "PLAB",
        "RAN",
        "Stroop_Flanker",
        "WMC",
        "WikiVocab",
    ]
    assert settings_obj.PSYCHOMETRIC_TEST_CANONICAL_IDS["wmc"] == ("lwmc",)
    assert settings_obj.PSYCHOMETRIC_TEST_CANONICAL_IDS["stroop_flanker"] == (
        "stroop",
        "flanker",
    )


def test_psychometric_test_mapping_loads_from_yaml(settings_obj, tmp_path):
    """Custom test flags and folders can be set from the config."""
    config_file = tmp_path / "test_config.yaml"
    config_data = {
        "data_collection_name": "MultiplEYE_EN_UK_London_1_2026",
        "psychometric_test_mapping": {
            "plab": "PLAB_2026",
            "BCST": "BCST",
        },
    }
    with open(config_file, "w") as f:
        yaml.dump(config_data, f)

    settings_obj.load(path=config_file)

    assert settings_obj.PSYCHOMETRIC_TEST_MAPPING == {
        "plab": "PLAB_2026",
        "bcst": "BCST",
    }
    assert set(settings_obj.PSYCHOMETRIC_TEST_FOLDERS) == {"PLAB_2026", "BCST"}
    assert settings_obj.PSYCHOMETRIC_TEST_CANONICAL_IDS["plab"] == ("plab",)
    assert settings_obj.PSYCHOMETRIC_TEST_CANONICAL_IDS["bcst"] == ("bcst",)
    assert settings_obj.PSYM_PLAB_DIR == Path("PLAB_2026")
    assert settings_obj.PSYM_BCST_DIR == Path("BCST")


def test_psychometric_test_mapping_syncs_known_dirs(settings_obj):
    """Known preprocessing folder paths follow the configurable mapping."""
    settings_obj._loaded = True
    settings_obj.PSYCHOMETRIC_TEST_MAPPING = {
        "plab": "PLAB_X",
        "ran": "RAN_X",
        "stroop_flanker": "SF_X",
        "wmc": "WMC_X",
        "wiki_vocab": "WV_X",
        "wcst": "WCST",
    }
    settings_obj.validate_psychometric_test_mapping()

    assert settings_obj.PSYM_PLAB_DIR == Path("PLAB_X")
    assert settings_obj.PSYM_RAN_DIR == Path("RAN_X")
    assert settings_obj.PSYM_STROOP_FLANKER_DIR == Path("SF_X")
    assert settings_obj.PSYM_LWMC_DIR == Path("WMC_X")
    assert settings_obj.PSYM_WIKIVOCAB_DIR == Path("WV_X")
    assert settings_obj.PSYM_BCST_DIR == Path("WCST")


def test_psychometric_test_mapping_rejects_invalid_values(settings_obj):
    settings_obj._loaded = True

    settings_obj.PSYCHOMETRIC_TEST_MAPPING = ["PLAB"]
    with pytest.raises(TypeError, match="must be a mapping"):
        settings_obj.validate_psychometric_test_mapping()

    settings_obj.PSYCHOMETRIC_TEST_MAPPING = {"plab": "/absolute/PLAB"}
    with pytest.raises(ValueError, match="relative name"):
        settings_obj.validate_psychometric_test_mapping()

    settings_obj.PSYCHOMETRIC_TEST_MAPPING = {"plab": ""}
    with pytest.raises(ValueError, match="must not be empty"):
        settings_obj.validate_psychometric_test_mapping()
