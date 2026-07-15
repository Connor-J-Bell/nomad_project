# nomad_project/src/nomad_project/pipeline/edit_philips.py

import logging, json, pydicom, glob
from pathlib import Path
import numpy as np

# Set up logger
from nomad_project.utils.logger import get_logger
logger = get_logger(__name__)

def compute_total_ro_time(dicom_path):
    logger.info("RUNNING NEW TEST")
    dicom_files = glob.glob(f"{dicom_path}/fMRI*/*.dcm")

    # Initialize Total Readout Time
    found = False
    idx = 0
    while not found:
        logger.info(f"Reading data from DICOM at: {dicom_files[idx]}")
        try:
            dcm = pydicom.dcmread(dicom_files[idx])
            wfs = dcm['2001_1022'].value  # WaterFatShift
            freq = dcm['2001_1083'].value  # ImagingFrequency
            epi = dcm['2001_1013'].value  # EPIFactor

            echo_spacing = wfs / (freq * 3.4 * (epi + 1))
            total_ro_time = echo_spacing * epi
            found = True
            return round(float(total_ro_time), 6)
        except Exception as e:
            logger.error(f"Failed to compute TotalReadoutTime from {dicom_files[idx]}: {e}")
            logger.error("Trying next DICOM...")
            idx += 1

def update_json_file(json_path, changes, dry_run=False):
    if dry_run:
        logger.info(f"[DRY-RUN] Would update: {json_path}")
        for k, v in changes.items():
            logger.debug(f"  {k}: {v}")
    else:
        with open(json_path, 'w') as f:
            json.dump(changes, f, indent=4)
        logger.info(f"[UPDATED] {json_path}")

def fix_metadata(study_dir, subject, session, dry_run=False):
    session_dir = Path(study_dir) / "Nifti" / f"sub-{subject}" / f"ses-{session}"
    func_dir = session_dir / "func"
    fmap_dir = session_dir / "fmap"
    dicom_path = Path(study_dir) / "Dicom" / f"{subject}_s{session}"

    logger.info(f"Updating .json files for sub-{subject}/ses-{session}, at {func_dir}")

    # Process .json metadata files in the func directory
    if func_dir.exists():
        logger.debug(f"Processing .json files in {func_dir}")
        for json_file in func_dir.glob("*.json"):
            with open(json_file) as f:
                data = json.load(f)
            logger.debug(f"Processing func file: {json_file}")

            changed = False
            if "AquisitionDuration" in data:
                del data["AquisitionDuration"]
                changed = True
            
            if "PhaseEncodingDirection" not in data:
                data["PhaseEncodingDirection"] = "j"
                changed = True
            
            if "TotalReadoutTime" not in data:
                trt = compute_total_ro_time(dicom_path)
                if trt:
                    data["TotalReadoutTime"] = trt
                    changed = True
            
            if changed:
                update_json_file(json_file, data, dry_run=dry_run)
    else:
        logger.error(f"Func dir, '{func_dir}', not found")

    # Process .json metadata files in the fmap directory
    bold_files = list(func_dir.glob("*.nii.gz")) if func_dir.exists() else []
    intended_for = [f"ses-{session}/func/{f.name}" for f in bold_files]

    if fmap_dir.exists():
        logger.debug(f"Processing in dir: {fmap_dir}")
        for json_file in fmap_dir.glob("*.json"):
            with open(json_file) as f:
                data = json.load(f)
            logger.debug(f"Processing func file: {json_file}")

            changed = False
            fname = json_file.name.lower()

            if "PhaseEncodingDirection" not in data:
                if "dir-ap" in fname:
                    data["PhaseEncodingDirection"] = "j"
                elif "dir-pa" in fname:
                    data["PhaseEncodingDirection"] = "j-"
                else:
                    data["PhaseEncodingDirection"] = "j"
                changed = True

                if "TotalReadoutTime" not in data:
                    trt = compute_total_ro_time(dicom_path)
                    if trt:
                        data["TotalReadoutTime"] = trt
                        changed = True

                if "IntendedFor" not in data and intended_for:
                    data["IntendedFor"] = intended_for
                    changed = True

                if changed:
                    update_json_file(json_file, data, dry_run=dry_run)
    else:
        logger.error(f"Fmap dir, '{fmap_dir}', not found")
