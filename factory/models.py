"""Core data models for the Automated Coding Task Factory."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ModuleSummary:
    """AST summary of a single Python source file."""

    rel_path: str
    classes: dict[str, list[str]] = field(default_factory=dict)
    functions: list[str] = field(default_factory=list)
    line_count: int = 0


@dataclass
class RepoProfile:
    """Grounded repository profile extracted from a real git commit."""

    repo_name: str
    repo_url: str
    language: str
    test_runner: str
    license_name: str
    base_commit: str
    tag_name: str
    repo_path: str
    modules: dict[str, ModuleSummary] = field(default_factory=dict)
    existing_test_files: list[str] = field(default_factory=list)
    collected_pass_tests: list[str] = field(default_factory=list)


@dataclass
class FileEdit:
    """Exact deterministic source transformation anchored to target text."""

    rel_path: str
    anchor: str
    replacement: str
    description: str


@dataclass
class MutationSpec:
    """Deliberately flawed implementation variant for mutation testing."""

    mutation_id: str
    description: str
    edits: list[FileEdit]


@dataclass
class FeatureBlueprint:
    """Specification for a single distinct feature-development task."""

    task_id: str
    title: str
    subsystem: str
    variation_axis: str
    difficulty: str
    target_files: list[str]
    tags: list[str]
    instruction_md: str
    edits: list[FileEdit]
    test_filename: str
    test_code: str
    fail_to_pass_tests: list[str]
    regression_test_files: list[str]
    mutations: list[MutationSpec] = field(default_factory=list)


@dataclass
class ValidationReport:
    """Validation metrics for nop, oracle, mutation, and harbor lint checks."""

    task_id: str
    base_commit: str
    lint_passed: bool
    lint_findings: list[str]
    nop_reward: float
    nop_regression_passed: int
    nop_regression_failed: int
    nop_feature_passed: int
    nop_feature_failed: int
    oracle_reward: float
    oracle_regression_passed: int
    oracle_regression_failed: int
    oracle_feature_passed: int
    oracle_feature_failed: int
    mutation_results: list[dict[str, Any]] = field(default_factory=list)
    duration_sec: float = 0.0
