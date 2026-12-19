import pytest
from pydicom.dataset import Dataset
from pydicom.sequence import Sequence

from dicom_utils import (
    DICOMValidationError,
    contour_matches_slice,
    dicom_to_pixels,
    validate_ct_series,
    validate_rtstruct_for_series,
)


def make_ct(z, series_uid="1.2.3", frame_uid="1.2.4", sop_uid=None):
    ds = Dataset()
    ds.Modality = "CT"
    ds.StudyInstanceUID = "1.2.2"
    ds.SeriesInstanceUID = series_uid
    ds.FrameOfReferenceUID = frame_uid
    ds.SOPInstanceUID = sop_uid or f"1.2.5.{z + 1}"
    ds.ImagePositionPatient = [0.0, 0.0, float(z)]
    ds.ImageOrientationPatient = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0]
    ds.PixelSpacing = [1.0, 1.0]
    return ds


def test_dicom_contour_coordinates_are_mapped_to_pixels():
    ds = Dataset()
    ds.ImagePositionPatient = [10.0, 20.0, 0.0]
    ds.PixelSpacing = [2.0, 2.0]
    ds.ImageOrientationPatient = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0]

    px, py = dicom_to_pixels([12.0, 24.0, 0.0], ds)

    assert px[0] == 1.0
    assert py[0] == 2.0


def test_dicom_contour_mapping_respects_orientation_and_pixel_spacing():
    ds = Dataset()
    ds.ImagePositionPatient = [10.0, 20.0, 0.0]
    ds.PixelSpacing = [2.0, 4.0]
    ds.ImageOrientationPatient = [0.0, 1.0, 0.0, -1.0, 0.0, 0.0]

    px, py = dicom_to_pixels([7.0, 22.0, 0.0], ds)

    assert px[0] == 0.5
    assert py[0] == 1.5


def test_ct_series_is_sorted_by_patient_position():
    ordered = validate_ct_series([make_ct(3), make_ct(1), make_ct(2)])
    assert [float(ds.ImagePositionPatient[2]) for ds in ordered] == [1, 2, 3]

def test_ct_series_sorts_oblique_slices_by_slice_normal():
    slices = [make_ct(0), make_ct(1), make_ct(2)]
    for ds, y in zip(slices, [0.0, 2.0, 1.0]):
        ds.ImageOrientationPatient = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0]
        ds.ImagePositionPatient = [0.0, y, 0.0]

    ordered = validate_ct_series(slices)

    assert [float(ds.ImagePositionPatient[1]) for ds in ordered] == [2.0, 1.0, 0.0]


def test_ct_series_rejects_mixed_series():
    with pytest.raises(DICOMValidationError, match="one series"):
        validate_ct_series([make_ct(0), make_ct(1, series_uid="1.2.9")])

    with pytest.raises(DICOMValidationError, match="one study"):
        second = make_ct(1)
        second.StudyInstanceUID = "1.2.8"
        validate_ct_series([make_ct(0), second])


def test_rtstruct_must_reference_uploaded_ct_frame_and_series():
    ct = [make_ct(0)]
    rtstruct = Dataset()
    rtstruct.Modality = "RTSTRUCT"
    frame = Dataset()
    frame.FrameOfReferenceUID = "1.2.4"
    rtstruct.ReferencedFrameOfReferenceSequence = Sequence([frame])
    study = Dataset()
    study.ReferencedSOPInstanceUID = "1.2.2"
    series = Dataset()
    series.SeriesInstanceUID = "1.2.3"
    study.RTReferencedSeriesSequence = Sequence([series])
    rtstruct.RTReferencedStudySequence = Sequence([study])

    validate_rtstruct_for_series(rtstruct, ct)
    series.SeriesInstanceUID = "1.2.9"
    with pytest.raises(DICOMValidationError, match="does not reference"):
        validate_rtstruct_for_series(rtstruct, ct)
    series.SeriesInstanceUID = "1.2.3"
    frame.FrameOfReferenceUID = "1.2.8"
    with pytest.raises(DICOMValidationError, match="frame of reference"):
        validate_rtstruct_for_series(rtstruct, ct)


def test_contour_slice_match_uses_referenced_instance():
    ds = make_ct(0, sop_uid="1.2.5.1")
    contour = Dataset()
    reference = Dataset()
    reference.ReferencedSOPInstanceUID = "1.2.5.1"
    contour.ContourImageSequence = Sequence([reference])
    assert contour_matches_slice(contour, ds)


def test_contour_without_instance_reference_uses_plane_position():
    ds = make_ct(2)
    contour = Dataset()
    contour.ContourData = [0, 0, 2, 1, 1, 2, 2, 2, 2]
    assert contour_matches_slice(contour, ds)

    contour.ContourData = [0, 0, 4, 1, 1, 4, 2, 2, 4]
    assert not contour_matches_slice(contour, ds)
