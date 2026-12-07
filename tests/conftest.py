import os
from collections.abc import Iterator
from pathlib import Path

import pytest


@pytest.fixture(scope="session", autouse=True)
def _add_source_to_subprocess_pythonpath() -> Iterator[None]:
    source_path = str(Path(__file__).resolve().parents[1] / "src")
    original_pythonpath = os.environ.get("PYTHONPATH")
    python_paths = original_pythonpath.split(os.pathsep) if original_pythonpath else []
    if source_path not in python_paths:
        os.environ["PYTHONPATH"] = os.pathsep.join([source_path, *python_paths])

    yield

    if original_pythonpath is None:
        os.environ.pop("PYTHONPATH", None)
    else:
        os.environ["PYTHONPATH"] = original_pythonpath
