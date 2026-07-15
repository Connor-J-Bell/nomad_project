#!/usr/bin/env python

import logging, argparse, datetime, os, sys, csv, shutil
from pathlib import Path
import numpy as np

# Import logger
from nomad_project.utils.logger import get_logger
logger = get_logger(__name__)

# Import packages
from nomad_project.pipeline.nomad_pipeline import *
from nomad_project.pipeline.edit_philips import *

"""
Executable script for processing one subject through DICOM to NiFTI conversion, NiFTI to Preprocessed, and 1st Level 
Analysis for both sessions of a subject in the NoMAD study.
    This script is intended to be used with the bsub command to run processing in parallel on the HPC
"""

def main():
    parser = argparse.ArgumentParser(description="Script to run a subject through the processing pipeline for the RAISIN study")
    parser.add_argument("--study-dir", required=True, help="Path to root study directory (e.g., ~/data/NoMAD)")
    parser.add_argument("--subject", required=True, help="Subject ID to process (e.g. 0005)")
    parser.add_argument("--sessions", nargs='+', required=False, help="List of session IDs (e.g., 1 2), defaults to both sessions")
    parser.add_argument("--steps", nargs='+', required=False, choices=["convert","dcm2niix","events","preproc","analysis"], default=["convert","events","preproc","analysis"],
                        help="Pipeline steps to run (choose one or more). Default: all steps ['convert', 'events', 'preproc', 'analysis']")
    parser.add_argument("--test", action="store_true", required=False,
                        help="Flag to enable test outputs to run without rewriting or overwriting data")
    args = parser.parse_args()

    # Set study directory
    study_dir = Path(args.study_dir).resolve()

    # Set subject and sessions
    subject = args.subject
    sessions = args.sessions if args.sessions else ["1", "2"]
    task = "facemorph"

    # Default to all steps if no steps listed
    if args.steps is None:
        args.steps = "all"
    
    logger.info(f"Processing subject {subject}, sessions {sessions}, in study directory: {study_dir}")
    logger.info(f"Processing with steps: {args.steps}")
    logger.info(f"Starting process at {datetime.datetime.now()}")
    logger.info("----------------------------------------------")

    # Conversion step
    for session in sessions:
        if (("convert" in args.steps) and ("dcm2niix" not in args.steps)) or ("all" in args.steps):
            try:
                run_heudiconv(study_dir,subject,session)
            except Exception as e:
                logger.error(e)
            logger.info("----------------------------------------------")

    # Convert specifically with dcm2niix and not heudiconv
    for session in sessions:
        if ("dcm2niix" in args.steps) and ("convert" not in args.steps):
            try:
                run_dcm2niix(study_dir,subject,session,test=args.test)
            except Exception as e:
                logger.error(e)
            logger.info("----------------------------------------------")

    # Events step
    for session in sessions:
        if ("events" in args.steps) or ("all" in args.steps):
            logger.info(f"Populating event files from BHV logfiles for Subject {subject}, session {session}...")
            process_subject_events(study_dir,subject,session,args.test)
            logger.info("----------------------------------------------")

            logger.info(f"Updating file permissions and metadata in Nifti Subject {subject} folder to 755")
            run_command(
                    "Updating file permissions...", ["chmod", "-R", "755", f"{study_dir}/Nifti/sub-{subject}"]
                )
            fix_metadata(study_dir,subject,session)
            logger.info("----------------------------------------------")

    # Preproc Step
    if ("preproc" in args.steps) or ("all" in args.steps):
        logger.info(f"Beginning fmriprep preprocessing for Subject {subject}...")
        try:
            run_fmriprep(study_dir,subject,test=args.test)
        except Exception as e:
            logger.error(e)
        logger.info("----------------------------------------------")

    # Analysis Step
    if ("analysis" in args.steps) or ("all" in args.steps):
        logger.info(f"Beginning first-level pipeline for subject {subject}")
        try:
            nipype_firstlvl(study_dir,subject,sessions,task,test=args.test)
        except Exception as e:
            logger.error(e)
        logger.info("----------------------------------------------")

    logger.info(f"Ending process at {datetime.datetime.now()}")
    logger.info("---------------------------------------------")

if __name__ == "__main__":
    main()