# nomad_project/src/nomad_project/pipeline/__init__.py 

"""
Functions and scripts to run the processing tools of Nipype, fmriprep, heudiconv, dcm2niix
and writing the event files
"""

from .nomad_pipeline import (
    nipype_firstlvl,
    nipype_smooth,
    run_dcm2niix,
    run_heudiconv,
    run_fmriprep,
    process_subject_events,
    run_command
)

from .edit_philips import (
    compute_total_ro_time,
    update_json_file,
    fix_metadata
)

__all__ = [
    "nipype_firstlvl", "nipype_smooth", "run_dcm2niix", 
    "run_heudiconv", "run_fmriprep", "process_subject_events",
    "compute_total_ro_time", "update_json_file", "fix_metadata"
]
