"""Make `import src.*` resolve to the FHIRTableSaw submodule (fhir_tablesaw/src).

A repo-root `src` symlink -> fhir_tablesaw/src covers unix. This bootstrap also
puts fhir_tablesaw/ on sys.path so `import src.utils.inlaw` works even where the
symlink is unavailable (e.g. Windows), and so pytest collection works from root.
"""
import os, sys
_ROOT = os.path.dirname(os.path.abspath(__file__))
# repo root resolves `src.*` (via the src -> fhir_tablesaw/src symlink);
# fhir_tablesaw/src resolves the submodule's internal `fhir_tablesaw_3tier.*` / `utils.*` imports.
for _p in (_ROOT, os.path.join(_ROOT, "fhir_tablesaw", "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
