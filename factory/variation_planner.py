"""Variation planner ensuring 5 orthogonal, non-trivial feature tasks."""

from __future__ import annotations

from .models import FeatureBlueprint, RepoProfile


REQUIRED_VARIATION_COUNT = 5


def verify_task_variation(
    blueprints: list[FeatureBlueprint],
    repo_profile: RepoProfile,
) -> dict[str, object]:
    """Validate that generated blueprints represent genuine behavioral variation."""
    if len(blueprints) != REQUIRED_VARIATION_COUNT:
        raise ValueError(
            f"Expected {REQUIRED_VARIATION_COUNT} distinct tasks, got {len(blueprints)}."
        )

    subsystems = [bp.subsystem for bp in blueprints]
    axes = [bp.variation_axis for bp in blueprints]
    task_ids = [bp.task_id for bp in blueprints]

    if len(set(task_ids)) != len(task_ids):
        raise ValueError("Duplicate task_id detected across generated tasks.")
    if len(set(subsystems)) != len(subsystems):
        raise ValueError("Tasks must span distinct repository subsystems.")
    if len(set(axes)) != len(axes):
        raise ValueError("Tasks must cover distinct behavioral variation axes.")

    for bp in blueprints:
        for rel_path in bp.target_files:
            if rel_path not in repo_profile.modules:
                raise ValueError(
                    f"Task {bp.task_id} references unknown module {rel_path!r}."
                )
        if not bp.mutations:
            raise ValueError(f"Task {bp.task_id} must define mutation test cases.")

    return {
        "task_count": len(blueprints),
        "unique_subsystems": len(set(subsystems)),
        "unique_variation_axes": len(set(axes)),
        "subsystems": subsystems,
        "variation_axes": axes,
    }
