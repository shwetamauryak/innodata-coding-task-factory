#!/bin/bash
set -euo pipefail

cd /app

git apply - <<'__HARBOR_ORACLE_PATCH_EOF__'
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..aafce58 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -58,6 +58,23 @@ V = t.TypeVar("V")
 # Reserved storage name of the automatic help option. No user parameter is
 # expected to claim it.
 _HELP_OPTION_STORAGE_NAME = "_click_default_help"
+_HELP_JSON_OPTION_STORAGE_NAME = "_click_default_help_json"
+
+
+def _json_safe_value(value: t.Any) -> t.Any:
+    if value is UNSET or value is None:
+        return None
+    if isinstance(value, enum.Enum):
+        return _json_safe_value(value.value)
+    if callable(value):
+        return "<dynamic>"
+    if isinstance(value, (bool, int, float, str)):
+        return value
+    if isinstance(value, (list, tuple)):
+        return [_json_safe_value(item) for item in value]
+    if isinstance(value, dict):
+        return {str(k): _json_safe_value(v) for k, v in value.items()}
+    return str(value)
 
 
 def _complete_visible_commands(
@@ -1029,6 +1046,8 @@ class Command:
     short_help: str | None
     add_help_option: bool
     _help_option: Option | None
+    help_json_option: bool
+    _help_json_option: Option | None
     no_args_is_help: bool
     hidden: bool
     deprecated: bool | str
@@ -1047,6 +1066,7 @@ class Command:
         no_args_is_help: bool = False,
         hidden: bool = False,
         deprecated: bool | str = False,
+        help_json_option: bool = False,
     ) -> None:
         #: the name the command thinks it has.  Upon registering a command
         #: on a :class:`Group` the group will default the command name
@@ -1073,6 +1093,8 @@ class Command:
         self.short_help = short_help
         self.add_help_option = add_help_option
         self._help_option = None
+        self.help_json_option = help_json_option
+        self._help_json_option = None
         self.no_args_is_help = no_args_is_help
         self.hidden = hidden
         self.deprecated = deprecated
@@ -1088,6 +1110,63 @@ class Command:
             "deprecated": self.deprecated,
         }
 
+    def to_help_dict(
+        self, ctx: Context, include_hidden: bool = False
+    ) -> dict[str, t.Any]:
+        """Return a JSON-serializable schema describing this command and its params."""
+        serialized_params: list[dict[str, t.Any]] = []
+        for param in self.get_params(ctx):
+            if param.name in {
+                _HELP_OPTION_STORAGE_NAME,
+                _HELP_JSON_OPTION_STORAGE_NAME,
+            }:
+                continue
+            is_hidden = getattr(param, "hidden", False)
+            if is_hidden and not include_hidden:
+                continue
+            raw_default = (
+                param._resolve_lazy_default(param.default)
+                if isinstance(param, Option)
+                else param.default
+            )
+            envvar = param.envvar
+            if isinstance(envvar, (list, tuple)):
+                envvar_val: str | list[str] | None = [str(e) for e in envvar]
+            elif envvar is not None:
+                envvar_val = str(envvar)
+            else:
+                envvar_val = None
+
+            serialized_params.append(
+                {
+                    "name": param.name,
+                    "param_type": param.param_type_name,
+                    "opts": list(param.opts),
+                    "secondary_opts": list(param.secondary_opts),
+                    "type": _json_safe_value(param.type.to_info_dict()),
+                    "required": param.required,
+                    "default": _json_safe_value(raw_default),
+                    "multiple": param.multiple,
+                    "nargs": param.nargs,
+                    "is_flag": getattr(param, "is_flag", False),
+                    "envvar": envvar_val,
+                    "help": param.help,
+                    "hidden": is_hidden,
+                    "deprecated": param.deprecated,
+                }
+            )
+
+        return {
+            "schema_version": "1.0",
+            "name": self.name,
+            "command_path": ctx.command_path,
+            "help": self.help,
+            "epilog": self.epilog,
+            "deprecated": self.deprecated,
+            "hidden": self.hidden,
+            "params": serialized_params,
+        }
+
     def __repr__(self) -> str:
         return f"<{self.__class__.__name__} {self.name}>"
 
@@ -1100,8 +1179,39 @@ class Command:
         self.format_usage(ctx, formatter)
         return formatter.getvalue().rstrip("\n")
 
+    def get_help_json_option(self, ctx: Context) -> Option | None:
+        """Return the eager ``--help-json`` option when ``help_json_option`` is enabled."""
+        if not self.help_json_option:
+            return None
+        for param in self.params:
+            if "--help-json" in (*param.opts, *param.secondary_opts):
+                return None
+        if self._help_json_option is None:
+            import json
+            from .decorators import option
+
+            def _show_help_json(ctx: Context, param: Parameter, value: bool) -> None:
+                if value and not ctx.resilient_parsing:
+                    echo(json.dumps(ctx.command.to_help_dict(ctx), indent=2), color=ctx.color)
+                    ctx.exit()
+
+            option(
+                "--help-json",
+                _HELP_JSON_OPTION_STORAGE_NAME,
+                is_flag=True,
+                expose_value=False,
+                is_eager=True,
+                help=_("Show machine-readable JSON help schema and exit."),
+                callback=_show_help_json,
+            )(self)
+            self._help_json_option = self.params.pop()  # type: ignore[assignment]
+        return self._help_json_option
+
     def get_params(self, ctx: Context) -> list[Parameter]:
         params = self.params
+        help_json_opt = self.get_help_json_option(ctx)
+        if help_json_opt is not None:
+            params = [*params, help_json_opt]
         help_option = self.get_help_option(ctx)
 
         if help_option is not None:
@@ -1800,6 +1910,23 @@ class Group(Command):
         info_dict.update(commands=commands, chain=self.chain)
         return info_dict
 
+    def to_help_dict(
+        self, ctx: Context, include_hidden: bool = False
+    ) -> dict[str, t.Any]:
+        help_dict = super().to_help_dict(ctx, include_hidden=include_hidden)
+        commands: dict[str, t.Any] = {}
+        for name in self.list_commands(ctx):
+            command = self.get_command(ctx, name)
+            if command is None:
+                continue
+            if command.hidden and not include_hidden:
+                continue
+            sub_ctx = ctx._make_sub_context(command)
+            with sub_ctx.scope(cleanup=False):
+                commands[name] = command.to_help_dict(sub_ctx, include_hidden=include_hidden)
+        help_dict.update(chain=self.chain, commands=commands)
+        return help_dict
+
     def add_command(self, cmd: Command, name: str | None = None) -> None:
         """Registers another :class:`Command` with this group.  If the name
         is not provided, the name of the command is used.
__HARBOR_ORACLE_PATCH_EOF__
