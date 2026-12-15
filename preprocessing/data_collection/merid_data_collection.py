import warnings

from ..data_collection.multipleye_data_collection import MultipleyeDataCollection
from ..models.sid import Sid


class MeridDataCollection(MultipleyeDataCollection):
    num_sessions = 2
    type = "MeRID"

    def _load_session_stimulus_order(
        self, session_identifier, logfile_order_version: int
    ):
        sid = Sid(session_identifier)
        p_id = sid.pid
        session_id = int(sid.session_id)
        completed_order = []
        if p_id in self.crashed_session_ids:
            completed_order = self._completed_stimuli_ids_for_session(
                session_identifier
            )

        stim_order_version = self.stim_order_versions[
            self.stim_order_versions["participant_id"] == int(p_id)
        ]
        if len(stim_order_version) == 0:
            stim_order_version = self._resolve_stim_order_version(
                session_identifier,
                p_id,
                logfile_order_version,
                asc_available=session_identifier in self.sessions,
            )

        if len(stim_order_version) == 1:
            version = stim_order_version["version_number"].values[0]
            if logfile_order_version != version:
                warnings.warn(
                    f"Stimulus order version in logfile ({logfile_order_version}) does not match the version "
                    f"in the stimulus order versions file ({version}) for participant ID {p_id}. Using the "
                    f"version from the logfile."
                )
            stimulus_order = (
                stim_order_version.drop(columns=["version_number", "participant_id"])
                .values[0]
                .tolist()
            )

            if session_id == 1:
                stimulus_order = [stimulus_order[0]] + stimulus_order[2:7]
            elif session_id == 2:
                stimulus_order = [stimulus_order[1]] + stimulus_order[7:]

        else:
            raise ValueError(
                f"More than one entry found for participant ID {p_id} in stimulus order versions. "
                f"Please check the stimulus order versions file for duplicates."
            )

        if (
            isinstance(completed_order, list)
            and completed_order
            and not self._is_completed_order_subset(stimulus_order, completed_order)
        ):
            raise ValueError(
                "Crashed session stimulus order is not a subset of the stimuli order which was "
                "supposed to be completed."
            )

        return stimulus_order

    def _load_psychometric_tests(self, session_identifier: str) -> bool:
        # TODO: make sure that it works with the sessions. I.e. in one session one tests is done,
        #  in the other the others.

        warnings.warn(
            "Not yet implemented: loading psychometric tests for MeRID data collection."
        )
