#!/bin/bash
set -euo pipefail

cd /app

git apply - <<'__HARBOR_ORACLE_PATCH_EOF__'
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..e0efc8e 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1393,10 +1393,56 @@ class Command:
                 ).format(args=" ".join(map(str, args)))
             )
 
+        if not ctx.resilient_parsing:
+            self._validate_option_constraints(ctx)
+
         ctx.args = args
         ctx._opt_prefixes.update(parser._opt_prefixes)
         return args
 
+    def _validate_option_constraints(self, ctx: Context) -> None:
+        active_sources = {ParameterSource.COMMANDLINE, ParameterSource.ENVIRONMENT}
+        params_by_name = {
+            param.name: param for param in self.get_params(ctx) if param.name
+        }
+
+        for param in self.get_params(ctx):
+            if not isinstance(param, Option) or not param.name:
+                continue
+            if not param.conflicts_with and not param.requires:
+                continue
+            if ctx.get_parameter_source(param.name) not in active_sources:
+                continue
+
+            hint = param.get_error_hint(ctx)
+            for target in param.conflicts_with:
+                if ctx.get_parameter_source(target) in active_sources:
+                    target_param = params_by_name.get(target)
+                    target_hint = (
+                        target_param.get_error_hint(ctx)
+                        if target_param is not None
+                        else repr(target)
+                    )
+                    raise UsageError(
+                        _("{opt} is mutually exclusive with {other}.").format(
+                            opt=hint, other=target_hint
+                        ),
+                        ctx=ctx,
+                    )
+
+            for req in param.requires:
+                if ctx.get_parameter_source(req) not in active_sources:
+                    req_param = params_by_name.get(req)
+                    req_hint = (
+                        req_param.get_error_hint(ctx)
+                        if req_param is not None
+                        else repr(req)
+                    )
+                    raise UsageError(
+                        _("{opt} requires {other}.").format(opt=hint, other=req_hint),
+                        ctx=ctx,
+                    )
+
     def invoke(self, ctx: Context) -> t.Any:
         """Given a context, this invokes the attached callback (if it exists)
         in the right way.
@@ -2979,6 +3025,8 @@ class Option(Parameter):
     show_default: bool | str | None
     show_choices: bool
     show_envvar: bool
+    conflicts_with: tuple[str, ...]
+    requires: tuple[str, ...]
 
     def __init__(
         self,
@@ -2999,6 +3047,8 @@ class Option(Parameter):
         show_choices: bool = True,
         show_envvar: bool = False,
         deprecated: bool | str = False,
+        conflicts_with: cabc.Sequence[str] | None = None,
+        requires: cabc.Sequence[str] | None = None,
         **attrs: t.Any,
     ) -> None:
         super().__init__(
@@ -3053,6 +3103,8 @@ class Option(Parameter):
         self.show_default = show_default
         self.show_choices = show_choices
         self.show_envvar = show_envvar
+        self.conflicts_with = tuple(conflicts_with) if conflicts_with else ()
+        self.requires = tuple(requires) if requires else ()
 
         # Phase 5: validate. Raises on illegal kwarg combinations.
         self._validate(prompt, deprecated)
@@ -3196,6 +3248,20 @@ class Option(Parameter):
                 raise TypeError("'count' is not valid with 'multiple'.")
             if self.is_flag:
                 raise TypeError("'count' is not valid with 'is_flag'.")
+        if self.name:
+            if self.name in self.conflicts_with:
+                raise ValueError(
+                    f"Option {self.name!r} cannot conflict with itself."
+                )
+            if self.name in self.requires:
+                raise ValueError(
+                    f"Option {self.name!r} cannot require itself."
+                )
+        overlap = set(self.conflicts_with) & set(self.requires)
+        if overlap:
+            raise ValueError(
+                f"Option {self.name!r} cannot both conflict with and require {sorted(overlap)}."
+            )
 
     def to_info_dict(self) -> dict[str, t.Any]:
         """
@@ -3411,6 +3477,16 @@ class Option(Parameter):
             extra_items.append(_("default: {default}").format(default=extra["default"]))
         if "range" in extra:
             extra_items.append(extra["range"])
+        if "conflicts_with" in extra:
+            extra_items.append(
+                _("conflicts with: {opts}").format(
+                    opts=", ".join(extra["conflicts_with"])
+                )
+            )
+        if "requires" in extra:
+            extra_items.append(
+                _("requires: {opts}").format(opts=", ".join(extra["requires"]))
+            )
         if "required" in extra:
             extra_items.append(_(extra["required"]))
 
@@ -3498,6 +3574,19 @@ class Option(Parameter):
             if range_str:
                 extra["range"] = range_str
 
+        if self.conflicts_with or self.requires:
+            by_name = {p.name: p for p in ctx.command.get_params(ctx) if p.name}
+            if self.conflicts_with:
+                extra["conflicts_with"] = tuple(
+                    by_name[n].opts[0] if n in by_name and by_name[n].opts else n
+                    for n in self.conflicts_with
+                )
+            if self.requires:
+                extra["requires"] = tuple(
+                    by_name[n].opts[0] if n in by_name and by_name[n].opts else n
+                    for n in self.requires
+                )
+
         if self.required:
             extra["required"] = "required"
 
diff --git a/src/click/types.py b/src/click/types.py
index b6e98a9..be1ee7c 100644
--- a/src/click/types.py
+++ b/src/click/types.py
@@ -1435,3 +1435,5 @@ class OptionHelpExtra(t.TypedDict, total=False):
     default: str
     range: str
     required: str
+    conflicts_with: tuple[str, ...]
+    requires: tuple[str, ...]
__HARBOR_ORACLE_PATCH_EOF__
