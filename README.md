# Virtual RT Mirror

An educational Streamlit demonstration of CT simulation, RT planning concepts,
LINAC/Cobalt-60 simulations, and radiotherapy physics.

**This application is not for clinical treatment planning or treatment
delivery.**

All dose, DVH, monitor-unit, machine-control, and QA-style outputs are
illustrative simulations, not clinical calculations or safety checks. The
uploaded RTSTRUCT view only displays contours and is not a treatment-planning
system.

The AI tutor sends prompts to the external Pollinations service, and browser
speech recognition may be handled by the browser provider. Do not enter
identifiable patient information in the tutor or upload patient-identifiable
DICOM files or treatment sheets.

Reusable DICOM validation, example physics calculations, QA-style thresholds,
and bounded tutor requests are kept in `dicom_utils.py`, `physics_utils.py`,
`qa_utils.py`, and `tutor_utils.py`.

## Run locally

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

## Tests

```bash
python -m pip install -r requirements-dev.txt
pytest -q
```