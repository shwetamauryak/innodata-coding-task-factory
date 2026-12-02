"""Repository analyzer: extracts git metadata, Python AST maps, and pytest targets."""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

from .models import ModuleSummary, RepoProfile


DEFAULT_REPO_URL = "https://github.com/pallets/click.git"
DEFAULT_TAG = "8.5.1"


def ensure_repo_clone(
    repo_dir: Path,
    repo_url: str = DEFAULT_REPO_URL,
    ref: str = DEFAULT_TAG,
) -> Path:
    """Ensure a clean local clone of pallets/click checked out at `ref`."""
    repo_dir = repo_dir.resolve()
    if not (repo_dir / ".git").exists():
        repo_dir.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["git", "clone", "--quiet", repo_url, str(repo_dir)],
            check=True,
        )
    subprocess.run(
        ["git", "-C", str(repo_dir), "checkout", "--quiet", "--force", ref],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(repo_dir), "clean", "-fdq"],
        check=True,
    )
    return repo_dir


def resolve_commit_hash(repo_dir: Path, ref: str = "HEAD") -> str:
    """Return the full 40-character commit SHA for `ref`."""
    out = subprocess.check_output(
        ["git", "-C", str(repo_dir), "rev-parse", f"{ref}^{{commit}}"],
        text=True,
    ).strip()
    if len(out) != 40:
        raise ValueError(f"Expected 40-char commit hash, got: {out!r}")
    return out


def analyze_python_ast(repo_dir: Path, src_subdir: str = "src/click") -> dict[str, ModuleSummary]:
    """Parse Python modules under `src_subdir` into AST summaries."""
    summaries: dict[str, ModuleSummary] = {}
    base = repo_dir / src_subdir
    for py_file in sorted(base.rglob("*.py")):
        rel_path = py_file.relative_to(repo_dir).as_posix()
        source = py_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=rel_path)
        classes: dict[str, list[str]] = {}
        functions: list[str] = []
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                methods = [
                    child.name
                    for child in node.body
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                ]
                classes[node.name] = methods
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append(node.name)
        summaries[rel_path] = ModuleSummary(
            rel_path=rel_path,
            classes=classes,
            functions=functions,
            line_count=len(source.splitlines()),
        )
    return summaries


def collect_existing_tests(repo_dir: Path, python_exe: str) -> tuple[list[str], list[str]]:
    """Discover real test files and node IDs using pytest --collect-only."""
    test_files = sorted(
        p.relative_to(repo_dir).as_posix()
        for p in (repo_dir / "tests").rglob("test_*.py")
    )
    proc = subprocess.run(
        [python_exe, "-m", "pytest", "--collect-only", "-q"],
        cwd=repo_dir,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    node_ids: list[str] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if "::" in line and line.startswith("tests/"):
            node_ids.append(line)
    return test_files, node_ids


def build_repo_profile(
    repo_dir: Path,
    python_exe: str,
    tag_name: str = DEFAULT_TAG,
) -> RepoProfile:
    """Analyze the checked-out repository and return a grounded RepoProfile."""
    commit_hash = resolve_commit_hash(repo_dir, "HEAD")
    modules = analyze_python_ast(repo_dir)
    test_files, node_ids = collect_existing_tests(repo_dir, python_exe)
    return RepoProfile(
        repo_name="pallets/click",
        repo_url="https://github.com/pallets/click",
        language="Python",
        test_runner="pytest",
        license_name="BSD-3-Clause",
        base_commit=commit_hash,
        tag_name=tag_name,
        repo_path=str(repo_dir),
        modules=modules,
        existing_test_files=test_files,
        collected_pass_tests=node_ids,
    )
