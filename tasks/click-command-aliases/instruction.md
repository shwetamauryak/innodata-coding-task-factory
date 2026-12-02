# Feature Request: First-Class Subcommand Aliases on `Group`

## Overview
Add built-in support for subcommand aliases on `click.Command` and `click.Group` so users can register short or alternative command names (e.g., `rm` / `del` for `delete`) with collision checking, transparent resolution, and clean help formatting.

## Functional Requirements
1. **`Command.aliases` Attribute**:
   - Accept `aliases: Sequence[str] | None = None` on `click.Command.__init__`.
   - Store deduplicated aliases as `self.aliases: tuple[str, ...]` preserving declaration order.

2. **Registration & Collision Detection (`Group.add_command` & `Group.__init__`)**:
   - Initialize `self._aliases: dict[str, str] = {}` (alias -> canonical command name) and `self._command_aliases: dict[str, tuple[str, ...]] = {}` (canonical command name -> tuple of aliases) on `click.Group`.
   - Extend `Group.add_command(self, cmd: Command, name: str | None = None, aliases: Sequence[str] | None = None) -> None` to combine `cmd.aliases` with any `aliases` argument (deduplicated, preserving order).
   - Register aliases for commands passed via `Group(commands=...)` as well.
   - Collision rules:
     - Raise `ValueError` if an alias equals the command's own canonical `name`.
     - Raise `ValueError` if an alias conflicts with an existing registered command name (other than itself) or another command's alias.
     - Raise `ValueError` if a newly added command's canonical `name` collides with an already-registered alias of another command.
   - When re-registering/replacing the same canonical command name, clean up any stale aliases previously attached to that canonical name first.

3. **Resolution & Execution (`Group.get_command` & `Group.resolve_command`)**:
   - `Group.get_command(ctx, cmd_name)` must look up `self.commands` first, then resolve `self._aliases.get(cmd_name)` to return the target `Command`.
   - `Group.resolve_command(ctx, args)` must return the **canonical** command name (`self._aliases.get(cmd_name, cmd_name)`) as the first tuple element so `ctx.invoked_subcommand`, `ctx.info_name`, and `default_map` lookups behave consistently regardless of which alias was invoked.
   - `Group.list_commands(ctx)` must continue returning only canonical command names (no duplicate entries for aliases).

4. **Help Formatting (`Group.format_commands`)**:
   - When a subcommand has aliases registered in `self._command_aliases`, render them next to the canonical name in the help table: e.g. `delete (rm, del)`.
   - Ensure column alignment (`limit` width calculation) accounts for the formatted label length.

## Constraints
- Existing `Group`, `Command`, chained group, and help formatting tests must continue to pass.
