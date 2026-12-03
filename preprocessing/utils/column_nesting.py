"""Helpers for conditionally unnesting pymovements list columns.

pymovements emits a warning when ``unnest()`` is called without explicit
columns on a frame that has no list columns left. The preprocessing pipeline
reaches that state legitimately, for example after loading event files that
were saved unnested in an earlier run. These helpers only unnest columns that
are still nested, which keeps repeated save and load cycles warning-free.
"""

from __future__ import annotations

import polars as pl
import pymovements as pm
from pymovements._utils.column_nesting import unnest_list_columns

__all__ = [
    "get_nested_columns",
    "unnest_frame_if_nested",
    "unnest_if_nested",
]


def get_nested_columns(
    frame: pl.DataFrame,
    columns: list[str] | None = None,
) -> list[str]:
    """Return the requested columns that are still nested as ``polars.List``.

    Parameters
    ----------
    frame : pl.DataFrame
        Frame whose schema should be inspected.
    columns : list[str] | None, optional
        Columns to check. Columns that are not present in ``frame`` are
        ignored. If None, inspect every column. Defaults to None.

    Returns
    -------
    list[str]
        List-typed columns in the order they appear in ``frame`` or in
        ``columns``.
    """
    if columns is None:
        columns = frame.columns

    return [
        column
        for column in columns
        if column in frame.columns and frame.schema[column] == pl.List
    ]


def unnest_frame_if_nested(
    frame: pl.DataFrame,
    columns: list[str] | None = None,
) -> pl.DataFrame:
    """Unnest list columns in ``frame`` that are still nested.

    This is the frame-level counterpart of :func:`unnest_if_nested`. It is
    needed when constructing a ``pymovements`` object from already unnested
    samples would itself emit a warning.

    Parameters
    ----------
    frame : pl.DataFrame
        Frame whose list columns should be unnested.
    columns : list[str] | None, optional
        Columns to unnest if they are list-typed. Columns that are not present
        in ``frame`` are ignored. If None, unnest every list-typed column.
        Defaults to None.

    Returns
    -------
    pl.DataFrame
        Frame with the requested list columns replaced by their components.
    """
    nested = get_nested_columns(frame, columns)
    if not nested:
        return frame

    # pymovements does not expose a public frame-level unnest helper. This is
    # the same function its Gaze.unnest() and Events.unnest() call internally.
    return unnest_list_columns(frame, nested)


def unnest_if_nested(
    target: pm.Gaze | pm.Events,
    frame: pl.DataFrame,
    columns: list[str] | None = None,
) -> bool:
    """Unnest ``target`` only if requested columns are still nested.

    Parameters
    ----------
    target : pm.Gaze | pm.Events
        Object whose ``unnest()`` method should be called.
    frame : pl.DataFrame
        Frame referenced by ``target``, used to inspect the current schema.
    columns : list[str] | None, optional
        Columns to unnest if they are list-typed. Columns that are not present
        in ``frame`` are ignored. If None, unnest every list-typed column.
        Defaults to None.

    Returns
    -------
    bool
        True if at least one column was unnested, False otherwise.
    """
    nested = get_nested_columns(frame, columns)
    if not nested:
        return False

    target.unnest(nested)
    return True
