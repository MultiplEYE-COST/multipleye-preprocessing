(fixation_correction)=

# Fixation Correction

During a recording, the measured gaze positions often shift slightly away from where the
participant actually looked. This is called drift. In reading data, drift can make a fixation
land on the line above or below the line that was actually read, so it would be assigned to the
wrong words.

Correcting this drift is common practice in eye-tracking reading research, but it is often not
reported. In reading data, drift is relatively easy to detect and correct, because the lines of
text give an orientation: it can be said relatively reliably which line the participant was
reading. Fixation correction therefore moves each fixation onto the line that was most likely
being read. Only the position across the lines changes: for horizontal text the vertical position,
for top-to-bottom text the horizontal position (see {ref}`fixation_correction_direction`).

The pEYEpline corrects the fixations after they are detected and before scanpaths and reading
measures are calculated. The correction is **on by default** (`RUN_FIXATION_CORRECTION: true`).
It is recorded in the dataset overview file, so that anyone using the data can see whether and
how the fixations were corrected.

(fixation_correction_direction)=

## Text direction

Fixation correction works for horizontal and for vertical text. The reading direction comes from
`Script_direction` in the lab configuration of each stimulus version, so a data collection that
uses `stimulus_versions`, i.e., different stimulus versions, can contain both horizontal and vertical sessions.

- **Horizontal text** (`ltr`, left to right, and `rtl`, right to left): the lines are horizontal,
  so fixations are moved up or down onto the lines. Their horizontal position stays the same. For
  `rtl`, pymovements is told that the lines are read from right to left.
- **Vertical text from top to bottom** (`ttb`): the lines are vertical columns, so the correction
  happens on the other axis. Fixations are moved left or right onto the columns, and their
  vertical position stays the same. Technically, the pEYEpline turns the page by 90 degrees
  (it swaps the x and y coordinates of the fixations and AOIs), so that the columns become
  horizontal lines for pymovements, and then turns the corrected positions back.
- **Vertical text from bottom to top** (`btt`) is not supported. The pEYEpline stops with an
  error. The current MultiplEYE stimulus generator does not create such stimuli.

See {ref}`configuration_guide` for a mixed-direction `stimulus_versions` example.

## Where it runs

Correction runs after fixation detection and before scanpaths, reading measures and sanity plots.
The raw detected fixations are saved first. The corrected fixations are then used by all later
stages for that session.

(fixation_correction_on)=

## When correction is on

This is the default:

- `fixations/` contains the corrected fixations.
- `fixations_uncorrected/` contains the raw detected fixations.
- `scanpaths/`, `reading_measures/` and sanity plots use the corrected fixations.
- `processing_config.aoi_enlargement` is `none`.
- Corrected fixation files keep the original coordinates in `location_x_original` and
  `location_y_original`.
- The applied algorithm is stored in `correction_algorithm`.

(fixation_correction_off)=

## When correction is off

Set `RUN_FIXATION_CORRECTION: false` to disable correction:

- `fixations/` contains the detected, uncorrected fixations.
- `scanpaths/`, `reading_measures/` and sanity plots use those uncorrected fixations.
- `fixations_uncorrected/` is not written.
- `processing_config.aoi_enlargement` is `half_line_spacing`, which extends each AOI to the space
  between lines.

```{figure} ../_static/fixation_correction_before_after.png
---
name: fixation-correction-before-after
alt: Fixation positions on a stimulus page before and after drift correction
width: 100%
---
Fixation positions on one stimulus page. Red points are before correction. Blue points are after
correction. Grey lines connect the original and corrected positions. Fixations on the final dot
overlap before and after correction and stay at the dot.
```

All output folders are subfolders of the processed data collection folder:

```text
preprocessed_data/<dcn>/
├── fixations/
│   └── <session>_<trial>_<stimulus>_fixation.csv
├── fixations_uncorrected/
│   └── <session>_<trial>_<stimulus>_fixation.csv
├── scanpaths/
├── reading_measures/
└── sanity_checks/
```

`fixations_uncorrected` is therefore part of the processed data collection, not a top-level
project folder and not a folder inside `internal/`.

## Settings

The settings for fixation correction are in the configuration file, in the part "Methodological
settings" (see {ref}`configuration_guide`). The default values are the ones used for MultiplEYE.
You may change them, but think carefully before you do, because they directly affect your
results, and report any change, for example in the methods section of your paper.

```yaml
RUN_FIXATION_CORRECTION: true
fixation_correction_algorithm: "wisdom_of_the_crowd"
fixation_correction_kwargs: {}
```

- `RUN_FIXATION_CORRECTION`: whether fixations are corrected (default: `true`). Correction is the
  recommended way of processing new data collections.
  - `true`: the corrected fixations are used for everything that follows: scanpaths, reading
    measures and the plots in the sanity check reports. The original, uncorrected fixations are
    kept in `fixations_uncorrected/` (see {ref}`fixation_correction_on`).
  - `false`: no correction is done. Instead, each AOI is extended by half the space between two
    lines, so that fixations slightly above or below a line can still be assigned to it. This is
    called AOI enlargement (see {ref}`fixation_correction_off`).
- `fixation_correction_algorithm`: which correction method is used (default:
  `"wisdom_of_the_crowd"`).
  - `"wisdom_of_the_crowd"` (short form: `"woc"`) runs all available methods. Each method
    suggests a line for each fixation, and the line chosen by most methods is used. No additional
    settings are needed; each method uses its own default values.
  - You can also use a single method: `attach`, `chain`, `cluster`, `compare`, `merge`, `regress`,
    `segment`, `slice`, `split`, `stretch` or `warp`.
- `fixation_correction_kwargs`: additional settings for the correction methods, for example
  `{"x_thresh": 250.0}` (default: `{}`, no additional settings). A setting is passed to every
  method that accepts it, so use this with care.

The name of the folder for the uncorrected fixations is set with `fixations_uncorrected_folder`
(default: `"fixations_uncorrected/"`). This is one of the settings that should not be changed.

Two things that matter for fixation correction are **not** settings in the configuration file,
because they are determined by how the stimuli were created:

- **The reading direction** is read from `Script_direction` in the lab configuration of each
  stimulus version. Missing values default to `ltr`. See {ref}`fixation_correction_direction`.
- **The position of the final dot** is read from the lab configuration of the stimuli. See
  {ref}`final_fixation_dot`.

(final_fixation_dot)=

## Final fixation dot

Each stimulus page ends with a fixation dot. Dot positions can differ by language and collection, so
the pipeline reads the geometry from the stimulus config and does not hardcode a position.

Newer stimulus configs write the final-dot geometry directly:

```python
POS_BOTTOM_DOT_X_PX = 1236
POS_BOTTOM_DOT_Y_PX = 920
FIX_DOT_RADIUS = 8
```

When those keys are absent, `LabConfig` derives the same values from the existing config with the
image generator geometry:

```python
is_ltr = FIX_DOT_X < IMAGE_WIDTH_PX / 2

POS_BOTTOM_DOT_X_PX = (
    IMAGE_WIDTH_PX - MIN_MARGIN_RIGHT_PX
    if is_ltr
    else MIN_MARGIN_LEFT_PX
)

POS_BOTTOM_DOT_Y_PX = int(
    IMAGE_HEIGHT_PX - 2 * RESOLUTION[1] / SCREEN_SIZE_CM[1]
)

FIX_DOT_RADIUS = max(int(0.1 * MIN_MARGIN_LEFT_PX), 7)
```

The radius therefore depends on the horizontal screen DPI. It ranges from 7 to 9 pixels in the
current collections. It is not a fixed constant.

`LabConfig` stores the result in `final_fix_dot_x`, `final_fix_dot_y` and
`final_fix_dot_radius`. If correction is active and the geometry cannot be derived, the run stops
with an error. There is no AOI fallback for the final dot.

A fixation counts as a dot fixation only when it is outside the text AOI bounds, with a
direction-aware tolerance, and within a tolerance around the dot centre. The tolerance is the
larger of four dot radii and the distance from the dot to the nearest text edge, because gaze
positions on the dot can be several dot radii away from its centre. This works for horizontal
text with a bottom dot and for TTB text with a bottom-left dot. Dot fixations are removed from the
correction input before pymovements runs. Correction therefore uses only the real text lines. The
dot fixations are reinserted unchanged afterwards. This avoids a fake dot line and prevents text
fixations near the last line or column from snapping to the dot.

## Dataset overview and codebook

The dataset overview records the resolved settings in `processing_config`:

```yaml
processing_config:
  fixation_correction: true
  fixation_correction_algorithm: wisdom_of_the_crowd
  fixation_correction_kwargs: {}
  aoi_enlargement: none
```

The codebook has matching fields:

- `dataset.processing_config.fixation_correction`
- `dataset.processing_config.fixation_correction_algorithm`
- `dataset.processing_config.fixation_correction_kwargs`

When `fixation_correction` is `true`, the corrected fixations feed scanpaths and reading measures
and `aoi_enlargement` is `none`. When it is `false`, the algorithm and kwargs are recorded for
reproducibility but were not applied, and the fixation, scanpath and reading-measure outputs are
uncorrected.

## Recalculation

Cached fixation files are reused only when they match the current correction setting and algorithm.
Changing `RUN_FIXATION_CORRECTION` or `fixation_correction_algorithm` invalidates cached fixations.
The next run detects fixations again, applies or skips correction, and rewrites the affected
downstream outputs.

## Current limitations

- The pipeline temporarily pins pymovements to the commit that contains the correction API. The pin
  is removed when a pymovements release includes it.
- Vertical correction is implemented locally by transposing the geometry. Native vertical support
  in pymovements is a follow-up.
