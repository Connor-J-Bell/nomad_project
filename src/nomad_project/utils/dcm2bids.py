# nomad_project/src/nomad_project/utils/dcm2bids.py

"""
dcm2bids_convert.py
 
Converts dcm2niix output for a single subject/session into BIDS structure.
 
Expected dcm2niix filename format (from -f "%p__%s__%d"):
    {protocol}__{series_number}__{series_description}[_e1][_ph][_i00001].nii.gz
 
BIDS mapping applied:
    MPRAGE_*            → anat/sub-{sub}_ses-{ses}_T1w
    fMRI_2B3_1_*        → func/sub-{sub}_ses-{ses}_task-facemorph_bold
    2B3_1_AP_*          → fmap/sub-{sub}_ses-{ses}_dir-ap_epi
    2B3_1_PA_*          → fmap/sub-{sub}_ses-{ses}_dir-pa_epi
    B0-Map_*_e1         → fmap/sub-{sub}_ses-{ses}_echo-1_magnitude
    B0-Map_*_e1_ph      → fmap/sub-{sub}_ses-{ses}_echo-1_phase
    B0-Map_*_e2         → fmap/sub-{sub}_ses-{ses}_echo-2_magnitude
    B0-Map_*_e2_ph      → fmap/sub-{sub}_ses-{ses}_echo-2_phase
 
Scouts/planning scans (SmartBrain, MPR_-_SmartBrain,
Patient_Aligned_MPR, DEFAULT_PS) are skipped entirely.
"""

import shutil
from pathlib import Path

from nomad_project.utils.logger import get_logger
logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Scout / planning series to ignore
# ---------------------------------------------------------------------------
SKIP_PREFIXES = (
    "SmartBrain_",
    "MPR_-_SmartBrain_",
    "Patient_Aligned_MPR_",
    "DEFAULT_PS_",
)

def _classify(stem: str, task_name: str):
    """
    Given a dcm2niix file stem (without extension), return (bids_subdir, bids_suffix)
    or None if the file should be skipped.
 
    Matching is done on startswith/endswith patterns against the full stem.
    """
    
    # --- Skip scouts ---
    for prefix in SKIP_PREFIXES:
        if stem.startswith(prefix):
            return None
 
    # --- T1w anatomical ---
    if stem.startswith("MPRAGE_"):
        return ("anat", "T1w")
 
    # --- fMRI BOLD ---
    if stem.startswith("fMRI_2B3_1_"):
        return ("func", f"task-{task_name}_bold")
 
    # --- Pepolar fieldmaps (opposite phase-encode EPI) ---
    # Lowercase dir- entity to match existing BIDS convention
    if stem.startswith("2B3_1_AP_"):
        return ("fmap", "dir-ap_epi")
    if stem.startswith("2B3_1_PA_"):
        return ("fmap", "dir-pa_epi")
 
    # --- B0 dual-echo magnitude / phase fieldmaps ---
    # Order matters: check _ph variants before plain _e1/_e2
    if stem.startswith("B0-Map_"):
        if stem.endswith("_e1_ph"):
            return ("fmap", "echo-1_phase")
        if stem.endswith("_e2_ph"):
            return ("fmap", "echo-2_phase")
        if stem.endswith("_e1"):
            return ("fmap", "echo-1_magnitude")
        if stem.endswith("_e2"):
            return ("fmap", "echo-2_magnitude")
 
    logger.warning("Unrecognised stem, skipping: %s", stem)
    return None


# def convert_dcm2niix_to_bids(
#     dcm2niix_dir: str | Path,
#     bids_subject_session_dir: str | Path,
#     sub: str,
#     ses: str | None = None,
#     task_name: str = "facemorph",
#     overwrite: bool = False,
# ) -> dict[str, Path]:
def convert_dcm2niix_to_bids(dcm2niix_dir, bids_subject_session_dir, sub, ses, task_name, overwrite):
    """
    Copy and rename dcm2niix output files into a BIDS subject/session directory.

    Parameters
    ----------
    dcm2niix_dir : path to the dcm2niix output folder
        e.g. .../Nifti/sub-0019/ses-1/dcm2niix_output
    bids_subject_session_dir : path to the BIDS subject+session root
        e.g. .../BIDS/sub-0019/ses-1
        Sub-directories (anat/, func/, fmap/) are created automatically.
    sub : subject label WITHOUT the "sub-" prefix, e.g. "0019"
    ses : session label WITHOUT the "ses-" prefix, e.g. "1".
        Pass None for single-session datasets.
    task_name : task label for fMRI BOLD files (default "facemorph")
    overwrite : if True, overwrite existing BIDS files; if False, skip them.

    Returns
    -------
    dict mapping source path (str) -> destination path (Path) for every file copied.
    """
    dcm2niix_dir = Path(dcm2niix_dir)
    bids_dir = Path(bids_subject_session_dir)

    if not dcm2niix_dir.is_dir():
        raise FileNotFoundError(f"dcm2niix directory not found: {dcm2niix_dir}")

    copied: dict[str, Path] = {}
    skipped: list[str] = []

    # Process .nii.gz first, then bare .nii (so .nii.gz takes priority if both exist)
    nii_files = sorted(dcm2niix_dir.glob("*.nii.gz")) + sorted(dcm2niix_dir.glob("*.nii"))

    # Track which BIDS stems have already been written (to avoid a bare .nii overwriting
    # a .nii.gz we already copied)
    written_stems: set[str] = set()

    for nii_path in nii_files:
        name = nii_path.name
        if name.endswith(".nii.gz"):
            stem = name[: -len(".nii.gz")]
            ext = ".nii.gz"
        else:
            stem = name[: -len(".nii")]
            ext = ".nii"
        
        result = _classify(stem, task_name)
        if result is None:
            skipped.append(name)
            continue

        bids_subdir, suffix = result

        # Build BIDS filename stem 
        bids_stem_parts = [f"sub-{sub}"]
        if ses:
            bids_stem_parts.append(f"ses-{ses}")
        bids_stem_parts.append(suffix)
        bids_stem_str = "_".join(bids_stem_parts)

        # Skip bare .nii if we already wrote a .nii.gz for this stem
        if ext ==".nii" and bids_stem_str in written_stems:
            logger.debug("Skipping bare .nii (already have .nii.gz): %s", name)
            skipped.append(name)
            continue

        out_dir = bids_dir / bids_subdir
        out_dir.mkdir(parents=True, exist_ok=True)

        # Copy NIfTI
        dest_nii = out_dir / f"{bids_stem_str}{ext}"
        _copy_file(nii_path, dest_nii, overwrite, copied)
        written_stems.add(bids_stem_str)

        # Copy matching sidecar JSON
        json_src = dcm2niix_dir / f"{stem}.json"
        if json_src.exists():
            dest_json = out_dir / f"{bids_stem_str}.json"
            _copy_file(json_src, dest_json, overwrite, copied)

    if skipped:
        logger.info("Skipped %d scout/unrecognized files: %s", len(skipped), skipped)

    logger.info("BIDS conversion complete - %d files copied to %s", len(copied), bids_dir)
    return copied


def _copy_file(
    src: Path,
    dst: Path,
    overwrite: bool,
    copied: dict,
) -> None:
    if dst.exists() and not overwrite:
        logger.warning("Destination exists, skipping (pass overwrite=True to replace): %s", dst)
        return
    shutil.copy2(src, dst)
    copied[str(src)] = dst
    logger.debug(" %s -> %s", src.name, dst)


# ---------------------------------------------------------------------------
# Example usage
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")

    subject = "0034"
    sessions = ["1","2"]
    
    for session in sessions:
        copied_files = convert_dcm2niix_to_bids(
            dcm2niix_dir=f"/home/connor.bell3-umw/data/NoMAD/Nifti/sub-{subject}/ses-{session}/dcm2niix_output",
            bids_subject_session_dir=f"/home/connor.bell3-umw/data/NoMAD/Nifti/sub-{subject}/ses-{session}",
            sub=subject,
            ses=session,
            task_name="facemorph",
            overwrite=False,
        )

        print("\nFiles copied:")
        for src, dst in copied_files.items():
            print(f"  {Path(src).name:80s} → {dst}")

