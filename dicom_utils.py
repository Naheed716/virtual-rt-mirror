"""DICOM validation and geometry helpers for the educational app."""

from __future__ import annotations

import io
from typing import Iterable

import numpy as np
import pydicom


class DICOMValidationError(ValueError):
    """Raised when uploaded DICOM objects cannot be safely overlaid."""


def validate_ct_series(datasets: list) -> list:
    """Validate a single, geometrically consistent CT series and sort its slices."""
    if not datasets:
        raise DICOMValidationError("No readable DICOM files were uploaded.")

    series_uids = set()
    study_uids = set()
    frame_uids = set()
    sop_uids = set()
    orientation_reference = None

    for index, ds in enumerate(datasets, start=1):
        if getattr(ds, "Modality", None) != "CT":
            raise DICOMValidationError(f"Uploaded object {index} is not a CT image.")

        series_uid = getattr(ds, "SeriesInstanceUID", None)
        study_uid = getattr(ds, "StudyInstanceUID", None)
        frame_uid = getattr(ds, "FrameOfReferenceUID", None)
        sop_uid = getattr(ds, "SOPInstanceUID", None)
        if not series_uid or not study_uid or not frame_uid or not sop_uid:
            raise DICOMValidationError(
                f"CT image {index} is missing required study, series, frame, or instance identifiers."
            )
        series_uids.add(str(series_uid))
        study_uids.add(str(study_uid))
        frame_uids.add(str(frame_uid))
        sop_uids.add(str(sop_uid))
        if not all(hasattr(ds, name) for name in (
            "ImagePositionPatient", "ImageOrientationPatient", "PixelSpacing"
        )):
            raise DICOMValidationError(f"CT image {index} is missing image geometry.")
        try:
            frame_count = int(getattr(ds, "NumberOfFrames", 1))
        except (TypeError, ValueError) as exc:
            raise DICOMValidationError(f"CT image {index} has an invalid frame count.") from exc
        if frame_count != 1:
            raise DICOMValidationError("Multi-frame CT objects are not supported.")

        try:
            position = np.asarray(ds.ImagePositionPatient, dtype=float)
            orientation = np.asarray(ds.ImageOrientationPatient, dtype=float)
            spacing = np.asarray(ds.PixelSpacing, dtype=float)
        except (TypeError, ValueError) as exc:
            raise DICOMValidationError(f"CT image {index} has invalid image geometry.") from exc

        if position.shape != (3,) or orientation.shape != (6,) or spacing.shape != (2,):
            raise DICOMValidationError(f"CT image {index} has invalid image geometry.")
        if not np.all(np.isfinite(position)) or not np.all(np.isfinite(orientation)):
            raise DICOMValidationError(f"CT image {index} has non-finite image geometry.")
        if not np.all(np.isfinite(spacing)) or np.any(spacing <= 0):
            raise DICOMValidationError(f"CT image {index} has invalid pixel spacing.")

        row_direction = orientation[:3]
        column_direction = orientation[3:]
        if (
            not np.isclose(np.linalg.norm(row_direction), 1.0, atol=1e-3)
            or not np.isclose(np.linalg.norm(column_direction), 1.0, atol=1e-3)
            or not np.isclose(np.dot(row_direction, column_direction), 0.0, atol=1e-3)
        ):
            raise DICOMValidationError(f"CT image {index} has invalid orientation.")

        if orientation_reference is None:
            orientation_reference = orientation
        elif not np.allclose(orientation, orientation_reference, atol=1e-4):
            raise DICOMValidationError("CT images have inconsistent orientations.")

    if len(series_uids) != 1:
        raise DICOMValidationError("Upload CT images from one series only.")
    if len(study_uids) != 1:
        raise DICOMValidationError("CT images do not belong to one study.")
    if len(frame_uids) != 1:
        raise DICOMValidationError("CT images have inconsistent frames of reference.")
    if len(sop_uids) != len(datasets):
        raise DICOMValidationError("The CT series contains duplicate image instances.")

    row_direction = orientation_reference[:3]
    column_direction = orientation_reference[3:]
    normal = np.cross(row_direction, column_direction)
    return sorted(
        datasets,
        key=lambda ds: float(
            np.dot(np.asarray(ds.ImagePositionPatient, dtype=float), normal)
        ),
    )


def load_dicom_series(files: Iterable) -> list:
    """Read uploaded files as DICOM and validate one CT series."""
    datasets = []
    for uploaded_file in files:
        try:
            uploaded_file.seek(0)
            datasets.append(pydicom.dcmread(io.BytesIO(uploaded_file.read())))
        except (OSError, pydicom.errors.InvalidDicomError, ValueError, AttributeError) as exc:
            name = getattr(uploaded_file, "name", "uploaded file")
            raise DICOMValidationError(f"Could not read {name} as DICOM.") from exc
    return validate_ct_series(datasets)


def validate_rtstruct_for_series(rtstruct, ct_datasets: list) -> None:
    """Require the RTSTRUCT to reference the uploaded CT series and frame."""
    if getattr(rtstruct, "Modality", None) != "RTSTRUCT":
        raise DICOMValidationError("The uploaded structure file is not an RTSTRUCT.")
    if not ct_datasets:
        raise DICOMValidationError("No CT series is available for this structure set.")

    ct_series_uids = {str(ds.SeriesInstanceUID) for ds in ct_datasets}
    ct_study_uids = {str(ds.StudyInstanceUID) for ds in ct_datasets}
    ct_frame_uids = {str(ds.FrameOfReferenceUID) for ds in ct_datasets}

    rt_frames = {
        str(item.FrameOfReferenceUID)
        for item in getattr(rtstruct, "ReferencedFrameOfReferenceSequence", [])
        if getattr(item, "FrameOfReferenceUID", None)
    }
    rt_series = {
        str(series.SeriesInstanceUID)
        for study in getattr(rtstruct, "RTReferencedStudySequence", [])
        for series in getattr(study, "RTReferencedSeriesSequence", [])
        if getattr(series, "SeriesInstanceUID", None)
    }
    rt_studies = {
        str(study.ReferencedSOPInstanceUID)
        for study in getattr(rtstruct, "RTReferencedStudySequence", [])
        if getattr(study, "ReferencedSOPInstanceUID", None)
    }

    if not rt_frames:
        raise DICOMValidationError("RTSTRUCT is missing its referenced frame of reference.")
    if not rt_series:
        raise DICOMValidationError("RTSTRUCT is missing its referenced CT series.")
    if not rt_studies:
        raise DICOMValidationError("RTSTRUCT is missing its referenced CT study.")
    if rt_studies != ct_study_uids:
        raise DICOMValidationError("RTSTRUCT does not reference the uploaded CT study.")
    if rt_frames != ct_frame_uids:
        raise DICOMValidationError("RTSTRUCT and CT do not share the same frame of reference.")
    if rt_series != ct_series_uids:
        raise DICOMValidationError("RTSTRUCT does not reference the uploaded CT series.")


def contour_matches_slice(contour, ds, tolerance_mm: float = 1.0) -> bool:
    """Check that a contour references or geometrically lies on a CT slice."""
    references = getattr(contour, "ContourImageSequence", None)
    if references:
        sop_uid = str(getattr(ds, "SOPInstanceUID", ""))
        return any(
            str(getattr(reference, "ReferencedSOPInstanceUID", "")) == sop_uid
            for reference in references
        )

    try:
        points = np.asarray(contour.ContourData, dtype=float).reshape(-1, 3)
        position = np.asarray(ds.ImagePositionPatient, dtype=float)
        orientation = np.asarray(ds.ImageOrientationPatient, dtype=float)
    except (AttributeError, TypeError, ValueError):
        return False
    if not len(points) or orientation.shape != (6,) or position.shape != (3,):
        return False

    normal = np.cross(orientation[:3], orientation[3:])
    plane = float(np.dot(position, normal))
    point_planes = points @ normal
    return bool(np.all(np.abs(point_planes - plane) <= tolerance_mm))


def dicom_to_pixels(contour_points: Iterable[float], ds) -> tuple[np.ndarray, np.ndarray]:
    """Map DICOM contour points (mm) onto a CT image's pixel coordinates."""
    try:
        data = np.asarray(contour_points, dtype=float).reshape(-1, 3)
        ipp = np.asarray(ds.ImagePositionPatient, dtype=float)
        spacing = np.asarray(ds.PixelSpacing, dtype=float)
        orientation = np.asarray(ds.ImageOrientationPatient, dtype=float)
    except (AttributeError, TypeError, ValueError) as exc:
        raise DICOMValidationError("Contour or CT image geometry is invalid.") from exc

    if ipp.shape != (3,) or spacing.shape != (2,) or orientation.shape != (6,):
        raise DICOMValidationError("Contour or CT image geometry is invalid.")
    if not np.all(np.isfinite(data)) or not np.all(np.isfinite(ipp)) or not np.all(np.isfinite(orientation)):
        raise DICOMValidationError("Contour or CT geometry contains invalid values.")
    if not np.all(np.isfinite(spacing)) or np.any(spacing <= 0):
        raise DICOMValidationError("CT pixel spacing must be positive.")

    row_direction = orientation[:3]
    column_direction = orientation[3:]
    relative = data - ipp
    pixel_columns = np.dot(relative, row_direction) / spacing[1]
    pixel_rows = np.dot(relative, column_direction) / spacing[0]
    return pixel_columns, pixel_rows
