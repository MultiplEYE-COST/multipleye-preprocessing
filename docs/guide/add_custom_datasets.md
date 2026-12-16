(custom_datasets_guide)=

# Adding a dataset with GenericDataCollection

Datasets other than MultiplEYE and MeRID are connected with a small Python subclass of
`GenericDataCollection(ABC)`. The subclass provides normalized inputs; the shared generic
runner does the preprocessing and writes the same overview, codebook, participant and item
outputs as the MultiplEYE path.

PoTeC is the worked example of this interface. Its adapter,
`PoTeCDataCollection`, shows the minimal implementation needed to connect a dataset with
parsed CSV/TSV samples and word-level AOIs.

The generic path does not perform EDF/ASC conversion, preflight checks, questionnaire
processing, psychometric tests, sanity checks or MultiplEYE stimulus-version handling.

## The `GenericDataCollection` contract

A subclass implements two required hooks:

- `discover_sessions() -> list[SessionSpec]`: find the recording files, group them into
  sessions and assign each recording a `SessionSpec` plus `RecordingSpec` entries with
  `path`, `trial_id`, `stimulus_id` and `stimulus_name`.
- `load_aois(stimulus_id: str) -> pl.DataFrame`: return normalized AOIs for one stimulus.

Normalized AOI columns are:

```text
char_idx, char, top_left_x, top_left_y, width, height,
char_idx_in_line, line_idx, page,
unit_of_analysis, unit_of_analysis_idx, unit_of_analysis_idx_in_line
```

Common CSV/TSV layout differences are set as class attributes:

```python
time_column = "time"
time_unit = "ms"
pixel_columns = ["x", "y"]
pupil_column = "pupil"          # optional
page_label = "page_1"
read_csv_kwargs = {"separator": "\t"}
```

Optional hooks let a subclass connect more information when it exists:

- `load_participant_metadata()` returns participant metadata keyed by participant ID.
- `load_item_metadata()` returns item metadata keyed by stimulus ID.
- `load_metadata_form()` and `load_lab_configuration()` override the default
  `documentation/metadata_form.yaml` and `documentation/lab_config.yaml` loading.
- `load_session_gaze(session)` overrides CSV gaze loading when custom loading is needed.

The base class then provides session construction, CSV gaze loading and the shared
preprocessing stages. Fields not emitted by the generic path are marked unavailable in
the codebook `availability.csv` instead of being guessed.

## Example implementation: PoTeC

`PoTeCDataCollection` shows the complete minimal wiring:

- Class attributes select the PoTeC CSV dialect: tab-separated, `time` in milliseconds,
  pixel columns `["x", "y"]`, and `pupil_diameter` as the pupil column.
- `discover_sessions` finds `reader{reader_id}_{text_id}_raw_data.tsv` files under
  `raw_data/` or `eye-tracking-sessions/`, groups them by reader and uses the reader as
  session and participant, and the text as trial and stimulus.
- `load_aois` reads `stimuli/word_aoi_texts/word_aoi_{text_id}.tsv` and converts
  `start_x`, `start_y`, `end_x`, `end_y`, `word` into the normalized AOI schema.
- `load_participant_metadata` optionally reads `participants/participant_data.tsv`.

Run it with a normal preprocessing config:

```yaml
data_collection_name: "PoTeC"
experiment_type: "PoTeC"
run_fixation_correction: false
```

```bash
uv run python -m preprocessing.scripts.run_preprocessing --config_path potec_settings.yaml
```

Example input layout:

```text
data/PoTeC/
├── documentation/
│   ├── lab_config.yaml
│   └── metadata_form.yaml
├── raw_data/                         # or eye-tracking-sessions/
│   ├── reader0_b0_raw_data.tsv
│   └── ...
├── stimuli/
│   └── word_aoi_texts/
│       ├── word_aoi_b0.tsv
│       └── ...
└── participants/                     # optional
    └── participant_data.tsv
```

Recordings are one tab-separated file per reader and text. The real PoTeC files have
columns `time`, `x`, `y` and `pupil_diameter`. Word AOIs come from the PoTeC GitHub
repository. Character-level `.ias` AOIs are not supported by this POC.

Required metadata files:

- `documentation/lab_config.yaml` supplies the eye tracker, sampling rate, screen
  resolution and size, distance, and optional image geometry. Its required fields match
  `LabConfig.load_generic`.
- `documentation/metadata_form.yaml` supplies the administrative, language and technical
  metadata written to the dataset overview. Required fields are
  `administrative.dataset_description`, `administrative.institution` and
  `language_details.script_direction`. The PoTeC example also provides
  `language_details.language_code: "DE"` and collection-site fields under
  `administrative` (`country`, `city`, `lab_number`, `year`).
- `documentation/preflight_spec.yaml` is not used by the generic path and can be removed.

The run writes `preprocessed_data/PoTeC/` with dataset and session overviews, raw data,
fixations, saccades, scanpaths, reading measures, participants and items tables, and the
codebook package with `availability.csv`.

## Connecting another dataset

Create a subclass with the same two required hooks:

```python
from pathlib import Path

import polars as pl

from preprocessing.data_collection import GenericDataCollection
from preprocessing.data_collection.generic_data_collection import (
    RecordingSpec,
    SessionSpec,
)


class MyDatasetDataCollection(GenericDataCollection):
    dataset_type = "MyDataset"
    default_language_code = "EN"

    time_column = "time"
    time_unit = "ms"
    pixel_columns = ["x", "y"]
    pupil_column = "pupil"
    read_csv_kwargs = {"separator": "\t"}

    def discover_sessions(self) -> list[SessionSpec]:
        return [
            SessionSpec(
                session_identifier="subject1",
                participant_id="1",
                recordings=[
                    RecordingSpec(
                        path=Path("data/MyDataset/raw_data/subject1_trial1.tsv"),
                        trial_id="trial1",
                        stimulus_id="text1",
                        stimulus_name="text1",
                    )
                ],
            )
        ]

    def load_aois(self, stimulus_id: str) -> pl.DataFrame:
        # Return the normalized AOI columns listed above.
        ...
```

For CLI use, add the class to the generic experiment-type registry in
`preprocessing/scripts/run_generic_preprocessing.py`. For scripted use, create the
collection and pass it directly to `run_generic_preprocessing(collection)`.
