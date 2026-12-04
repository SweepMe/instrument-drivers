"""Get a driver version (git revision or working tree) and trace it in a separate process."""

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

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CACHE = HERE / ".cache"
TIMEOUT_S = 180


def git(*args: str) -> bytes:
    """Run git in the repository and return its output."""
    return subprocess.run(["git", *args], cwd=REPO, check=True, capture_output=True).stdout  # noqa: S603, S607


def resolve(revision: str) -> str:
    """Return the commit hash of a revision."""
    return git("rev-parse", "--verify", f"{revision}^{{commit}}").decode().strip()


def src_files(revision: str) -> list[str]:
    """Return the files directly in src/ at a revision (e.g. shared base classes some drivers load)."""
    listing = git("ls-tree", "--name-only", revision, "src/").decode().splitlines()
    tree = set(git("ls-tree", "-d", "--name-only", revision, "src/").decode().splitlines())
    return [path for path in listing if path not in tree]


def driver_source(driver: str, revision: str | None) -> Path:
    """Return a src folder holding a copy of the driver at a git revision, or of the working tree for None.

    A copy, so that a run never writes into the checkout; revisions are cached by commit hash.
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
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            archive.extractall(root.parent, filter="data")
    return root


def trace_driver(driver: str, revision: str | None, parameters: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run the driver at a revision (None: working tree) in its own process and return its trace."""
    src = driver_source(driver, revision)
    with tempfile.TemporaryDirectory(prefix="command_trace_") as work:
        output = Path(work) / "trace.json"
        command = [sys.executable, str(HERE / "tracer.py"), str(src), driver, str(output)]
        if parameters is not None:
            parameters_file = Path(work) / "parameters.json"
            parameters_file.write_text(json.dumps(parameters), encoding="utf-8")
            command.append(str(parameters_file))
        process = subprocess.run(  # noqa: S603 - own script
            command, cwd=work, capture_output=True, text=True, timeout=TIMEOUT_S, check=False,
        )
        if not output.exists():
            msg = f"tracer of {driver} at {revision or 'working tree'} failed:\n{process.stdout}\n{process.stderr}"
            raise RuntimeError(msg)
        return json.loads(output.read_text(encoding="utf-8"))
