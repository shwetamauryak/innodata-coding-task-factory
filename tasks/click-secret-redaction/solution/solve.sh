#!/bin/bash
set -euo pipefail

cd /app

git apply - <<'__HARBOR_ORACLE_PATCH_EOF__'
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..31f7fdb 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -99,6 +99,23 @@ def _check_nested_chain(
     raise RuntimeError(message)
 
 
+def _redact_secret_message(message: str, raw_value: t.Any) -> str:
+    """Replace occurrences of raw secret tokens in an error message with '***'."""
+    tokens: list[str] = []
+    if isinstance(raw_value, (list, tuple)):
+        tokens.extend(str(item) for item in raw_value if item not in (None, UNSET))
+    elif raw_value not in (None, UNSET):
+        tokens.append(str(raw_value))
+
+    redacted = message
+    for tok in sorted(set(tokens), key=len, reverse=True):
+        if not tok:
+            continue
+        redacted = redacted.replace(repr(tok), "'***'")
+        redacted = redacted.replace(tok, "***")
+    return redacted
+
+
 def _echo_aborted() -> None:
     """Write the final abort message to standard error."""
     echo(_("Aborted!"), file=sys.stderr)
@@ -510,6 +527,7 @@ class Context:
         self._close_callbacks = []
         self._depth = 0
         self._parameter_source = {}
+        self._secret_raw_values: dict[str, t.Any] = {}
         # Tracks whether the option that currently owns each parameter slot in
         # :attr:`params` had its ``default`` set explicitly by the user. Used to
         # tie-break feature-switch groups where multiple options share a parameter name
@@ -529,6 +547,28 @@ class Context:
         )
         return self._protected_args
 
+    def get_redacted_params(self) -> dict[str, t.Any]:
+        """Return a copy of :attr:`params` with ``secret=True`` values masked."""
+        redacted = dict(self.params)
+        secret_names = {
+            param.name
+            for param in self.command.get_params(self)
+            if param.name and getattr(param, "secret", False)
+        }
+        for name in secret_names:
+            if name not in redacted:
+                continue
+            val = redacted[name]
+            if val is None or val is UNSET:
+                redacted[name] = None
+            elif isinstance(val, tuple):
+                redacted[name] = tuple("***" for _ in val)
+            elif isinstance(val, list):
+                redacted[name] = ["***" for _ in val]
+            else:
+                redacted[name] = "***"
+        return redacted
+
     def to_info_dict(self) -> dict[str, t.Any]:
         """Gather information that could be useful for a tool generating
         user-facing documentation. This traverses the entire CLI
@@ -2352,6 +2392,7 @@ class Parameter(ABC):
         | None = None,
         deprecated: bool | str = False,
         help: str | None = None,
+        secret: bool = False,
     ) -> None:
         self.name, self.opts, self.secondary_opts = self._parse_decls(
             param_decls or (), expose_value
@@ -2382,6 +2423,7 @@ class Parameter(ABC):
         self.envvar = envvar
         self._custom_shell_complete = shell_complete
         self.deprecated = deprecated
+        self.secret = secret
 
         if help:
             help = inspect.cleandoc(help)
@@ -2806,9 +2848,18 @@ class Parameter(ABC):
                 )
                 echo(style(message, fg="red"), err=True)
 
+            if self.secret and self.name and value not in (None, UNSET):
+                ctx._secret_raw_values[self.name] = value
+
             # Process the value through the parameter's type.
             try:
                 value = self.process_value(ctx, value)
+            except BadParameter as exc:
+                if not ctx.resilient_parsing:
+                    if self.secret and not isinstance(exc, MissingParameter):
+                        exc.message = _redact_secret_message(exc.message, value)
+                    raise
+                value = UNSET
             except Exception:
                 if not ctx.resilient_parsing:
                     raise
@@ -3486,7 +3537,7 @@ class Option(Parameter):
                 default_string = str(default_value)
 
             if default_string:
-                extra["default"] = default_string
+                extra["default"] = "***" if self.secret else default_string
 
         if (
             isinstance(self.type, types._NumberRangeBase)
diff --git a/src/click/exceptions.py b/src/click/exceptions.py
index 6272c38..1d2cf3a 100644
--- a/src/click/exceptions.py
+++ b/src/click/exceptions.py
@@ -144,15 +144,29 @@ class BadParameter(UsageError):
         self.param_hint = param_hint
 
     def format_message(self) -> str:
+        message = self.message
+        if (
+            self.param is not None
+            and getattr(self.param, "secret", False)
+            and not isinstance(self, MissingParameter)
+            and self.ctx is not None
+            and self.param.name
+        ):
+            raw_vals = getattr(self.ctx, "_secret_raw_values", {})
+            if self.param.name in raw_vals:
+                from .core import _redact_secret_message
+
+                message = _redact_secret_message(message, raw_vals[self.param.name])
+
         if self.param_hint is not None:
             param_hint = self.param_hint
         elif self.param is not None:
             param_hint = self.param.get_error_hint(self.ctx)
         else:
-            return _("Invalid value: {message}").format(message=self.message)
+            return _("Invalid value: {message}").format(message=message)
 
         return _("Invalid value for {param_hint}: {message}").format(
-            param_hint=_join_param_hints(param_hint), message=self.message
+            param_hint=_join_param_hints(param_hint), message=message
         )
__HARBOR_ORACLE_PATCH_EOF__
