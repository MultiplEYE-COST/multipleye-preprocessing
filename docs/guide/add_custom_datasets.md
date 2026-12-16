(custom_datasets_guide)=

# Datasets other than MultiplEYE and MeRID

The pipeline has a minimal generic path for datasets supplied as parsed CSV/TSV samples.
PoTeC is the first supported dataset. The generic path does not perform EDF/ASC
conversion, preflight checks, questionnaire processing, psychometric tests, sanity checks
or MultiplEYE stimulus-version handling.

## PoTeC

Place the dataset in `data/PoTeC/` and set the preprocessing config to:

```yaml
data_collection_name: "PoTeC"
experiment_type: "PoTeC"
run_fixation_correction: false
```

PoTeC has no MultiplEYE final fixation dot, so either set `run_fixation_correction: false`
or let the generic runner skip correction with a warning.

Expected input layout:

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

Recordings are one tab-separated file per reader and text, named
`reader{reader_id}_{text_id}_raw_data.tsv`, with columns `time`, `x`, `y` and
`pupil_diameter`. One reader is one session and one text is one trial. The reader ID is
the participant ID.

Word AOIs come from the PoTeC GitHub repository
(`stimuli/word_aoi_texts/word_aoi_{text_id}.tsv`) with columns `start_x`, `start_y`,
`end_x`, `end_y` and `word`. Character-level `.ias` AOIs are not supported by this POC.

Metadata is required:

- `documentation/lab_config.yaml` supplies the eye tracker, sampling rate, screen
  resolution and size, distance, and optional image geometry. Its required fields match
  `LabConfig.load_generic`.
- `documentation/metadata_form.yaml` supplies the administrative, language and technical
  metadata written to the dataset overview. Required fields are
  `administrative.dataset_description`, `administrative.institution` and
  `language_details.script_direction`. Add `language_details.language_code` (for example
  `DE`); without it the PoTeC adapter logs a warning and falls back to `DE`.
- `documentation/preflight_spec.yaml` is not used by the generic path.

Run the pipeline with the normal entry point:

```bash
uv run python -m preprocessing.scripts.run_preprocessing --config_path potec_settings.yaml
```

Outputs are written to `preprocessed_data/PoTeC/` in the same shape as MultiplEYE:
dataset and session overview YAML files, raw data, fixations, saccades, scanpaths,
reading measures, participants and items tables, and the codebook package with
`availability.csv`.

## Connecting another dataset

A dataset class subclasses `GenericDataCollection` and implements two required hooks:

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
        # Find recordings, group them into sessions and assign trial/stimulus ids.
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
        # Return normalized AOIs with:
        # char_idx, char, top_left_x, top_left_y, width, height,
        # char_idx_in_line, line_idx, page, unit_of_analysis,
        # unit_of_analysis_idx, unit_of_analysis_idx_in_line.
        ...
```

Optional hooks let a class connect extra data where it exists:

- `load_participant_metadata()` returns participant metadata keyed by participant ID.
- `load_item_metadata()` returns item metadata keyed by stimulus ID.
- `load_metadata_form()` and `load_lab_configuration()` override the default
  `documentation/lab_config.yaml` and `documentation/metadata_form.yaml` loading.
- `load_session_gaze(session)` overrides CSV gaze loading when a dataset needs different
  logic.

The shared runner then loads samples, computes data loss, detects fixations and saccades,
maps AOIs, writes scanpaths and reading measures, and writes the generic overview,
participant/item and codebook outputs. Fields not emitted by the generic path are marked
unavailable in `availability.csv` instead of being filled with guessed values.
