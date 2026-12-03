(configuration_guide)=

# Configuration

The MultiplEYE pEYEpline uses a central configuration system to manage all parameters,
ensuring reproducible and consistent data processing.

## Loading Precedence

The pEYEpline searches for configuration in the following order:

1. **CLI Argument**: `--config_path your_config.yaml` when running the preprocessing script.
2. **Environment Variable**: `MULTIPLEYE_CONFIG` pointing to a YAML file.
3. **Local Default**: `multipleye_settings_preprocessing.yaml` in your current working directory.

**If no configuration is found**, the pEYEpline will:

1. Copy a template to `multipleye_settings_preprocessing.yaml` in your current directory.
2. Display a message with instructions.
3. **Stop execution**.

You must then edit the file (at least set `data_collection_name`) and rerun the command.

## Initial Setup

When you run the pEYEpline for the first time in a new directory, it will create a template for you.

```bash
uv run run_preprocessing
```

After it stops, open `multipleye_settings_preprocessing.yaml` and configure your session.

## Configuration Settings

Settings are divided into user-configurable parameters and internal constants. The sections below
follow the same order as the settings template file.

### User Settings (Required & Common)

- `DATA_COLLECTION_NAME`: **(Required)** A unique identifier for your collection.
    - Format: `MultiplEYE_[LANG]_[COUNTRY]_[CITY]_[LAB_NO]_[YEAR]`
    - Example: `MultiplEYE_EN_UK_London_1_2026`
    - **Note**: This name has been given to you by the MultiplEYE project.
      It is used to determine data and output paths. If it doesn't match the
      required 6-part format, the pEYEpline might fail to resolve certain paths.
- `EXPERIMENT_TYPE`: `MultiplEYE` (default) or `MeRID`.
- `RECALCULATE`: `true` to reprocess existing data, `false` (default) to skip already processed
  sessions.
- `INCLUDE_SESSIONS` / `EXCLUDE_SESSIONS`: Optional lists to filter which sessions are processed.
- `INCLUDE_PILOTS`: `true` to include data from pilot folders (default: `false`).
- `EXPECTED_SAMPLING_RATE_HZ`: The sampling rate of your eye tracker (default: `1000`). Pick the
  most frequent one if your lab used multiple.
- `PLOT_AOI_OVERLAY`: whether sanity-check plots draw the AOI overlay, rather than only the
  stimulus image (default: `true`). This means that on all plots which have the stimulus text in the background,
- the character aois are marked as well.
- `COPY_AOI_IMAGES_OVERLAY`: whether to copy the AOI image overlay to the output directory
  (default: `false`).

#### Less commonly changed user settings

- `DATASET_DIR`: The path where your raw data is located. By default, this is
  `data/[DATA_COLLECTION_NAME]`.
- `OUTPUT_DIR`: The path where preprocessed data will be saved. By default, this is
  `preprocessed_data/[DATA_COLLECTION_NAME]`.
- `ALLOW_PQ_FALLBACK` (`allow_pq_fallback`): `false` (default) requires the participant
  questionnaire workbooks. That is, the excel files where the questions and their options, and the instructions are defined.
  If they are missing, the preflight check fails. Set to `true` to
  continue with raw questionnaire values and a warning. The workbooks are expected in
  `data/[DATA_COLLECTION_NAME]/participant_questionnaire_*/` or under
  `documentation/questionnaire/` and are copied to
  `[OUTPUT_DIR]/documentation/questionnaire/` together with the generated
  `pq_codebook.yaml` and `pq_mapping_<lang>.yaml`. With fallback enabled, processing continues with
  a warning. Questionnaire fields that cannot be mapped to canonical codes stay empty in the
  participant view, and raw answers remain in the source JSON. With fallback enabled, language
  fields stay in the data collection language instead of being mapped to ISO 639-1.

(language_tree_settings)=

### Language Tree

TBD!

(stimulus_content_versions)=

### Stimulus Content Versions

`stimulus_versions` assigns each participant to a stimulus folder. `default_version: null` uses
the suffix-less folder `stimuli_<dcn>/`. Each suffix under `versions` maps to the sibling folder
`stimuli_<dcn>_<suffix>/`. A participant may appear in only one version bucket. Participants not
listed under `versions` use the default folder.

```yaml
stimulus_versions:
  default_version: null
  versions:
    v2:
      - "008"
      - "010"
```

For the collection `MultiplEYE_XX_XX_Example_1_2026`, the default folder is
`stimuli_MultiplEYE_XX_XX_Example_1_2026/` and the `v2` folder is
`stimuli_MultiplEYE_XX_XX_Example_1_2026_v2/`.

The suffix is only a folder name. It does not set the script direction or any other processing
setting.

#### Mixed Script Directions

If a collection has sessions with different script directions, assign the matching stimulus folder
to each participant with {ref}`stimulus_content_versions`. The version suffix can be `vertical`,
`v2`, `ttb` or any other folder name. It does not set the direction.

The `Script_direction` in the lab configuration for each version must match the direction that was
used when the stimuli were generated. It is not a free processing choice. A vertical version has:

```json
"Script_direction": "ttb"
```

A horizontal default version normally has `"ltr"`. The pipeline loads the lab configuration for
each session, so AOI enlargement, fixation correction and final-dot handling use the direction of
the folder that session saw. The dataset overview records the groups in
`administrative.script_directions`.

### Participant Groups

Optional. By default, each participant gets one ID (PID) and one row in `participants.csv`. Use
`participant_groups` when one participant used more than one PID, or when the data for one PID
was, e.g., accidentally collected across multiple sessions but only one session ID is valid and
should be read for this PID. See {ref}`participants_table`.

A group includes exactly what it lists:

- `pids` only: all sessions of those PIDs.
- `pids` + `sessions`: only the listed session IDs.

Labels must be unique 3-digit IDs, and a PID may appear in only one group.

```yaml
participant_groups:
  - label: "006"
    pids: ["006", "007"]
  - label: "010"
    pids: ["010"]
    sessions: ["010_EN_UK_1_ET1"]
```

### Codebook Availability

TBD!

---

The settings below are grouped under "Internal Usage" in the template. Most are technical
parameters that should rarely, if ever, be changed — see each subsection for guidance.

### Logging Settings

- `LOG_LEVEL`: General log level (default: `INFO`).
- `CONSOLE_LOG_LEVEL`: What you see in the terminal (default: `INFO`).
- `FILE_LOG_LEVEL`: What is saved to `preprocessing_logs.txt` (default: `DEBUG`).
- `APPEND_LOGS`: whether to append to the existing log file instead of overwriting it on each run
  (default: `false`).
- `IGNORED_LOG_REGEXES`: list of regex patterns matched against log messages to silence. Ships
  with one default entry that mutes a noisy polars dtype-inference warning.

### Session Discovery

**Do not change** unless you know what you are doing — this affects how folders are classified
during session discovery.

- `IGNORED_SESSION_FOLDERS`: folder names under `eye-tracking-sessions/` that are skipped rather
  than treated as (and warned about as) unrecognised sessions. Defaults to `["test_sessions",
  "core_sessions", "pilot_sessions"]`.

### Quality Check Thresholds

These settings define the criteria for "GOOD" data quality. Those settings are used for the MultiplEYE quality
check and sanity check reports. Please note that those are used to, e.g., check if a data collection adheres to
the MultiplEYE quality standards. They are not used to filter out data during preprocessing.

- `ACCEPTABLE_NUM_CALIBRATIONS`: [min, max] range for calibrations.
- `ACCEPTABLE_NUM_VALIDATION`: [min, max] range for validations.
- `ACCEPTABLE_AVG_VALIDATION_SCORES`: Acceptable average accuracy.
- `ACCEPTABLE_MAX_VALIDATION_SCORES`: [min, max] range for the worst (maximum) validation score.
- `ACCEPTABLE_VALIDATION_ERRORS`: list of validation error classifications considered acceptable
  (default: `["GOOD"]`).
- `ACCEPTABLE_DATA_LOSS_RATIOS`: Max allowed data loss.
- `ACCEPTABLE_RECORDING_DURATIONS`: Acceptable session duration range.
- `ACCEPTABLE_NUM_PRACTICE_TRIALS`: Expected number of practice trials.
- `ACCEPTABLE_NUM_TRIALS`: Expected minimum number of trials.
- `ACCEPTABLE_NUM_COMPLETED_TRIALS`: Minimum number of completed trials (stimulus order IDs)
  before a session is flagged as incomplete (default: `6`). A full MultiplEYE session has `12`, a
  MeRID split session has `6`, and a crashed session has fewer than `6`.
- `SINGLE_VALIDATION_GOOD_MAX`: upper bound for a single validation score to be classified `GOOD`
  (default: `0.305`).
- `SINGLE_VALIDATION_MODERATE_MAX`: upper bound for a single validation score to be classified
  `MODERATE` rather than `BAD` (default: `0.45`).

### Psychometric Test Thresholds

Reaction-time bounds used when scoring psychometric tests. Responses outside these bounds are
excluded as implausibly fast/slow.

- `PSYM_WIKIVOCAB_MIN_RT` / `PSYM_WIKIVOCAB_MAX_RT`: minimum/maximum reaction time for WikiVocab,
  in seconds (default: `0.2` / `.inf`, i.e. no upper limit).
- `PSYM_STROOP_MIN_RT` / `PSYM_STROOP_MAX_RT`: minimum/maximum reaction time for Stroop, in seconds
  (default: `0.2` / `.inf`).
- `PSYM_FLANKER_MIN_RT` / `PSYM_FLANKER_MAX_RT`: minimum/maximum reaction time for Flanker, in
  seconds (default: `0.0` / `.inf`).

### Eye Tracker Labels

**Do not change** — these are the raw labels EyeLink ASC files use for each eye.

- `TRACKED_EYE`: accepted labels for eye tracking in the raw data (default: `["L", "R", "RIGHT",
  "LEFT"]`).

### Event Detection Settings

These control fixation/saccade detection and velocity estimation. The defaults match the
published MultiplEYE pipeline. Change them only with a clear methodological reason. Whatever
values are used are recorded in the dataset overview `processing_config` section.

- `DETECTION_EYE`: eye selection for event detection (`auto`, `left`, `right` or null;
  default: `auto`).
- `FIXATION_METHOD`: fixation detection method (`ivt` or `idt`; default: `ivt`).
- `FIXATION_MINIMUM_DURATION_MS`: minimum fixation duration in milliseconds (default: `100`).
- `FIXATION_VELOCITY_THRESHOLD`: IVT velocity threshold in degrees/second (default: `20.0`).
- `FIXATION_DISPERSION_THRESHOLD`: IDT dispersion threshold (default: `1.0`).
- `FIXATION_INCLUDE_NAN`: split fixation events on missing samples (default: `false`).
- `SACCADE_METHOD`: saccade detection method (default: `microsaccades`).
- `SACCADE_MINIMUM_DURATION`: minimum saccade duration in samples (default: `6`).
- `SACCADE_THRESHOLD`: data-driven threshold method or an explicit two-value threshold
  (default: `engbert2015`).
- `SACCADE_THRESHOLD_FACTOR`: noise-adaptive velocity threshold factor (default: `6.0`).
- `SACCADE_MINIMUM_THRESHOLD`: minimum threshold value (default: `1e-10`).
- `SACCADE_INCLUDE_NAN`: split saccade events on missing samples (default: `false`).
- `VELOCITY_ESTIMATION_METHOD`: velocity estimation method (`preceding`, `neighbors`,
  `fivepoint`, `smooth` or `savitzky_golay`; default: `savitzky_golay`).
- `VELOCITY_SMOOTHING_WINDOW_MS`: velocity window length in milliseconds (default: `50`).
- `VELOCITY_POLYNOMIAL_DEGREE`: Savitzky-Golay polynomial degree (default: `2`).
- `VELOCITY_PADDING`: Savitzky-Golay padding (default: `nearest`).

### Data Loss Settings

- `DATA_LOSS_MISSINGNESS_COLUMN`: sample column used to detect missing data
  (default: `pixel`).

### Fixation Correction Settings

These control the drift correction of fixation locations. Correction is on by default
and is the normal path for new data collections. Whatever values are used are recorded in the
dataset overview `processing_config` section. See {ref}`fixation_correction` for the output
contract.

- `RUN_FIXATION_CORRECTION`: whether to correct fixation locations for line drift
  (default: `true`). Corrected fixations land on the original AOIs, so AOI enlargement is
  `none`. All downstream outputs (scanpaths, reading measures, sanity plots) use the corrected
  fixations. The raw detected fixations are written to `fixations_uncorrected/`, a subfolder of
  the processed data collection. Set this to `false` to disable correction; then AOI enlargement
  is `half_line_spacing`.
- `FIXATION_CORRECTION_ALGORITHM`: drift correction algorithm passed to pymovements. Either
  a single algorithm (`attach`, `chain`, `cluster`, `compare`, `merge`, `regress`, `segment`,
  `slice`, `split`, `stretch`, `warp`) or `wisdom_of_the_crowd` (alias `woc`), the ensemble
  default that combines all algorithms via majority voting.
- `FIXATION_CORRECTION_KWARGS`: additional tuning parameters for the drift algorithms, e.g.
  `{"x_thresh": 250.0}`. An entry is routed only to algorithms whose signature accepts it,
  but it fans out to all of them, so use with care.
- `FIXATIONS_UNCORRECTED_FOLDER`: name of the raw-fixation subfolder inside the processed data
  collection. Default: `fixations_uncorrected/`.

The final-dot position is not a pipeline setting. It is derived from the stimulus config. Newer
configs can provide `POS_BOTTOM_DOT_X_PX`, `POS_BOTTOM_DOT_Y_PX` and `FIX_DOT_RADIUS`. Older
configs fall back to the image generator geometry. See {ref}`fixation_correction`.

The script direction is also not a pipeline setting. `LabConfig` is loaded per stimulus version,
so each session uses the `Script_direction` and dot geometry from the stimulus folder it actually
saw. Missing `Script_direction` values fall back to `ltr`.

### Pipeline Stages

Toggle entire pipeline stages on or off. All default to `true`; set a stage to `false` to skip it
for this run (e.g. to speed up iteration while debugging an earlier stage).

- `RUN_PREFLIGHT_CHECK`: whether to run the preflight input-file check before processing.
- `RUN_FIXATION_DETECTION`: whether to perform fixation detection.
- `RUN_SACCADE_DETECTION`: whether to perform saccade detection.
- `RUN_READING_MEASURES`: whether to perform reading measures calculation.
- `RUN_COMPREHENSION_ANSWERS`: whether to collect comprehension question answers.
- `RUN_SANITY_CHECKS`: whether to create sanity check reports.
- `RUN_PSYCHOMETRIC_TESTS`: whether to process psychometric tests.

### Psychometric Test Mapping

`PSYCHOMETRIC_TEST_MAPPING` maps participant-config flags to raw psychometric test folder names.
The keys are the flags in the participant YAML files; the values are the subfolders inside
`psychometric_test_<lang>_<country>_<lab>/`. Known flags map to codebook test IDs:

- `plab` -> `plab`
- `ran` -> `ran`
- `stroop_flanker` -> `stroop`, `flanker`
- `wmc` -> `lwmc`
- `wiki_vocab` -> `wiki_vocab`

Add another flag and folder to restructure a new test, for example `bcst: BCST`. Scoring is only
implemented for the known tests.

```yaml
psychometric_test_mapping:
  plab: PLAB
  ran: RAN
  stroop_flanker: Stroop_Flanker
  wmc: WMC
  wiki_vocab: WikiVocab
```

### Internal Settings (do not change)

Technical parameters controlling output folder names and bookkeeping column names. Changing these
is almost never necessary and will desynchronise output paths from the rest of the pipeline and
documentation.

- `FORCE_RECONVERT_ASC`: whether to force reconversion of EDF files to ASC even if the output
  already exists (default: `false`).
- `EDF2ASC_WORKERS`: number of parallel `edf2asc` processes used to convert EDF to ASC. `edf2asc`
  is single-threaded per file, so conversion is parallelised by running several processes at once.
  Defaults to `min(4, CPU count)`.
- `RAW_DATA_FOLDER`: subfolder for raw sample data (default: `raw_data/`).
- `FIXATIONS_FOLDER`: subfolder for (corrected, if enabled) fixation data (default: `fixations/`).
- `SACCADES_FOLDER`: subfolder for saccade data (default: `saccades/`).
- `SCANPATHS_FOLDER`: subfolder for scanpath data (default: `scanpaths/`).
- `READING_MEASURES_FOLDER`: subfolder for reading measures (default: `reading_measures/`).
- `SANITY_CHECKS_FOLDER`: subfolder for sanity check reports (default: `sanity_checks/`).
- `METADATA_FOLDER`: subfolder for session/dataset metadata (default: `metadata/`).
- `ANSWERS_FOLDER`: subfolder for comprehension-question answers (default: `comp_answers/`).
- `PSYCHOMETRIC_TESTS_FOLDER`: subfolder for psychometric test results (default:
  `psychometric_tests/`).
- `TRIAL_COLS`: columns that together uniquely identify a trial (default: `["trial", "stimulus",
  "page"]`).
- `TRIAL_COL`: name of the trial column (default: `"trial"`).
- `PAGE_COL`: name of the page column (default: `"page"`).
- `STIMULUS_COL`: name of the stimulus column (default: `"stimulus"`).
- `WORD_IDX_COL`: name of the word-index column (default: `"unit_of_analysis_idx"`).
- `CHAR_IDX_COL`: name of the character-index column (default: `"char_idx"`).

## Programmatic Usage (Notebooks)

If you are using the package in a Python script or Jupyter notebook:

```python
from preprocessing import settings

# Load a specific config file
settings.load("path/to/your_config.yaml")

# Access settings
print(settings.DATA_COLLECTION_NAME)
```
