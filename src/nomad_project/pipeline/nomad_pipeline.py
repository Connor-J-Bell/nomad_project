# nomad_project/src/nomad_project/pipeline/nomad_pipeline.py

import os, sys, re, subprocess, logging, csv, json, shutil
from pathlib import Path
from os.path import join as opj

# Import Nipype packages
from nipype import Node, Workflow, config, logging
from nipype.interfaces.io import SelectFiles, DataSink
from nipype.interfaces.spm import Level1Design, EstimateModel, EstimateContrast
from nipype.interfaces.spm.base import SPMCommand
from nipype.interfaces.matlab import MatlabCommand
from nipype.interfaces.utility import IdentityInterface, Function
from nipype.interfaces.spm import Smooth
from nipype.algorithms.modelgen import SpecifySPMModel
from nipype.algorithms.misc import Gunzip 

# Import Logger
from nomad_project.utils.logger import get_logger
logger = get_logger(__name__)

"""
Module to store all of the functions for each step of the processing 
pipeline for subjects in the NOMAD study
"""

# Nypipe functions

def nipype_firstlvl(study_dir, subject, sessions, task, test=False):
    # Set Nipype configuration
    config.update_config({
        'logging': {
            'workflow_level': 'DEBUG',
            'interface_level': 'DEBUG',
            'log_directory': '/home/connor.bell3-umw/project_root/nomad_project/logs/nipype_crashes',
            'log_to_file': True
        },
        'execution': {
            'remove_unnecessary_outputs': False,
            'stop_on_first_crash': True,
            'crashfile_format': 'txt',
            'crashdump_dir': f'/home/connor.bell3-umw/project_root/nomad_project/logs/nipype_crashes/sub-{subject}',
            'job_finished_timeout': 120,
            'use_relative_paths': True
        }
    })

    # Ensure SPM is configured properly
    MatlabCommand.set_default_paths('/home/connor.bell3-umw/matlab_modules/spm12')  # Update this to your SPM path
    MatlabCommand.set_default_matlab_cmd("/share/pkg/matlab/r2022b/bin/matlab -nodesktop -nosplash")
    SPMCommand.set_mlab_paths(matlab_cmd="/share/pkg/matlab/r2022b/bin/matlab -nodesktop -nosplash",
                              paths="/home/connor.bell3-umw/matlab_modules/spm12")

    # Set up constants
    nifti_dir = opj(study_dir, "Nifti")
    preproc_dir = opj(study_dir, "Preprocessed")
    smooth_dir = opj(study_dir, "Smoothed")
    first_dir = opj(study_dir, "1stLevel")
    # with open(f'{nifti_dir}/task-facemorph_bold.json', 'rt') as fp:
    #     task_info = json.load(fp)
    # TR = task_info['RepetitionTime']
    TR = 1.5

    # Set up Conditions and Contrasts
    # condition_names = ["Happy1", "Happy2", "Fear1", "Fear2"]
    condition_names = ["Happy_first", "Happy_second", "Fear_first", "Fear_second"]
    contrast_list = [
        ["All_Happy",   'T', condition_names, [1,1,0,0]          ],
        ["Happy_Blocks",'T', condition_names, [1,-1,0,0]         ],
        ["All_Fear",    'T', condition_names, [0,0,1,1]          ],
        ["Fear_Blocks", 'T', condition_names, [0,0,1,-1]         ],
        ["Happy > Fear",'T', condition_names, [0.5,0.5,-0.5,-0.5]],
        ["Happy < Fear",'T', condition_names, [-0.5,-0.5,0.5,0.5]],
        ["Average",     'T', condition_names, [0.5,0.5,0.5,0.5]  ]
    ]    

    # Set up Workflow
    l1_nomad = Workflow(name=f"l1_nomad_{subject}", base_dir=opj(study_dir, "work"))

    # Function to get subject info for analysis
    def get_subject_info(log):
        import pandas as pd
        from nipype.interfaces.base import Bunch

        # Read the given tsv file into a pandas DataFrame
        trialinfo = pd.read_csv(log, sep='\t', header=0)
        trialinfo.head()
        conditions = []
        onsets = []
        durations = []

        for group in trialinfo.groupby('trial_type'):
            conditions.append(group[0])
            onsets.append(list(group[1].onset))
            durations.append(list(group[1].duration))

        # Subject info already converted from ms to seconds
        subject_info = Bunch(conditions=conditions,
                            onsets=onsets,
                            durations=durations
                            )

        print("\n\nSubjectinfo collected")
        print(str(subject_info) + "\n\n")

        return subject_info

    # Infosource to iterate subjects
    infosource = Node(IdentityInterface(fields=['session_id',
                                                'contrasts'],
                                        contrasts=contrast_list),
                        name="infosource")
    infosource.iterables = [('session_id', sessions)]

    # Selectfiles template
    templates = {
        'log': opj(nifti_dir, "sub-{subject_id}", "ses-{session_id}",
                   "func", "sub-{subject_id}_ses-{session_id}_task-facemorph_events.tsv"),
        'func': opj(smooth_dir, "sub-{subject_id}", "ses-{session_id}",
                    "ssub-{subject_id}_ses-{session_id}_task-facemorph_space-MNI152NLin6Asym_res-2_desc-preproc_bold.nii")
    }
    
    selectfiles = Node(SelectFiles(templates,
                                   base_directory=study_dir,
                                   sort_filelist=True),
                        name="selectflies")
    selectfiles.inputs.subject_id = subject

    # GetSubjectInfo Function Node
    getsubjectinfo = Node(Function(input_names=['log'],
                                output_names=['subject_info'],
                                function=get_subject_info),
                        name="getsubjectinfo")

    # Initialize the SpecifySPMModel node
    modelspec = Node(SpecifySPMModel(concatenate_runs=False,
                                    input_units='secs',
                                    output_units='secs',
                                    time_repetition=TR,
                                    high_pass_filter_cutoff=128),
                    name="modelspec")

    # Level1Desgin Node
    level1design = Node(Level1Design(bases={'hrf': {'derivs': [1,0]}},
                                    timing_units='secs',
                                    interscan_interval=TR,
                                    model_serial_correlations='FAST'),
                        name="level1design")

    # EstimateModel Node
    level1estimate = Node(EstimateModel(estimation_method={'Classical': 1}),
                        name="level1estimate")

    # EstimateContrast Node
    level1conest = Node(EstimateContrast(), name="level1conest")

    # DataSink Node
    datasink = Node(DataSink(base_directory=str(study_dir)),
                    name="datasink")
    subjFolders = [('_session_id_%s' % (ses), 'sub-%s/ses-%s' % (subject, ses))
                    for ses in sessions]
    datasink.inputs.substitutions = subjFolders

    # Connect the workflow
    l1_nomad.connect([  (infosource, selectfiles, [('session_id', 'session_id')]),
                        (selectfiles, getsubjectinfo, [('log', 'log')]),
                        (infosource, level1conest, [('contrasts', 'contrasts')]),
                        (selectfiles, modelspec, [('func', 'functional_runs')]),
                        (getsubjectinfo, modelspec, [('subject_info', 'subject_info')]),
                        (modelspec, level1design, [('session_info', 'session_info')]),
                        (level1design, level1estimate, [('spm_mat_file', 'spm_mat_file')]),
                        (level1estimate, level1conest, [('spm_mat_file', 'spm_mat_file'),
                                                        ('beta_images', 'beta_images'),
                                                        ('residual_image', 'residual_image')]),
                        (level1conest, datasink, [('spm_mat_file', '1stLevel.@spm_mat'),
                                                ('spmT_images', '1stLevel.@T'),
                                                ('con_images', '1stLevel.@con'),
                                                ('spmF_images', '1stLevel.@F'),
                                                ('ess_images', '1stLevel.@ess'),
                                                ]),
                    ])

    if not test:
        # Run
        l1_nomad.run('MultiProc', plugin_args={'n_procs': 4})


def nipype_smooth(study_dir, subject, sessions, task, kernel, test=False):
    # Set up logger
    logging.update_logging(config)
    config.set('logging', 'workflow_level', 'DEBUG')

    # Set Nipype configuration
    config.update_config({
        'logging': {
            'crashdump_dir': '/home/connor.bell3-umw/project_root/nomad_project/logs/nipype_crashes'
        },
        'execution': {
            'remove_unnecessary_outputs': False,
            'stop_on_first_crash': True,
            'crashfile_format': 'txt',
            'crashdump_dir': '/home/connor.bell3-umw/project_root/nomad_project/logs/nipype_crashes',
            'job_finished_timeout': 120,
            'use_relative_paths': True
        }
    })

    # Ensure SPM is configured properly
    MatlabCommand.set_default_paths('/home/connor.bell3-umw/matlab_modules/spm12')  # Update this to your SPM path
    MatlabCommand.set_default_matlab_cmd("/share/pkg/matlab/r2022b/bin/matlab -nodesktop -nosplash")

    # Set up constants
    preproc_dir = opj(study_dir, "Preprocessed")
    smoothed_dir = opj(study_dir, "Smoothed")
    kernel_fwhm = [kernel, kernel, kernel]
    kernel_label = f"{kernel}"

    # Setup smooth Workflow
    smooth_wf = Workflow(name=f"smooth_pipe_{subject}", base_dir=opj(study_dir, "work"))

    # Infosource to iterate subjects/sessions
    infosource = Node(IdentityInterface(fields=['session_id']),
                        name="infosource")
    infosource.iterables = [('session_id', sessions)]

    # SelectFiles template to retrieve preproc_bold.nii.gz files
    templates = {
        "func": opj(preproc_dir, "sub-{subject_id}", "ses-{session_id}", "func",
                    "sub-{subject_id}_ses-{session_id}_task-facemorph_space-MNI152NLin6Asym_res-2_desc-preproc_bold.nii.gz")
    }
    selectfiles = Node(SelectFiles(templates,
                                   base_directory=study_dir,
                                   sort_filelist=True),
                        name="selectfiles")
    selectfiles.inputs.subject_id = subject

    # Gunzip Node
    gunzip = Node(Gunzip(), name="gunzip")
    gunzip.overwrite = True

    # Smooth Node
    smooth = Node(Smooth(fwhm=kernel_fwhm, out_prefix="s"), name="smooth")

    # DataSink Node
    datasink = Node(DataSink(base_directory=str(smoothed_dir)),
                    name="datasink")
    subjFolders = [('_session_id_%s' % (ses), 'sub-%s/ses-%s' % (subject, ses))
                    for ses in sessions]
    datasink.inputs.substitutions = subjFolders

    smooth_wf.connect([
        (infosource, selectfiles, [("session_id", "session_id")]),
        (selectfiles, gunzip, [('func', 'in_file')]),
        (gunzip, smooth, [('out_file', 'in_files')]),
        (smooth, datasink, [("smoothed_files", "@smoothed")])
    ])

    if not test:
        # Run
        smooth_wf.run('MultiProc', plugin_args={'n_procs': 4})


# Console command functions

def clear_cache(path):
    p = Path(path)
    logger.info(f"Clearing cached data at source: {p}")
    if p.exists() and p.is_dir():
        shutil.rmtree(p)


def run_dcm2niix(study_dir, subject, session, test=False):
    logger.info("Setting up dcm2niix command...")

    dicom_dir = os.path.join(study_dir, f"Dicom/Edmiston_Raisin{subject}/DICOM/00001")
    staging_dir = os.path.join(study_dir, "Nifti", "staging", f"sub-{subject}")
    os.makedirs(staging_dir, exist_ok=True)

    cmd = [
        "dcm2niix",
        "-o", staging_dir,      # output to staging area
        "-f", "%p__%s__%d",     # filename: protocol__seriesnum__description
        "-b", "y",              # generate BIDS sidecar JSON
        "-z", "y",              # gzip output (.nii.gz)
        "-w", "1",              # overwrite existing files
        dicom_dir
    ]

    if test:
        logger.info(f"run_dcm2niix would run the command:\n{cmd}")
        return
    
    try:
        logger.info(f"Running command: {cmd}")
        subprocess.run(cmd, check=True)
        logger.info(f"dcm2niix conversion complete. Files staged at: {staging_dir}")
    except subprocess.CalledProcessError as e:
        logger.error(f"{cmd}\nfailed with code {e.returncode}")


def run_heudiconv(study_dir, subject, test=False):
    logger.info("Setting up heudiconv command...")

    # Copy heuristic to code folder in the Nifti folder
    logger.info("Updating conversion heuristic...")
    src = "/home/connor.bell3-umw/project_root/nomad_project/src/nomad_project/pipeline/convert_nomad.py"
    dest = f"{study_dir}/Nifti/code/convert_nomad.py"
    os.makedirs(f"{study_dir}/Nifti/code",exist_ok=True)
    shutil.copy(src,dest)

    # Clear cached data for clean conversion
    cache_data = Path(study_dir) / "Nifti" / ".heudiconv" / subject
    if cache_data.exists():
        clear_cache(cache_data)
        logger.info(f"Cleared heudiconv cache for subject {subject}")

    # Set up heudiconv command
    cmd = [
        "heudiconv", 
        "-d", os.path.join(study_dir, "Dicom/{subject}_s{session}", "*/*.dcm"),
        "-o", os.path.join(study_dir, "Nifti"),
        "-f", f"{study_dir}/Nifti/code/convert_nomad.py",
        "-s", f"{subject}",
        "-ss", f"{session}",
        "-c", "dcm2niix",
        "-b", "--overwrite"
    ]

    if test:
        logger.info(f"run_heudiconv would run the command:\n{cmd}")
        return

    try:
        logger.info(f"Running command: {cmd}")
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        logger.error(f"{cmd}\nfailed with code {e.returncode}")


def run_fmriprep(study_dir, subject, test=False):
    logger.info("Setting up fmriprep command with singularity image...")

    # Clear cached data for clean preprocessing
    logger.info("Clearing pre-derived Preprocessing data for fresh calculation")
    preproc_data = f"{study_dir}/Preprocessed/sub-{subject}"
    preproc_work = f"{study_dir}/work/fmriprep_24_1_wf/sub_{subject}_wf"
    freesurf_data = f"{study_dir}/Preprocessed/sourcedata/freesurfer/sub-{subject}"
    for p in [preproc_data,preproc_work,freesurf_data]:
        clear_cache(p)

    # Set up fmriprep command
    cmd = [
        "singularity", "run", "--cleanenv",
        "-B", f"{study_dir}/Nifti:/sourcedata",
        "-B", f"{study_dir}/Preprocessed:/output",
        "-B", f"{study_dir}/work:/work",
        str(Path.home() / "images/fmriprep_24.1.1.sif"),
        "/sourcedata", "/output", "participant",
        "--work", "/work",
        "--skip_bids_validation",
        "--fs-license-file", str(Path.home() / "license.txt"),
        "--output-spaces", "MNI152NLin6Asym:res-2",
        "--participant_label", subject,
        "-t", "facemorph"
    ]

    if test:
        logger.info(f"run_fmriprep would run the command:\n{cmd}")
        return

    try:
        logger.info(f"Running command: {cmd}")
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        logger.error(f"{cmd}\n failed with code {e.returncode}")


# Event file functions

def get_bhv_file(study_dir, subject, session):
    """
    Get the BHV logfile for the given sub/ses in the study
    """
    bhv_folder_path = Path(study_dir) / f"BHV" / f"BHV_{subject}_s{session}"

    if not bhv_folder_path.exists():
        logger.warning(f"BHV folder does not exist for sub-{subject}/ses-{session}: {bhv_folder_path}")
        return None

    txt_files = list(bhv_folder_path.glob("*.txt"))

    if len(txt_files) == 0:
        logger.warning(f"No .txt file found in: {bhv_folder_path}")
        return None
    elif len(txt_files) > 1:
        logger.error(f"Multiple .txt files found in: {bhv_folder_path}")
        return None

    return str(txt_files[0])


def get_bhv_info_old(file):
    """
    Extract the onset times, durations, trial types, response times, and stim filenames
    """
    # Open the file to read line by line
    with open(file, 'r', encoding='utf-16') as log:
        lines = log.readlines()

    # Initialize lists
    onsets = []
    durations = []
    trial_types = []
    response_times = []
    stim_files = []

    # Temp variables for current logframe
    current_onset = None
    current_rt = ''
    current_proc = ''
    current_stim = ''
    current_type = ''

    for line in lines:
        line = line.strip()

        # Capture procedure
        proc_match = re.match(r'Procedure:\s*(Happy|Fear)([12])Proc$', line)
        if proc_match:
            emotion = proc_match.group(1)
            block = proc_match.group(2)
            current_proc = f"{emotion}{block}"

        # Capture stimulus
        stim_match = re.match(r'Stimulus:\s*(\S+)', line)
        if stim_match:
            current_stim = stim_match.group(1)

        # Capture onset time
        onset_match = re.match(r'(Happy|Fear)\.OnsetTime:\s*(\d+)', line)
        if onset_match:
            current_onset = int(onset_match.group(2))

        # Capture RT
        rt_match = re.match(r'(Happy|Fear)\.RT:\s*(\d+)', line)
        if rt_match:
            current_rt = int(rt_match.group(2))

        # At end of block, store info if it's not practice
        if line.startswith("*** LogFrame End ***"):
            is_practice = (
                current_proc.startswith('Prac') or
                current_stim == 'practice.mpg'
            )

            if current_onset is not None and not is_practice:
                onsets.append(current_onset)
                durations.append(3300)
                trial_types.append(current_proc)
                response_times.append(current_rt if current_rt != 'n/a' else 'n/a')
                stim_files.append(current_stim)

            # Reset for next block
            current_onset = None
            current_rt = 'n/a'
            current_proc = ''
            current_stim = ''
            current_type = ''

    return onsets, durations, trial_types, response_times, stim_files


def get_bhv_info_new(file):
    with open(file, 'r', encoding='utf-16') as log:
        lines = log.readlines()

    # Initialize lists for output
    onsets = []
    durations = []
    trial_types = []
    response_times = []
    stim_files = []

    # Logframe state
    # Go through line by line, building the state until reaching the 'Logframe End' line
    # Then flush out all of the data to the lists
    previous_block = '' 
    current_emotion = '' # Procedure: Happy2Proc
    trial_type = ''
    current_stim = '' # Stimulus: 14Ha_4.mpg
    current_onset = None # Fixation.OnsetTime: 78263
    current_rt = '' # [Emotion].RT: 1475

    # Counting variables to track how many stimulus of each emotion has been seen
    happy_counter = 0
    fear_counter = 0

    # Read through the file line by line
    for line in lines:
        line = line.strip()

        # Capture procedure
        proc_match = re.match(r'Procedure:\s*(Happy|Fear)([12])Proc$', line)
        if proc_match:
            current_emotion = proc_match.group(1)

            # counter the first 30 stimulus of each emotional block
            if current_emotion == "Fear" and fear_counter <= 30:
                trial_type = "Fear_first"
                fear_counter += 1
            elif current_emotion == "Fear" and fear_counter > 30:
                trial_type = "Fear_second"
                fear_counter += 1
            elif current_emotion == "Happy" and happy_counter <= 30:
                trial_type = "Happy_first"
                happy_counter += 1
            elif current_emotion == "Happy" and happy_counter > 30:
                trial_type = "Happy_second"
                happy_counter += 1

        # Capture stimulus
        stim_match = re.match(r'Stimulus:\s*(\S+)', line)
        if stim_match:
            current_stim = stim_match.group(1)

        # Capture onset time
        onset_match = re.match(r'(Happy|Fear)\.OnsetTime:\s*(\d+)', line)
        if onset_match:
            current_onset = int(onset_match.group(2))

        # Capture RT
        rt_match = re.match(r'(Happy|Fear)\.RT:\s*(\d+)', line)
        if rt_match:
            current_rt = int(rt_match.group(2))

        # At end of each stimulus logframe
        if line.startswith("*** LogFrame End ***"):
            # Append values to lists
            if current_onset is not None and current_stim != "practice.mpg":
                onsets.append(current_onset)
                durations.append(3300)
                trial_types.append(trial_type)
                response_times.append(current_rt if current_rt != 'n/a' else 'n/a')
                stim_files.append(current_stim)
                
            # Reset state for next LogFrame
            previous_block = current_emotion
            current_emotion = ''
            current_stim = ''
            current_onset = None
            current_rt = ''

    return onsets, durations, trial_types, response_times, stim_files


def write_events_file(output_path, onsets, durations, trial_types, response_times, stim_files):
    """
    Write data to the output tsv file path
    """
    if not (len(onsets) == len(durations) == len(trial_types) == len(response_times) == len(stim_files)):
        raise ValueError("Mismatch in lengths of onsets, durations, trial_type, stim_file, and response_times.")

    # If heudiconv was not used to run a clean conversion, then the .tsv file will not exist yet
    if os.path.exists(output_path):
        try:
            with open(output_path, "x", newline='') as f:
                writer = csv.DictWriter(
                    f,
                    delimiter='\t',
                    fieldnames=["onset", "duration", "trial_type", "response_time", "stim_file"]
                )
                writer.writeheader()
                for onset, duration, trial_type, rt, stim_file in zip(onsets, durations, trial_types, response_times, stim_files):
                    writer.writerow({
                        "onset": round(onset / 1000, 3),
                        "duration": round(duration / 1000, 3),
                        "trial_type": trial_type,
                        "response_time": round(rt / 1000, 3) if rt != 'n/a' else 'n/a',
                        "stim_file": stim_file
                    })
        except FileExistsError:
            logger.error(f"File {output_path} already exists")
    else:
        try:
            with open(output_path, "w", newline='') as f:
                writer = csv.DictWriter(
                    f,
                    delimiter='\t',
                    fieldnames=["onset", "duration", "trial_type", "response_time", "stim_file"]
                )
                writer.writeheader()
                for onset, duration, trial_type, rt, stim_file in zip(onsets, durations, trial_types, response_times, stim_files):
                    writer.writerow({
                        "onset": round(onset / 1000, 3),
                        "duration": round(duration / 1000, 3),
                        "trial_type": trial_type,
                        "response_time": round(rt / 1000, 3) if rt != 'n/a' else 'n/a',
                        "stim_file": stim_file
                    })
        except FileNotFoundError:
            logger.error(f"File {output_path} does not exist")


def process_subject_events(study_dir, subject, session, test=False):
    """
    Run all functions in order to generate events file, easier to just import the one function
    """
    # Get the BHV file for the given subject/session 
    bhv_file = get_bhv_file(study_dir, subject, session)
    if bhv_file is None:
            logger.info(f"Skipping sub-{subject}_ses-{session} due to missing or invalid BHV file.")
            return
    
    # Pull data from the bhv file as lists of each column for the .tsv files
    onsets, durations, trial_types, response_times, stim_files = get_bhv_info_new(bhv_file)
    # logger.info("Old collection method:")
    # onsets, durations, trial_types, response_times, stim_files = get_bhv_info_old(bhv_file)
    # logger.info(f"Onsets: {onsets}\nDurations: {durations}\nTrial Types: {trial_types}\nRTs: {response_times}\nStim File: {stim_files}")

    # Create the filepath, and write data to the file
    output_dir = Path(study_dir) / "Nifti" / f"sub-{subject}" / f"ses-{session}" / "func"
    output_path = output_dir / f"sub-{subject}_ses-{session}_task-facemorph_events.tsv"
    if not test:
        write_events_file(output_path, onsets, durations, trial_types, response_times, stim_files)
        logger.info(f"Wrote event file: {output_path}")
    else:
        logger.info(f"Onsets: {onsets}\nDurations: {durations}\nTrial Types: {trial_types}\nRTs: {response_times}\nStim File: {stim_files}")
        logger.info("End test")

# Runs a given command in a python interface
def run_command(description, command):
    logger.info(description)
    logger.info(command)
    try:
        subprocess.run(command, check=True)
    except subprocess.CalledProcessError as e:
        logger.error(f"{description} failed with code {e.returncode}")
        sys.exit(e.returncode)

def main():
    logger.info("Testing pipeline functions...")


if __name__ == "__main__":
    main()