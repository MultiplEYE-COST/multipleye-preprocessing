(configuration_guide)=

# Configuration

Before you run the pEYEpline, you tell it how your data should be processed. You do this in one
settings file, the **configuration file**. This page explains how this file works and what every
setting in it means.

The configuration file has three purposes:

1. **All settings are in one place.** Every decision about how your data is processed is made in
   this one file, not in the code. For the datasets that are currently supported, you usually do
   not need to change any code at all. Other datasets, especially complex ones, may need some
   changes to the code. Even then, all settings still belong in the configuration file.
2. **Settings are easy to change.** If you want to try a different setting, you change one line
   in the file and run the pEYEpline again.
3. **All your decisions are documented.** Preprocessing eye-tracking data involves many decisions,
   for example which method is used to detect fixations, or which sessions are excluded. In
   research, these decisions are often not reported, which makes results hard to reproduce and
   compare. The pEYEpline therefore records your settings together with the processed data, so
   that anyone using the data later can see exactly how it was processed. See
   {ref}`where_settings_are_recorded`.

```{note}
Currently, the pEYEpline supports the MultiplEYE and MeRID datasets. The configuration file
described on this page is made for these two datasets. Support for other
eye-tracking-while-reading datasets is planned. These will use a more general configuration file.
```

## What the configuration file looks like

The configuration file is a plain text file in the YAML format (file ending `.yaml`). YAML is a
simple way of writing settings: each line contains the name of a setting, a colon, and its value.
You can open and edit it with any text editor, for example Notepad (Windows), TextEdit (Mac) or
the editor you use for programming, if you have one.

```yaml
# Lines that start with a hash sign (#) are comments. They are ignored by the pEYEpline and
# only explain the settings to you.
data_collection_name: "MultiplEYE_EN_UK_London_1_2026"
recalculate: false
include_sessions: ["001_EN_UK_1_ET1", "002_EN_UK_1_ET1"]
```

A few things to keep in mind when editing the file:

- **Text values** are written in quotation marks, for example `"MultiplEYE"`.
- **Yes/no settings** are written as `true` (yes) or `false` (no), without quotation marks.
- **Lists** are written in square brackets, with the items separated by commas, for example
  `["001_EN_UK_1_ET1", "002_EN_UK_1_ET1"]`. An empty list is `[]`.
- **Indentation matters** for settings that contain other settings (for example
  `stimulus_versions` below). Use spaces, not tabs, and keep the indentation as shown in the
  examples.
- **Capital letters in setting names do not matter.** `recalculate` and `RECALCULATE` are the same
  setting. On this page, setting names are written as they appear in the template file.
- If you leave a setting out, the pEYEpline uses its **default value**. The default values are
  listed on this page.

## Where the pEYEpline looks for the configuration file

There are three ways to tell the pEYEpline which configuration file to use. They are listed here
from the most common to the least common.

1. **A file called `multipleye_settings_preprocessing.yaml` in the current folder.** This is the
   folder that your terminal is currently in, usually the main folder of the repository. This is
   the most common way of using the pEYEpline. You do not have to create this file yourself: the
   first time you run the pEYEpline, it creates the file for you, and you then fill it in (see
   {ref}`first_run`).
2. **A file you name when starting the pEYEpline.** You can tell the pEYEpline which file to use
   by adding `--config_path` and the location of the file to the command you type in the
   terminal:

   ```bash
   uv run run_preprocessing --config_path path/to/your_config.yaml
   ```

   or, if you have already activated the environment of the pEYEpline (see
   {ref}`getting_started`):

   ```bash
   run_preprocessing --config_path path/to/your_config.yaml
   ```

   This is useful if you have several configuration files, for example one per data collection.

3. **A file named in the `MULTIPLEYE_CONFIG` environment variable.** An environment variable is
   a setting of your terminal. Most users do not need this option. It is mainly useful on servers
   or for automated runs.

If more than one of these files exists, the pEYEpline uses only one of them: a file named with
`--config_path` comes first, then a file named in `MULTIPLEYE_CONFIG`, and only then
`multipleye_settings_preprocessing.yaml` in the current folder.

(first_run)=

## Your first run: creating the configuration file

If the pEYEpline does not find any configuration file, it creates one for you. This is the
easiest way to get started:

1. Run the pEYEpline once:

   ```bash
   uv run run_preprocessing
   ```

2. The pEYEpline copies a template (a pre-filled example file) to
   `multipleye_settings_preprocessing.yaml` in your current folder, shows a message with
   instructions, and **stops**. No data is processed yet.
3. Open `multipleye_settings_preprocessing.yaml` in a text editor. At the very least, replace
   `REPLACE_WITH_YOUR_COLLECTION_NAME` with the name of your data collection (see
   `data_collection_name` below). Check the other settings in the "COMMON SETTINGS" part of the
   file as well.
4. Save the file and run the same command again. The pEYEpline now processes your data.

The template contains a short comment for each setting. This page explains the same settings in
more detail.

(where_settings_are_recorded)=

## Where your settings are recorded

To make preprocessing transparent, the pEYEpline saves your settings together with the processed
data:

- **A copy of your configuration file** is saved in the `metadata/` folder of the output folder
  (see `output_dir`). This way, you always know which file was used for a run.
- **The dataset overview file** `<data_collection_name>_overview.yaml` in the output folder
  contains a section called `processing_config`. It lists the values of all settings that
  change how the data is processed, for example the event detection settings, the fixation
  correction settings and the units of analysis.
- **The thresholds of the sanity checks** that were used to check the data against the
  MultiplEYE standards are saved in `quality_thresholds.yaml` in the output folder.

If you share your data or publish results based on it, these files document how the data was
processed. The sections below say for each group of settings where it is recorded.

## The settings

The settings are explained in the same order as they appear in the template file. The template
is divided into four parts:

1. **Required settings:** settings you must fill in.
2. **Common settings:** settings you should check and, where needed, change for your data
   collection.
3. **Methodological settings:** settings that directly affect your results. You may change them,
   but only after careful consideration, and you should report any change.
4. **Settings that should not be changed:** settings with fixed values that should stay as they
   are.

### 1. Required settings

#### `data_collection_name`

**This is the only setting you must always change.** It is the unique name of your data
collection. The pEYEpline uses it to find your raw data and to name the output folders and
files.

- **Format (MultiplEYE):** `MultiplEYE_[LANGUAGE]_[COUNTRY]_[CITY]_[LAB_NUMBER]_[YEAR]`
- **Example:** `MultiplEYE_EN_UK_London_1_2026`

For MultiplEYE, you received this name from the MultiplEYE project. It must have exactly these
six parts, separated by underscores (`_`). If it does not, the pEYEpline may not find your data
or may save the output in the wrong place.

The name is also called **DCN** (short for "data collection name") in some places, for example in
folder names such as `stimuli_<dcn>/`.

### 2. Common settings

These are the settings you are most likely to check and change. Some of them, for example
`stimulus_versions` or `participant_groups`, are only needed in special cases. This is explained
for each setting.

#### `experiment_type`

Which kind of experiment your data comes from. This decides which experiment-specific rules the
pEYEpline applies, for example how many trials a complete session has.

- **Possible values:** `"MultiplEYE"` or `"MeRID"`
- **Default:** `"MultiplEYE"`

#### `recalculate`

Whether sessions that have already been processed should be processed again.

- `false` (default): sessions that already have processed output are skipped. This saves time
  when you add new sessions to a data collection that you have processed before.
- `true`: all sessions are processed again, and existing output is replaced.

Set this to `true`:

- whenever you change any of the input files, for example the stimulus order or the stimuli
  themselves;
- whenever you change a setting that affects the processing, for example an event detection
  setting;
- once after updating the pEYEpline to a new version, so that all output was created with the
  same version.

#### `include_sessions` and `exclude_sessions`

With these two lists, you can choose which sessions are processed. A session is identified by
its session ID, which is the name of its folder, for example `"001_EN_UK_1_ET1"`.

- `include_sessions`: if this list is **not** empty, **only** the sessions in the list are
  processed. Example: `include_sessions: ["001_EN_UK_1_ET1", "002_EN_UK_1_ET1"]`
- `exclude_sessions`: the sessions in this list are **not** processed.
- **Default:** both lists are empty (`[]`), which means that all sessions are processed.

This is useful if you only want to look at a few sessions, or if you want to leave out a session
that you know is broken.

```{important}
If you exclude sessions from your final dataset, please document why. Excluding data is one of
the decisions that should be reported, so that others can understand your dataset.
```

#### `include_pilots`

Whether to also process the pilot sessions. Pilot sessions are test recordings made before the
real data collection, for example to try out the setup. They are stored in a separate folder,
`pilot_sessions/`.

- **Default:** `false` (pilot sessions are not processed)

#### `expected_sampling_rate_hz`

The sampling rate of your eye tracker, in Hertz (Hz), which has been used to record the data.

- **Default:** `1000`

The pEYEpline uses this value to check whether the recordings have the expected sampling rate.
If your lab recorded sessions with different sampling rates, enter the one that was used most
often.

#### `plot_aoi_overlay`

Whether the character AOIs are drawn on the plots that show the text in the background. The
pEYEpline creates plots for checking the data (see {ref}`sanity_check_report`). On these plots,
the text the participant read is shown in the background, together with the fixations.

- `true` (default): the boxes around the characters are drawn on top of the text. This makes it
  easier to see which character a fixation was mapped to.
- `false`: only the text itself is shown.

#### `copy_aoi_images_overlay`

Whether the images with the drawn AOIs are also copied to the output folder.

- **Default:** `false`

(custom_uoa_settings)=

#### Custom units of analysis: `custom_uoas`, `uoa_column`, `uoa_idx_column`, `uoa_level`

A *unit of analysis* (UoA) is the piece of text that reading measures are calculated for, for
example the total reading time of a word. The pEYEpline does not create these units itself.
They come with the AOI files that are delivered together with the stimuli (for MultiplEYE, the
MultiplEYE AOI files). In these files, the units are white-space-delimited words, and by default
the pEYEpline simply uses them as they are.

This assumption does not work for all languages or research questions. For example, a language may
not use white spaces between words, or you may want to analyse morphemes instead of words. In that
case, you can provide your own units.

- `custom_uoas`: `true` to use your own units of analysis, `false` (default) to use the
  white-space-delimited default units.
- `uoa_column`: the name of the column in your custom files that contains the text of each unit
  (default: `"unit_of_analysis"`).
- `uoa_idx_column`: the name of the column in your custom files that contains the number (index)
  of each unit (default: `"unit_of_analysis_idx"`).
- `uoa_level`: a short description of what your units are, for example `"words"` or
  `"morphemes"` (default: `"white-space delimited"`). It does not change how the data is
  processed. It is only recorded as information about your data.

**How to provide custom units:** Put your files in a folder called `custom_units_of_analysis`
inside the stimulus folder. Each file must have exactly the same name as the AOI file it belongs
to. Besides your two unit columns, each file must contain the columns `char`, `char_idx` and
`page`. The characters, their numbers and their pages must match the original AOI file exactly.
Only the assignment of characters to units may differ.

**What happens during processing:**

- If `custom_uoas` is `true` but the `custom_units_of_analysis` folder is missing, the pEYEpline
  stops with an error.
- If a file for a text is missing, or if its characters do not match the AOI file, the pEYEpline
  stops with an error. This makes sure that your units are never applied to the wrong text.
- If a file for the comprehension questions is missing, the pEYEpline shows a warning and uses
  the default units for those questions.
- Your custom units replace the default units, so all later steps, such as reading measures, use
  your units. The default units are still saved in the `provenance/aoi_default/` folder of the
  prepared stimuli, so you can always compare the two.

**Where it is recorded:** all four settings are recorded in the `processing_config` section of
the dataset overview file, together with whether default or custom units were used
(`uoa_source`). This way, anyone using the data can see which units the reading measures are
based on.

#### Switching processing steps on and off

The pEYEpline consists of several processing steps (see {ref}`pipeline_stages`). With these
settings, you can switch individual steps off. All steps are switched on (`true`) by default.

Switching steps off is mainly useful while checking or testing something, because the run is
faster. For your final processed data, all steps should be switched on.

- `RUN_PREFLIGHT_CHECK`: check before processing whether all required input files are present.
- `RUN_FIXATION_DETECTION`: detect fixations.
- `RUN_SACCADE_DETECTION`: detect saccades.
- `RUN_READING_MEASURES`: calculate reading measures, such as how long each word was read (see
  {ref}`reading_measures`).
- `RUN_COMPREHENSION_ANSWERS`: collect the participants' answers to the comprehension questions.
- `RUN_SANITY_CHECKS`: create the sanity check reports.
- `RUN_PSYCHOMETRIC_TESTS`: process and score the psychometric tests.

#### Converting the raw recordings: `force_reconvert_asc` and `edf2asc_workers`

Before processing, the raw EyeLink recordings (`.edf` files) are converted into a text format
(`.asc` files) with the program `edf2asc`.

- `force_reconvert_asc`: `false` (default) skips the conversion if the `.asc` file already
  exists. `true` converts all files again.
- `edf2asc_workers`: how many files are converted at the same time (default: `4`). If you leave
  this setting out, the pEYEpline uses 4 or the number of processor cores of your computer,
  whichever is smaller. A higher number can make the conversion faster on powerful computers.


(stimulus_content_versions)=

#### Stimulus content versions: `stimulus_versions`

**You only need this setting if your lab used more than one version of the stimuli.** This can
happen, for example, if spelling or grammar errors in the texts were corrected in the middle of
the data collection. Then some participants read the old version and others the new one. The
pEYEpline needs to know which participant saw which version, so that their eye movements are
matched to the correct text.

Each version of the stimuli is stored in its own folder:

- The **default version** is in the folder `stimuli_<data_collection_name>/` (without an ending).
- Each **other version** is in a folder with an extra ending (a "suffix"), for example
  `stimuli_<data_collection_name>_v2/` for a version called `v2`.

In the configuration file, you list which participants saw which non-default version:

```yaml
stimulus_versions:
  default_version: null
  versions:
    v2:
      - "008"
      - "010"
```

This means: participants `008` and `010` saw the version in the folder ending in `_v2`. All other
participants saw the default version.

For the collection `MultiplEYE_XX_XX_Example_1_2026`, the default folder is
`stimuli_MultiplEYE_XX_XX_Example_1_2026/` and the `v2` folder is
`stimuli_MultiplEYE_XX_XX_Example_1_2026_v2/`.

Rules:

- `default_version: null` means that the default version is the folder without an ending. You
  can also write an ending here, for example `"v2"`, if that is your default.
- Only list participants who saw a **non-default** version.
- Each participant may appear in **only one** version.
- The name of a version (for example `v2`) is only used to find the folder. It does not change
  any other setting.

If you leave the `versions` list empty (as in the template), all participants use the default
version.

##### Sessions with different reading directions

Some data collections contain sessions in which the text was shown in different reading
directions, for example from left to right in some sessions and from top to bottom in others. In
that case, each reading direction needs its own stimulus folder, and you assign participants to
these folders with `stimulus_versions` as described above. The name of the version can be
anything, for example `vertical`, `v2` or `ttb`. The name itself does not set the direction.

The reading direction is set in the lab configuration file inside each stimulus folder, in the
field `Script_direction`. This value must match the direction that was used when the stimuli were
created. It is not something you can choose freely during preprocessing. A version with vertical
text from top to bottom has:

```json
"Script_direction": "ttb"
```

A version with horizontal text from left to right normally has `"ltr"`. If the field is missing,
`"ltr"` is assumed. The pEYEpline reads the lab configuration separately for each session, so the
steps that depend on the reading direction (such as AOI enlargement, fixation correction and the
handling of the final dot on each page) use the direction of the stimuli that this session
actually saw.

**Where it is recorded:** the dataset overview file lists which sessions used which reading
direction, in the field `administrative.script_directions`.

#### Participant groups: `participant_groups`

**This setting is optional.** Normally, each participant has one participant ID (PID), for
example `006`, and gets one row in the participant table `participants.csv` (see
{ref}`participants_table`). Sometimes this is not the case, for example:

- one person was accidentally given two different PIDs, for example `006` and `007`;
- the data of one PID was accidentally recorded in several sessions, but only one of them is
  valid and should be used.

With `participant_groups`, you tell the pEYEpline which PIDs and sessions belong to the same
person:

```yaml
participant_groups:
  - label: "006"
    pids: ["006", "007"]
  - label: "010"
    pids: ["010"]
    sessions: ["010_EN_UK_1_ET1"]
```

This means:

- The first group combines PIDs `006` and `007` into one participant called `006`. All sessions
  of both PIDs are included.
- The second group uses only the session `010_EN_UK_1_ET1` for participant `010`. Other sessions
  of PID `010` are not included.

Rules:

- If a group only lists `pids`, all sessions of these PIDs are included.
- If a group lists `pids` and `sessions`, only the listed sessions are included.
- Each `label` must be a 3-digit ID and may only be used once.
- Each PID may appear in only one group.

In the template, this setting is commented out (each line starts with `#`). To use it, remove the
`#` at the beginning of the lines and fill in your own values.

#### Participant questionnaire: `allow_pq_fallback`

In MultiplEYE, participants fill in a questionnaire, for example about
their age and the languages they speak. To turn the raw answers into standardised values, the
pEYEpline needs two Excel files (also called workbooks): one that contains the questions, the
answer options and the instructions, and one that contains the language codes.

The pEYEpline looks for these files in the data collection folder, either in a folder called
`participant_questionnaire_<lang>_<country>_<lab>/` or in `documentation/questionnaire/`. It
copies them to `<output_dir>/documentation/questionnaire/`, together with two files it creates
from them, `pq_codebook.yaml` and `pq_mapping_<lang>.yaml`.

- `false` (default): the files are required. If they are missing, the pEYEpline stops during the
  first check of the input files (the preflight check) and tells you which file is missing.
- `true`: if the files are missing, the pEYEpline continues anyway and shows a warning. In this
  case:
  - answers that cannot be translated into the standardised values stay empty in the participant
    table, but the original answers remain in the raw questionnaire file (a JSON file);
  - languages are kept as written in the language of the data collection, instead of being
    converted into standard two-letter language codes (ISO 639-1, for example `en` for English).

Only set this to `true` if you cannot get the files. The resulting participant table will be less
complete. This option is typically used if the files are not yet available, for example if the data
collection is still ongoing.

#### Psychometric test folders: `psychometric_test_mapping`

This setting tells the pEYEpline in which folder the raw data of each
psychometric test can be found. On the left of each line is the name of the test as it is used
in the participant files; on the right is the name of its folder inside
`psychometric_test_<lang>_<country>_<lab>/`.

```yaml
psychometric_test_mapping:
  plab: PLAB
  ran: RAN
  stroop_flanker: Stroop_Flanker
  wmc: WMC
  wiki_vocab: WikiVocab
```

The pEYEpline knows the following tests. Each is stored under a standard test name in the output:

| Name in the participant files | Standard test name in the output |
|-------------------------------|----------------------------------|
| `plab`                        | `plab`                           |
| `ran`                         | `ran`                            |
| `stroop_flanker`              | `stroop` and `flanker`           |
| `wmc`                         | `lwmc`                           |
| `wiki_vocab`                  | `wiki_vocab`                     |


**Where it is recorded:** in the `processing_config` section of the dataset overview file.

(language_tree_settings)=

#### Language Tree

TBD!

#### Codebook Availability

TBD!

### 3. Methodological settings

These settings decide how fixations and saccades are found in the recordings and how fixation correction is applied.
They directly affect your results, for example the reading measures.

The default values are the ones used for MultiplEYE. **You may change them** if they do not suit
your data or your research question. They do not have to be the same as in MultiplEYE. However:

- **Think carefully** before changing them. Do not change them without a clear reason.
- **Report every change**, for example in the methods section of your paper, so that others can
  understand and compare your results.

All values that were used are recorded in the `processing_config` section of the dataset overview
file, whether you changed them or not.

#### Detecting fixations and saccades

These settings control how fixations and saccades are detected in the raw samples, and how the
gaze velocity (how fast the eyes move) is calculated for this. The pEYEpline uses the event detection methods of the
[pymovements](https://pymovements.readthedocs.io/en/stable/) package.

**Which eye is used:**

- `detection_eye`: which eye's data is used to detect fixations and saccades. `"auto"` (default)
  chooses automatically. Other options are `"left"` and `"right"`.

**Fixations:**

- `fixation_method`: the method used to detect fixations (default: `"ivt"`).
  - `"ivt"` (velocity threshold): all samples with a gaze velocity below a threshold
    are counted as part of a fixation.
  - `"idt"` (dispersion threshold): all samples in which the eye positions stay close together
    are counted as part of a fixation.
- `fixation_minimum_duration_ms`: the shortest possible fixation, in milliseconds (default:
  `100`). Shorter fixations are not counted.
- `fixation_velocity_threshold`: for `"ivt"`, the gaze velocity below which the eyes count as
  resting, in degrees of visual angle per second (default: `20.0`).
- `fixation_dispersion_threshold`: for `"idt"`, how close together the eye positions must stay
  (default: `1.0`).
- `fixation_include_nan`: what happens when data is missing in the middle of a fixation, for
  example because of a blink. `false` (default) means that a fixation is split at missing data.

**Saccades:**

- `saccade_method`: the method used to detect saccades (default: `"microsaccades"`). Despite its
  name, this method detects saccades of all sizes.
- `saccade_minimum_duration`: the shortest possible saccade, counted in samples (default: `6`).
  At 1000 Hz, one sample is one millisecond.
- `saccade_threshold`: how the gaze velocity threshold for a saccade is determined (default:
  `"engbert2015"`). With this default, the threshold is calculated separately for each recording,
  based on how much the eye position varies in that recording.
- `saccade_threshold_factor`: how many times higher than the usual gaze velocity a movement
  must be to count as a saccade (default: `6.0`).
- `saccade_minimum_threshold`: the lowest possible gaze velocity threshold (default: `1.0e-10`). This only
  prevents technical problems with recordings that have almost no variation.
- `saccade_include_nan`: what happens when data is missing in the middle of a saccade. `false`
  (default) means that a saccade is split at missing data.

**Calculating the gaze velocity:**

- `velocity_estimation_method`: how the gaze velocity is calculated from the recorded
  positions (default: `"savitzky_golay"`). The default smooths the data a little before
  calculating the gaze velocity, which reduces the effect of measurement noise. Other options are
  `"preceding"`, `"neighbors"`, `"fivepoint"` and `"smooth"`.
- `velocity_smoothing_window_ms`: how many milliseconds of data are used together when
  calculating the gaze velocity (default: `50`).
- `velocity_polynomial_degree`: a technical setting of the `"savitzky_golay"` method (default:
  `2`).
- `velocity_padding`: how the `"savitzky_golay"` method handles the start and end of a recording
  (default: `"nearest"`).

**Where it is recorded:** all of these settings are recorded in the `processing_config` section
of the dataset overview file.

#### Correcting fixation positions

These settings control the correction of vertical drift, which can cause fixations to be
assigned to the line above or below the line that was actually read. Fixation correction moves
the fixations back onto the lines of text. The pEYEpline uses the drift correction methods of
pymovements for this. See {ref}`fixation_correction` for details and
examples.

Fixation correction is switched on by default and is the recommended way of processing new data
collections.

- `RUN_FIXATION_CORRECTION`: whether fixations are corrected (default: `true`).
  - `true`: the corrected fixations are used for everything that follows: scanpaths, reading
    measures and the plots in the sanity check reports. The original, uncorrected fixations are
    kept in the folder `fixations_uncorrected/` in the output folder.
  - `false`: no correction is done. Instead, the AOIs (the boxes around the characters) are made
    a little larger, by half the space between two lines. This way, fixations that are slightly
    above or below a line can still be assigned to it. This is called AOI enlargement.
- `fixation_correction_algorithm`: which correction method is used (default:
  `"wisdom_of_the_crowd"`). The default combines all available methods: each method suggests a
  line for each fixation, and the line chosen by most methods is used. You can also use a single
  method: `attach`, `chain`, `cluster`, `compare`, `merge`, `regress`, `segment`, `slice`,
  `split`, `stretch` or `warp`. The short form `"woc"` means the same as
  `"wisdom_of_the_crowd"`.
- `fixation_correction_kwargs`: additional settings for the correction methods, for example
  `{"x_thresh": 250.0}` (default: `{}`, no additional settings). A setting is passed to every
  method that accepts it, so use this with care.

Two things that matter for fixation correction are **not** settings in the configuration file,
because they are determined by how the stimuli were created:

- **The position of the final dot** on each page (the dot participants look at to go to the next
  page) is read from the lab configuration in the stimulus folder (`POS_BOTTOM_DOT_X_PX`,
  `POS_BOTTOM_DOT_Y_PX` and `FIX_DOT_RADIUS`). For older stimulus folders without these values,
  the pEYEpline calculates the position from the layout of the stimuli.
- **The reading direction** is also read from the lab configuration (`Script_direction`), see
  {ref}`stimulus_content_versions`.

**Where it is recorded:** whether correction was used, the method and the additional settings
are recorded in the `processing_config` section of the dataset overview file. The field
`aoi_enlargement` shows whether the AOIs were enlarged (`half_line_spacing`) or not (`none`).

### 4. Settings that should not be changed

The values of the following settings are fixed on purpose. Changing them can break the processing,
make the output inconsistent with this documentation and the codebook, or make your data
incomparable with other data collections. They are documented here so that you know what they do
and can understand the values recorded with the output.

#### Quality check thresholds

*(MultiplEYE standards)* These settings are used in the sanity check reports (see
{ref}`sanity_check_report`) to check whether the data collection follows the MultiplEYE
standards. For example, they check whether the prescribed number of validations was done (one
before each trial). This way, the MultiplEYE team can make sure that the experimenters followed
the instructions. The checks can also point to possible problems in a session, so that it can be
looked at more closely by hand.

```{important}
These thresholds do **not** tell you whether the data is of good quality. The quality of
eye-tracking data is very hard to estimate, and passing these checks is not a reliable sign of
good quality. The thresholds also do **not** remove any data.
```

Validation errors are given in degrees of visual angle.

- `acceptable_num_calibrations`: the lowest and highest acceptable number of calibrations per
  session (default: `[3, 30]`).
- `acceptable_num_validation`: the lowest and highest acceptable number of validations per
  session (default: `[13, 30]`).
- `acceptable_avg_validation_scores`: the acceptable range for the average validation error, in
  degrees (default: `[0.0, 0.8]`).
- `acceptable_max_validation_scores`: the acceptable range for the worst (largest) validation
  error, in degrees (default: `[0.0, 1.5]`).
- `acceptable_validation_errors`: which validation ratings count as acceptable (default:
  `["GOOD"]`). Each validation is rated `GOOD`, `MODERATE` or `BAD`, using the two settings
  below.
- `single_validation_good_max`: a single validation with an error up to this value is rated
  `GOOD` (default: `0.305`).
- `single_validation_moderate_max`: a single validation with an error up to this value (but above
  the `GOOD` limit) is rated `MODERATE`. Anything above is rated `BAD` (default: `0.45`).
- `acceptable_data_loss_ratios`: the acceptable share of missing data, between 0 (nothing missing)
  and 1 (everything missing) (default: `[0.0, 0.1]`, meaning up to 10% missing data).
- `acceptable_recording_durations`: the acceptable length of a session, in seconds (default:
  `[600, 7200]`, meaning 10 minutes to 2 hours).
- `acceptable_num_practice_trials`: the expected number of practice trials (default: `2`).
- `acceptable_num_trials`: the expected minimum number of trials (default: `10`). A trial is one
  text that the participant reads.
- `acceptable_num_completed_trials`: the minimum number of completed trials before a session is
  marked as incomplete (default: `6`). A full MultiplEYE session has 12 trials. A MeRID session
  that was split into two parts has 6. A session that was interrupted, for example because the
  experiment crashed, has fewer than 6.

**Where it is recorded:** the thresholds that were used are saved in `quality_thresholds.yaml`
in the output folder.

#### Psychometric test thresholds

*(MultiplEYE)* Besides the reading experiment, MultiplEYE participants complete several
psychometric tests, which measure abilities such as vocabulary knowledge or attention (see
{ref}`psychometric_tests`). For some tests, the pEYEpline removes answers that were given
implausibly fast or slow before scoring them, because such answers are probably not real answers
(for example, the participant pressed a key by accident).

- `psym_wikivocab_min_rt` / `psym_wikivocab_max_rt`: shortest and longest accepted reaction time
  for the WikiVocab test, in seconds (default: `0.2` / `.inf`).
- `psym_stroop_min_rt` / `psym_stroop_max_rt`: shortest and longest accepted reaction time for
  the Stroop test, in seconds (default: `0.2` / `.inf`).
- `psym_flanker_min_rt` / `psym_flanker_max_rt`: shortest and longest accepted reaction time for
  the Flanker test, in seconds (default: `0.0` / `.inf`).

`.inf` means "infinite", so there is no upper limit.

**Where it is recorded:** in the `processing_config` section of the dataset overview file.

#### Missing data

- `data_loss_missingness_column`: which recorded values are used to decide whether data is
  missing (default: `"pixel"`, the eye position on the screen).

**Where it is recorded:** in the `processing_config` section of the dataset overview file.

#### Eye labels

- `tracked_eye`: the labels that the raw eye-tracking files use for the left and the right eye
  (default: `["L", "R", "RIGHT", "LEFT"]`). These are the labels used by EyeLink eye trackers.

#### Finding sessions

This setting affects which folders are recognised as sessions.

- `ignored_session_folders`: folders inside `eye-tracking-sessions/` that are not sessions and
  should be skipped without a warning (default: `["test_sessions", "core_sessions",
  "pilot_sessions"]`). Pilot sessions are handled separately with `include_pilots`.

#### Log messages

While it runs, the pEYEpline writes messages about what it is doing, for example which session
it is processing, or a warning if something looks unusual. These messages are called the *log*.
They are shown in the terminal and also saved in the file `preprocessing_logs.txt`.

Each message has a level that says how important it is. From least to most important: `DEBUG`
(very detailed technical information), `INFO` (normal progress messages), `WARNING` (something
looks unusual, but processing continues) and `ERROR` (something went wrong). A level setting
means "show this level and everything more important".

- `log_level`: the general level of messages (default: `"INFO"`).
- `console_log_level`: which messages are shown in the terminal (default: `"INFO"`).
- `file_log_level`: which messages are saved in `preprocessing_logs.txt` (default: `"DEBUG"`).
  The file contains more detail than the terminal, which helps when looking for the cause of a
  problem.
- `append_logs`: `false` (default) starts a new log file for each run. `true` adds the messages
  of each new run at the end of the existing file.
- `ignored_log_regexes`: a list of text patterns. Messages that match one of these patterns are
  not shown. By default, this hides one technical message that appears very often and is not
  relevant for users.

#### Output folder names

The names of the folders in which the different kinds of processed data are saved.

- `raw_data_folder`: the raw eye-tracking samples (default: `"raw_data/"`)
- `fixations_folder`: the fixations, corrected if fixation correction is on (default:
  `"fixations/"`)
- `fixations_uncorrected_folder`: the original, uncorrected fixations, if fixation correction
  is on (default: `"fixations_uncorrected/"`)
- `saccades_folder`: the saccades (default: `"saccades/"`)
- `scanpaths_folder`: the scanpaths, the order in which the text was read (default:
  `"scanpaths/"`)
- `reading_measures_folder`: the reading measures (default: `"reading_measures/"`)
- `sanity_checks_folder`: the sanity check reports (default: `"sanity_checks/"`)
- `metadata_folder`: information about the sessions and the data collection (default:
  `"metadata/"`)
- `answers_folder`: the answers to the comprehension questions (default: `"comp_answers/"`)
- `psychometric_tests_folder`: the psychometric test results (default:
  `"psychometric_tests/"`)

#### Column names

The names of some columns in the output files.

- `trial_cols`: the columns that together identify one trial (default: `["trial", "stimulus",
  "page"]`)
- `trial_col`: the trial column (default: `"trial"`)
- `page_col`: the page column (default: `"page"`)
- `stimulus_col`: the stimulus column (default: `"stimulus"`)
- `word_idx_col`: the column with the number of each unit of analysis (default:
  `"unit_of_analysis_idx"`)
- `char_idx_col`: the column with the number of each character (default: `"char_idx"`)

## Using the settings in Python code or a notebook

If you use the pEYEpline from your own Python code or from a Jupyter notebook (such as the
tutorial notebook `preprocessing.ipynb`), you can load a configuration file like this:

```python
from preprocessing import settings

# Load a specific configuration file
settings.load("path/to/your_config.yaml")

# Look at the value of a setting
print(settings.DATA_COLLECTION_NAME)
```

In Python code, setting names are written in capital letters.
