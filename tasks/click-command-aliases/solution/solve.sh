#!/bin/bash
set -euo pipefail

cd /app

git apply - <<'__HARBOR_ORACLE_PATCH_EOF__'
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..f9b363d 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1032,6 +1032,7 @@ class Command:
     no_args_is_help: bool
     hidden: bool
     deprecated: bool | str
+    aliases: tuple[str, ...]
 
     def __init__(
         self,
@@ -1047,6 +1048,7 @@ class Command:
         no_args_is_help: bool = False,
         hidden: bool = False,
         deprecated: bool | str = False,
+        aliases: cabc.Sequence[str] | None = None,
     ) -> None:
         #: the name the command thinks it has.  Upon registering a command
         #: on a :class:`Group` the group will default the command name
@@ -1076,6 +1078,7 @@ class Command:
         self.no_args_is_help = no_args_is_help
         self.hidden = hidden
         self.deprecated = deprecated
+        self.aliases = tuple(dict.fromkeys(aliases)) if aliases else ()
 
     def to_info_dict(self, ctx: Context) -> dict[str, t.Any]:
         return {
@@ -1748,7 +1751,11 @@ class Group(Command):
             commands = {c.name: c for c in commands if c.name is not None}
 
         #: The registered subcommands by their exported names.
-        self.commands = commands
+        self.commands = {}
+        self._aliases: dict[str, str] = {}
+        self._command_aliases: dict[str, tuple[str, ...]] = {}
+        for cmd_name, cmd_obj in commands.items():
+            self.add_command(cmd_obj, name=cmd_name)
 
         if no_args_is_help is None:
             no_args_is_help = not invoke_without_command
@@ -1800,7 +1807,12 @@ class Group(Command):
         info_dict.update(commands=commands, chain=self.chain)
         return info_dict
 
-    def add_command(self, cmd: Command, name: str | None = None) -> None:
+    def add_command(
+        self,
+        cmd: Command,
+        name: str | None = None,
+        aliases: cabc.Sequence[str] | None = None,
+    ) -> None:
         """Registers another :class:`Command` with this group.  If the name
         is not provided, the name of the command is used.
         """
@@ -1808,7 +1820,40 @@ class Group(Command):
         if name is None:
             raise TypeError("Command has no name.")
         _check_nested_chain(self, name, cmd, register=True)
+
+        existing_alias_owner = self._aliases.get(name)
+        if existing_alias_owner is not None and existing_alias_owner != name:
+            raise ValueError(
+                f"Command name {name!r} conflicts with an alias for {existing_alias_owner!r}."
+            )
+
+        effective_aliases = tuple(
+            dict.fromkeys([*getattr(cmd, "aliases", ()), *(aliases or ())])
+        )
+        for alias in effective_aliases:
+            if alias == name:
+                raise ValueError(
+                    f"Alias {alias!r} cannot match canonical command name {name!r}."
+                )
+            if alias in self.commands:
+                raise ValueError(
+                    f"Alias {alias!r} conflicts with existing command {alias!r}."
+                )
+            owner = self._aliases.get(alias)
+            if owner is not None and owner != name:
+                raise ValueError(
+                    f"Alias {alias!r} is already registered for command {owner!r}."
+                )
+
+        # Remove stale aliases if replacing an existing command of the same name.
+        for old_alias in self._command_aliases.pop(name, ()):
+            self._aliases.pop(old_alias, None)
+
         self.commands[name] = cmd
+        if effective_aliases:
+            self._command_aliases[name] = effective_aliases
+            for alias in effective_aliases:
+                self._aliases[alias] = name
 
     @t.overload
     def command(self, __func: t.Callable[..., t.Any]) -> Command: ...
@@ -1960,7 +2005,12 @@ class Group(Command):
         """Given a context and a command name, this returns a :class:`Command`
         object if it exists or returns ``None``.
         """
-        return self.commands.get(cmd_name)
+        cmd = self.commands.get(cmd_name)
+        if cmd is None:
+            canonical = self._aliases.get(cmd_name)
+            if canonical is not None:
+                cmd = self.commands.get(canonical)
+        return cmd
 
     def list_commands(self, ctx: Context) -> list[str]:
         """Returns a list of subcommand names in the order they should appear."""
@@ -1988,16 +2038,18 @@ class Group(Command):
             if cmd.hidden:
                 continue
 
-            commands.append((subcommand, cmd))
+            aliases = self._command_aliases.get(subcommand, ())
+            label = f"{subcommand} ({', '.join(aliases)})" if aliases else subcommand
+            commands.append((label, cmd))
 
         # allow for 3 times the default spacing
         if len(commands):
             limit = formatter.width - 6 - max(len(cmd[0]) for cmd in commands)
 
             rows = []
-            for subcommand, cmd in commands:
+            for label, cmd in commands:
                 help = cmd.get_short_help_str(limit)
-                rows.append((subcommand, help))
+                rows.append((label, help))
 
             if rows:
                 with formatter.section(_("Commands")):
@@ -2108,8 +2160,10 @@ class Group(Command):
         if cmd is None and not ctx.resilient_parsing:
             if _split_opt(cmd_name)[0]:
                 self.parse_args(ctx, args)
-            raise NoSuchCommand(cmd_name, possibilities=self.commands, ctx=ctx)
-        return cmd_name if cmd else None, cmd, args[1:]
+            possibilities = [*self.commands, *self._aliases]
+            raise NoSuchCommand(cmd_name, possibilities=possibilities, ctx=ctx)
+        canonical_name = self._aliases.get(cmd_name, cmd_name) if cmd else None
+        return canonical_name, cmd, args[1:]
 
     def shell_complete(self, ctx: Context, incomplete: str) -> list[CompletionItem]:
         """Return a list of completions for the incomplete value. Looks
__HARBOR_ORACLE_PATCH_EOF__
