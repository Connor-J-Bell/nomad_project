#!/bin/bash

STUDY_DIR="/home/connor.bell3-umw/data/NoMAD"
LOG_DIR="/home/connor.bell3-umw/project_root/nomad_project/logs/pipeline_logs"

# Create job/log directories if they do not exist
mkdir -p -- "$LOG_DIR"

# Activate conda environment
# shellcheck disable=SC1090
. ~/sourceconda 
conda activate nomad_env

# Full NoMAD subject list
declare -a subjects=(
    "0019"
    "0034"
)

# Loop through the list of subjects, queueing a job for each
for subject in "${subjects[@]}"; do
    runtime="$(date)"
    echo "Submitting a job for subjec ${subject}, at ${runtime}"

    # Clear output log before running jobs
    logfile="$LOG_DIR/sub-$subject.pipeline.log"

    : > "$logfile"

    # Build command
    CMD="python /home/connor.bell3-umw/project_root/nomad_project/scripts/run_pipeline.py \
        --study-dir ${STUDY_DIR} \
        --subject ${subject} \
        --steps preproc analysis"

    echo "Run command: "
    echo "${CMD}"
    echo "Writing log output to : ${logfile}"

    # Ask confirmation of command before submitting
    read -p "Submit the above command? (y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        # Run pipeline
        bsub -n 4 -R "rusage[mem=8G] span[hosts=1]" \
            -W 48:00 -q long \
            -o "$logfile" \
            "$CMD 2>&1"
    fi

    echo "-----------------------------------------------"

done