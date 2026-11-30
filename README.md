# Pakshi

An assisted local experiment turning Markdown study notes into Manim explanations.

Use Python 3.12 and a virtual environment named `venv`. Install the package with
`python -m pip install -e .`.

Prepare a chapter with `pakshi prepare SOURCE RUN_DIR`. After the assistant writes
a plan, run `pakshi check-plan RUN_DIR`. Structural checks do not establish factual
accuracy. See `docs/scene-plan.md` for the version 1 format.

Run focused checks with `python -m unittest discover -s tests -v`.
