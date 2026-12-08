"""Deprecated old name of `assetkit`, kept for one release and removed the release after (docs/assetkit.md).

`import hdkit`, `import hdkit.x.y` and `from hdkit.x import y` give the very module objects of `assetkit` (not copies),
and `python -m hdkit.<package>` runs that package's `assetkit` __main__. Each first import warns (DeprecationWarning).
"""
import importlib
import importlib.abc
import importlib.util
import sys
import warnings

import assetkit

OLD, NEW = "hdkit", "assetkit"


class _Alias(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """hdkit.x.y -> the module assetkit.x.y itself; hdkit.x.__main__ -> assetkit's file, so `python -m` runs it."""

    def find_spec(self, name, path=None, target=None):
        if not name.startswith(OLD + "."):
            return None
        new = NEW + name[len(OLD):]
        if name.endswith(".__main__"):
            spec = importlib.util.find_spec(new)
            return spec and importlib.util.spec_from_file_location(name, spec.origin)
        mod = importlib.import_module(new)
        spec = importlib.util.spec_from_loader(name, self, is_package=hasattr(mod, "__path__"))
        if spec.submodule_search_locations is not None:
            spec.submodule_search_locations = list(mod.__path__)
        spec.loader_state = mod
        return spec

    def create_module(self, spec):
        return spec.loader_state

    def exec_module(self, module):
        pass


warnings.warn("the package hdkit is deprecated, use assetkit (hdkit is removed the release after the rename)",
              DeprecationWarning, stacklevel=2)
if not any(isinstance(f, _Alias) for f in sys.meta_path):
    sys.meta_path.insert(0, _Alias())
sys.modules[OLD] = assetkit
