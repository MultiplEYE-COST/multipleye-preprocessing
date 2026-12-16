(reference_guide)=

# Reference Guide

This guide will walk you through the details of how to use the pEYEpline.
First, the {ref}`configuration_guide` section will explain the settings that need to be
configured before running the pEYEpline.
The {ref}`participant_questionnaire` section explains how participant questionnaire answers are
normalised.
The {ref}`participants_table` section describes the participant-level overview.
The {ref}`metadata_yaml` section documents the metadata YAML files.
The {ref}`preprocessing_guide` section includes the most central and computationally expensive steps
of the pEYEpline.
Here, the eye-tracking data will be processed.
The {ref}`reading_measures` section documents the reading measures that can be calculated from
preprocessed data.
The {ref}`fixation_correction` section explains drift correction and how it changes the
fixation, scanpath and reading-measure outputs.
Additionally, the {ref}`psychometric_tests` section describes how to process
the psychometric tests. This step is rather fast.
The {ref}`custom_datasets_guide` section describes how to connect another dataset with
`GenericDataCollection`, using PoTeC as the worked example.

```{toctree}
:maxdepth: 2

configuration
participant_questionnaire
participants
metadata
preprocessing
technical_architecture
pipeline_stages
reading_measures
fixation_correction
sanity_check_report
psychometric_tests
add_custom_datasets

```
