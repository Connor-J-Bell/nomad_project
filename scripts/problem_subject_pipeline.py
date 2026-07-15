#!/usr/bin/env python

import logging, argparse, datetime, os, sys, csv, shutil, subprocess
from pathlib import Path
import numpy as np

# Import logger
from nomad_project.utils.logging import get_logger
logger = get_logger(__name__)

# Import packages
from nomad_project.pipeline.nomad_pipeline import *
from nomad_project.pipeline.edit_philips import *

"""
Executable script for processing the two problem subjects, 0019 and 0034.
# Subject 0019, session 1
# Expected: 30000, Actual: 29999, Missing: 1
# Temporal Position: 339, Slice Location: -50.396732532836

# Subject 0034, session 1
# Expected: 28500, Actual: 28397, Missing: 103
# Temporal Positions: 398 to 500, all at slice location -109.48663891457
"""

def main():
    # Set specific variables
    study_dir = "/home/connor.bell3-umw/data/NoMAD"

    sub_19_s1_dir = f"{study_dir}/Dicom/0019_s1_fixed"
    sub_19_s2_dir = f"{study_dir}/Dicom/0019_s2"

    sub_34_s1_dir = f"{study_dir}/Dicom/0034_s1_fixed"
    sub_34_s2_dir = f"{study_dir}/Dicom/0034_s2"

    # Convert Dicoms to Nifti with dcm2niix
    sub_19_s1_out = f"{study_dir}/Nifti/sub-0019/ses-1/dcm2niix_output"
    os.makedirs(sub_19_s1_out, exist_ok=True)
    cmd_19_s1 = [
        "dcm2niix",
        "-o", sub_19_s1_out,
        "-f", "%p__%s__%d",
        "-b", "y",
        "-z", "y",
        "-w", "1",
        sub_19_s1_dir
    ]

    sub_19_s2_out = f"{study_dir}/Nifti/sub-0019/ses-2/dcm2niix_output"
    os.makedirs(sub_19_s2_out, exist_ok=True)
    cmd_19_s2 = [
        "dcm2niix",
        "-o", sub_19_s2_out,
        "-f", "%p__%s__%d",
        "-b", "y",
        "-z", "y",
        "-w", "1",
        sub_19_s2_dir
    ]

    sub_34_s1_out = f"{study_dir}/Nifti/sub-0034/ses-1/dcm2niix_output"
    os.makedirs(sub_34_s1_out, exist_ok=True)
    cmd_34_s1 = [
        "dcm2niix",
        "-o", sub_34_s1_out,
        "-f", "%p__%s__%d",
        "-b", "y",
        "-z", "y",
        "-w", "1",
        sub_34_s1_dir
    ]

    sub_34_s2_out = f"{study_dir}/Nifti/sub-0034/ses-2/dcm2niix_output"
    os.makedirs(sub_34_s2_out, exist_ok=True)
    cmd_34_s2 = [
        "dcm2niix", 
        "-o", sub_34_s2_out,
        "-f", "%p__%s__%d",
        "-b", "y",
        "-z", "y",
        "-w", "1",
        sub_34_s2_dir
    ]

    logger.info("Beginning dcm2niix commands...")
    for cmd in [cmd_19_s1,cmd_19_s2,cmd_34_s1,cmd_34_s2]:
        logger.info(f"Running command:\n{cmd}")
        try:
            subprocess.run(cmd, check=True)
        except subprocess.CalledProcessError as e:
            logger.error(f"{cmd}\nFailed with code {e.returncode}")


if __name__ == "__main__":
    main()