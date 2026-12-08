"""Get a driver version (git revision or working tree) and trace it in a separate process.

A driver's case and baseline live in its tests/command_trace folder, so they come from the same version as the driver
code: the working tree, or the git revision that is traced.
"""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any

from case import BASELINE_FILE, CASE_FILE, driver_of

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SRC = REPO / "src"
CACHE = HERE / ".cache"
TIMEOUT_S = 180


def git(*args: str) -> bytes:
    """Run git in the repository and return its output; a failure raises an error with git's message."""
    try:
        return subprocess.run(["git", *args], cwd=REPO, check=True, capture_output=True).stdout  # noqa: S603, S607
    except subprocess.CalledProcessError as exc:
        msg = f"git {' '.join(args)} failed: {exc.stderr.decode(errors='replace').strip()}"
        raise RuntimeError(msg) from exc


def resolve(revision: str) -> str:
    """Return the commit hash of a revision."""
    return git("rev-parse", "--verify", f"{revision}^{{commit}}").decode().strip()


def src_files(revision: str) -> list[str]:
    """Return the files directly in src/ at a revision (e.g. shared base classes some drivers load)."""
    listing = git("ls-tree", "--name-only", revision, "src/").decode().splitlines()
    tree = set(git("ls-tree", "-d", "--name-only", revision, "src/").decode().splitlines())
    return [path for path in listing if path not in tree]


def case_names(revision: str | None = None) -> list[str]:
    """Return the drivers that have a case file in the working tree (None) or at a git revision."""
    if revision is None:
        return sorted(driver_of(path) for path in SRC.glob(f"*/{CASE_FILE.as_posix()}"))
    listing = git("ls-tree", "-r", "--name-only", resolve(revision), "src/").decode().splitlines()
    # src/<driver>/tests/command_trace/trace_case.py, not a file of the same name deeper in a driver's libraries
    return sorted(parts[1] for parts in (path.split("/") for path in listing) if parts[2:] == list(CASE_FILE.parts))


def driver_folder(driver: str, revision: str | None = None) -> Path:
    """Return the driver folder in the working tree (None), or in the cached copy of a git revision."""
    return SRC / driver if revision is None else driver_source(driver, revision) / driver


def case_file(driver: str, revision: str | None = None) -> Path:
    """Return the case file of a driver in the working tree (None) or at a git revision."""
    return driver_folder(driver, revision) / CASE_FILE


def baseline_file(driver: str, revision: str | None = None) -> Path:
    """Return the baseline file of a driver in the working tree (None) or at a git revision."""
    return driver_folder(driver, revision) / BASELINE_FILE


def driver_source(driver: str, revision: str | None) -> Path:
    """Return a src folder holding a copy of the driver at a git revision, or of the working tree for None.

    A copy, so that a run never writes into the checkout; revisions are cached by commit hash. A revision is unpacked
    into a staging folder first and its driver folder is moved into the cache only when complete, so an interrupted
    run never leaves a partial driver that a later run would reuse.
    """
    if revision is None:
        root = CACHE / "worktree" / "src"
        if (root / driver).exists():
            shutil.rmtree(root / driver)
        shutil.copytree(REPO / "src" / driver, root / driver, ignore=shutil.ignore_patterns("__pycache__"))
        for item in (REPO / "src").iterdir():
            if item.is_file():
                shutil.copy2(item, root / item.name)
        return root
    commit = resolve(revision)
    root = CACHE / commit / "src"
    if not (root / driver).exists():
        if not git("ls-tree", "-d", "--name-only", commit, f"src/{driver}").strip():
            msg = f"{driver} does not exist at {revision}"
            raise FileNotFoundError(msg)
        data = git("archive", "--format=tar", commit, f"src/{driver}", *src_files(commit))
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root.parent, prefix="staging_") as staging:
            with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                archive.extractall(staging, filter="data")
            for item in (Path(staging) / "src").iterdir():
                if not (root / item.name).exists():
                    item.replace(root / item.name)  # a rename: the folder appears complete or not at all
    return root


def trace_driver(
    driver: str,
    revision: str | None,
    parameters: dict[str, Any] | None = None,
    case: Path | None = None,
) -> dict[str, Any]:
    """Run the driver at a revision (None: working tree) in its own process and return its trace.

    The case is the driver's own at that revision, unless another case file is given (compare_versions.py runs the
    old version with the case of the new one).
    """
    src = driver_source(driver, revision)
    case = case or src / driver / CASE_FILE
    with tempfile.TemporaryDirectory(prefix="command_trace_") as work:
        output = Path(work) / "trace.json"
        command = [sys.executable, str(HERE / "tracer.py"), str(src), driver, str(case), str(output)]
        if parameters is not None:
            parameters_file = Path(work) / "parameters.json"
            parameters_file.write_text(json.dumps(parameters), encoding="utf-8")
            command.append(str(parameters_file))
        process = subprocess.run(  # noqa: S603 - own script
            command,
            cwd=work,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_S,
            check=False,
        )
        if not output.exists():
            msg = f"tracer of {driver} at {revision or 'working tree'} failed:\n{process.stdout}\n{process.stderr}"
            raise RuntimeError(msg)
        return json.loads(output.read_text(encoding="utf-8"))
