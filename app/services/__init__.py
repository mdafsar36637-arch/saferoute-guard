from importlib import import_module, util
import importlib
import sys
from pathlib import Path

_modules = [
    "gemini_service",
    "ai_analysis_engine",
    "predictive_service",
    "report_service",
    "route_engine",
    "safety_engine",
    "notification_service",
    "guardian_service",
]

_project_root = Path(__file__).resolve().parents[2]
_saferoute_dir = _project_root / "saferoute-streamlit"

for _m in _modules:
    _mod = None
    # 1) Prefer explicit app.services.<name> if present in project
    try:
        _mod = import_module(f"{__name__}.{_m}")
    except Exception:
        pass
    # 2) Try top-level app.<name>
    if _mod is None:
        try:
            _mod = import_module(f"app.{_m}")
        except Exception:
            _mod = None
    # 3) Fallback: load from saferoute-streamlit/<name>.py by path
    if _mod is None and _saferoute_dir.exists():
        candidate = _saferoute_dir / f"{_m}.py"
        if candidate.exists():
            spec = util.spec_from_file_location(f"{__name__}.{_m}", str(candidate))
            m = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = m
            spec.loader.exec_module(m)
            _mod = m
    if _mod is not None:
        setattr(sys.modules[__name__], _m, _mod)
        sys.modules[f"{__name__}.{_m}"] = _mod

__all__ = _modules
