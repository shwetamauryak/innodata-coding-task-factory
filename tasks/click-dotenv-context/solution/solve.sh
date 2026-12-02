#!/bin/bash
set -euo pipefail

cd /app

git apply - <<'__HARBOR_ORACLE_PATCH_EOF__'
diff --git a/src/click/__init__.py b/src/click/__init__.py
index a34ab02..4e63aa4 100644
--- a/src/click/__init__.py
+++ b/src/click/__init__.py
@@ -70,7 +70,9 @@ from .types import UUID as UUID
 from .utils import echo as echo
 from .utils import format_filename as format_filename
 from .utils import get_app_dir as get_app_dir
+from .utils import load_dotenv as load_dotenv
 from .utils import open_file as open_file
+from .utils import parse_dotenv as parse_dotenv
 
 
 def __getattr__(name: str) -> object:
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..c8e395f 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -360,6 +360,8 @@ class Context:
         token_normalize_func: t.Callable[[str], str] | None = None,
         color: bool | None = None,
         show_default: bool | None = None,
+        env_file: str | os.PathLike[str] | cabc.Sequence[str | os.PathLike[str]] | None = None,
+        env_file_strict: bool = False,
     ) -> None:
         #: the parent context or `None` if none exists.
         self.parent = parent
@@ -516,6 +518,21 @@ class Context:
         # and both fall back to their default value.
         self._param_default_explicit = {}
         self._exit_stack = ExitStack()
+        self.env_file = env_file
+        self.env_file_strict = env_file_strict
+        self._env_file_vars: dict[str, str] = (
+            dict(parent._env_file_vars) if parent is not None else {}
+        )
+        if env_file is not None:
+            from .utils import load_dotenv
+
+            paths = (
+                [env_file]
+                if isinstance(env_file, (str, os.PathLike))
+                else list(env_file)
+            )
+            for p in paths:
+                self._env_file_vars.update(load_dotenv(p, strict=env_file_strict))
 
     @property
     def protected_args(self) -> list[str]:
@@ -776,6 +793,16 @@ class Context:
             and self.default_map[name] is not UNSET
         )
 
+    def get_envvar(self, name: str) -> str | None:
+        """Resolve an environment variable from ``os.environ`` then ``_env_file_vars``."""
+        rv = os.environ.get(name)
+        if rv:
+            return rv
+        rv = self._env_file_vars.get(name)
+        if rv:
+            return rv
+        return None
+
     @t.overload
     def lookup_default(
         self, name: str, call: t.Literal[True] = True
@@ -2728,13 +2755,13 @@ class Parameter(ABC):
             return None
 
         if isinstance(self.envvar, str):
-            rv = os.environ.get(self.envvar)
+            rv = ctx.get_envvar(self.envvar)
 
             if rv:
                 return rv
         else:
             for envvar in self.envvar:
-                rv = os.environ.get(envvar)
+                rv = ctx.get_envvar(envvar)
 
                 # Return the first non-empty value of the list of environment variables.
                 if rv:
@@ -3569,7 +3596,7 @@ class Option(Parameter):
 
         if self.allow_from_autoenv and ctx.auto_envvar_prefix is not None and self.name:
             envvar = f"{ctx.auto_envvar_prefix}_{self.name.upper()}"
-            rv = os.environ.get(envvar)
+            rv = ctx.get_envvar(envvar)
 
             if rv:
                 return rv
diff --git a/src/click/utils.py b/src/click/utils.py
index 617ff5e..c9a7363 100644
--- a/src/click/utils.py
+++ b/src/click/utils.py
@@ -654,6 +654,58 @@ def _expand_args(
     return out
 
 
+def parse_dotenv(text: str) -> dict[str, str]:
+    """Parse ``.env`` text into a key/value dictionary without mutating ``os.environ``."""
+    parsed: dict[str, str] = {}
+    for raw_line in text.splitlines():
+        line = raw_line.strip()
+        if not line or line.startswith("#"):
+            continue
+        if line.startswith("export "):
+            line = line[len("export "):].lstrip()
+        if "=" not in line:
+            continue
+        key, raw_val = line.split("=", 1)
+        key = key.strip()
+        if not key:
+            continue
+        val = raw_val.strip()
+        if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
+            inner = val[1:-1]
+            inner = (
+                inner.replace("\\n", "\n")
+                .replace("\\t", "\t")
+                .replace('\\"', '"')
+                .replace("\\\\", "\\")
+            )
+            val = inner
+        elif len(val) >= 2 and val[0] == "'" and val[-1] == "'":
+            val = val[1:-1]
+        else:
+            for idx, ch in enumerate(val):
+                if ch == "#" and idx > 0 and val[idx - 1].isspace():
+                    val = val[:idx].rstrip()
+                    break
+        parsed[key] = val
+    return parsed
+
+
+def load_dotenv(
+    path: str | os.PathLike[str], *, strict: bool = False
+) -> dict[str, str]:
+    """Read and parse a ``.env`` file into a dictionary."""
+    from .exceptions import FileError
+
+    fs_path = os.fspath(path)
+    try:
+        with open(fs_path, encoding="utf-8") as f:
+            return parse_dotenv(f.read())
+    except OSError as exc:
+        if strict:
+            raise FileError(fs_path, hint=exc.strerror or str(exc)) from exc
+        return {}
+
+
 def __getattr__(name: str) -> object:
     import warnings
__HARBOR_ORACLE_PATCH_EOF__
