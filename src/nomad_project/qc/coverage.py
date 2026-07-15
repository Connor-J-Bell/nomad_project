# nomad_project/src/nomad_project/qc/coverage.py 

import nibabel as nib
import numpy as np
from pathlib import Path

# Import logger
from raisin_project.utils.logger import get_logger
logger = get_logger(__name__)

"""
Module for assessing the voxel coverage for fMRI scans
"""

def percent_coverage(study_dir, subject, session, task, atlas):
    # Get the func/*.nii.gz file to examine 
    func_dir = f"{study_dir}/Preprocessed/sub-{subject}/ses-{session}/func"
    task_file = f"{func_dir}/sub-{subject}_ses-{session}_task-{task}_space-MNI152NLin6Asym_res-2_desc-preproc_bold.nii.gz"
    
    atlas_file = "/home/connor.connor.bell3-umw/project_root/percent_coverage/AAL3v1.nii.gz"
    atlas_txt = "/home/connor.connor.bell3-umw/project_root/percent_coverage/AAL3v1.nii.txt"

    csv_output = f"{study_dir}/QC/sub-{subject}/sub-{subject}_ses-{session}_coverage.csv"

    atlas_img = nib.load(atlas)
    roi_indices, roi_counts = np.unique(atlas_img.get_fdata(), return_counts=True)

    roi_indices = roi_indices[:247]
    roi_counts = roi_counts[:247]

    # ROI names
    with open(atlas_txt, 'r+') as f:
        roi_names = [lines.strip('\n') for line in f.readlines()]
        roi_names.pop() # remove empty string at the end of the list

    
    #Dictionary that will be converted to csv
    """
    key = subject_id
    value = dictionary where key is roi_name and value is number of voxels
    """

    subject_dict = {}

    