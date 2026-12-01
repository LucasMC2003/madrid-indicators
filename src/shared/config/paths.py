from pathlib import Path

# Central results root
RESULTS_ROOT = Path("results")


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


# Zona Sur standard locations

def zona_sur_visualization_dir() -> Path:
    return ensure_dir(RESULTS_ROOT / "zona_sur_visualization_results")


def zona_sur_indicator_evaluation_dir() -> Path:
    return ensure_dir(RESULTS_ROOT / "zona_sur_indicator_evaluation_results")


def zona_sur_unified_dir() -> Path:
    return ensure_dir(RESULTS_ROOT / "zona_sur")


# Municipality-specific directories (keeps legacy folder names under results/)

def municipality_dir(name: str) -> Path:
    return ensure_dir(RESULTS_ROOT / name)


# Alcobendas (legacy folder name: results_Alcobendas)
def alcobendas_dir() -> Path:
    # Prefer legacy-named folder to match existing copies
    return ensure_dir(RESULTS_ROOT / "results_Alcobendas")


def alcobendas_visualizations_dir() -> Path:
    return ensure_dir(alcobendas_dir() / "visualizations")


# Helper to resolve legacy paths gracefully

def resolve_first_existing(*candidates: Path) -> Path:
    for c in candidates:
        if c.exists():
            return c
    # If none exists, return the first candidate's parent ensured
    if candidates:
        p = candidates[0]
        if p.suffix:
            # file path, ensure directory exists
            ensure_dir(p.parent)
            return p
        else:
            return ensure_dir(p)
    return RESULTS_ROOT


# Other municipalities

def alcorcon_dir() -> Path:
    # Legacy folder name uses accent: results_Alcorcón
    return ensure_dir(RESULTS_ROOT / "results_Alcorcón")


def carabana_dir() -> Path:
    return ensure_dir(RESULTS_ROOT / "results_Carabaña")


def fuenlabrada_dir() -> Path:
    return ensure_dir(RESULTS_ROOT / "results_Fuenlabrada")


def leganes_dir() -> Path:
    # Legacy folder for Leganés used separate naming: leganes_results
    return ensure_dir(RESULTS_ROOT / "leganes_results")
