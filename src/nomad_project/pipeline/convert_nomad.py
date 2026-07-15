def create_key(
    template,
    outtype: tuple[str, ...] = ("nii.gz",),
    annotation_classes: None = None,
) -> tuple[str, tuple[str, ...], None]:
    if template is None or not template:
        raise ValueError("Template must be a valid format string")
    return template, outtype, annotation_classes


def infotodict(seqinfo):
    """Heuristic evaluator for determining which runs belong where"""
    t1w = create_key('sub-{subject}/{session}/anat/sub-{subject}_{session}_T1w')
    dir_ap = create_key('sub-{subject}/{session}/fmap/sub-{subject}_{session}_dir-ap_epi')
    dir_pa = create_key('sub-{subject}/{session}/fmap/sub-{subject}_{session}_dir-pa_epi')
    facemorph = create_key('sub-{subject}/{session}/func/sub-{subject}_{session}_task-facemorph_bold')

    # Dictionary to store information
    info = {t1w: [], dir_ap: [], dir_pa: [], facemorph: []}

    for s in seqinfo:

        # Sort Dicoms by Protocol Name
        protocol = s.protocol_name.lower()

        # Anatomical images
        if 'mprage' in protocol:
            info[t1w].append(s.series_id)

        # Functional Task
        if "fmri_2b3_1" in protocol:
            info[facemorph].append(s.series_id)

        # Fieldmaps
        if '2b3_1_ap' in s.protocol_name:
            info[dir_ap].append(s.series_id)
        if '2b3_1_pa' in s.protocol_name:
            info[dir_pa].append(s.series_id)

        # ----------------------------------------------

        # # Sort Dicoms by Dicom directory name
        # dicom_dir = s.dcm_dir_name.lower()

        # # Anat folder
        # if 'mprage_201' in dicom_dir:
        #     info[t1w].append(s.series_id)
        
        # # Func folder
        # if 'fmri_2b3_1_301' in dicom_dir:
        #     info[facemorph].append(s.series_id)

        # # Fmap folder
        # if '2b3_1_ap_401' in dicom_dir:
        #     info[dir_ap].append(s.series_id)
        # if '2b3_1_pa_501' in dicom_dir:
        #     info[dir_pa].append(s.series_id)

        # ----------------------------------------------

        # # Sort Dicoms by series_uid
        # uid = s.series_uid.lower()

        # # Anatomical images
        # if '1.3.46.670589.11.23033.5.0.8200.2025041009592464327' in str(uid):
        #     info[t1w].append(s.series_id)

        # # Functional Task
        # if '1.3.46.670589.11.23033.5.0.8200.2025041010062930512' in str(uid):
        #     info[facemorph].append(s.series_id)

        # # Fieldmaps
        # if '1.3.46.670589.11.23033.5.0.8200.2025041010194703514' in str(uid):
        #     info[dir_ap].append(s.series_id)
        # if '1.3.46.670589.11.23033.5.0.8200.2025041010204215525' in str(uid):
        #     info[dir_pa].append(s.series_id)

    return info
