"""Frozen design and numerical contract; provenance is checked before each run."""
from dataclasses import asdict, dataclass
from pathlib import Path

from network_design.localisation_validation import sha256_of

ROOT = Path(__file__).resolve().parents[2]
PREDECLARATION = ROOT / "docs/STAGE1_PREDECLARATION.md"


@dataclass(frozen=True)
class SolverToleranceProfile:
    """Named numerical contract for one class of hydraulic solve."""
    tolerance: float
    root_tolerance: float


@dataclass(frozen=True)
class StudyConfig:
    predeclaration_sha256: str = "b4ce5b62caeec3d533a26bc8e4242400bc2d3c8f8ae6acce9d9c646c606ac88d"
    sensor_ids: tuple[str, ...] = (
        "PN0019", "PN0048", "PN0082", "PN0097", "PN0332", "PN0340",
        "PN0466", "PN0520", "PN0626", "PN0654", "PN0666", "PN0743",
    )
    candidate_ids: tuple[str, ...] = (
        "PN0399", "PN0048", "PN0609", "PN0192", "PN0520", "PN0466", "PN0344", "PN0019", "PN0061",
    )
    states: tuple[int, ...] = (195, 34, 114)
    magnitudes: tuple[float, ...] = (0.01, 0.05, 0.10, 0.20)
    retained_magnitudes: tuple[float, ...] = (0.05, 0.10, 0.20)
    noise_mm: tuple[float, ...] = (0.0, 0.05, 0.1, 0.2, 0.5, 1.0)
    retained_noise_mm: float = 0.1
    replicates: int = 3
    study_seed: int = 20260814
    linear_tie_seed: int = 20260815
    packed_seed: int = 20260907
    operational: SolverToleranceProfile = SolverToleranceProfile(tolerance=1e-6, root_tolerance=1e-12)
    verification: SolverToleranceProfile = SolverToleranceProfile(tolerance=1e-8, root_tolerance=1e-14)
    epsilon: float = 1e-5
    finite_difference_method: str = "forward"
    nonlinear_tie_tolerance: float = 1e-9
    max_magnitude_fraction: float = 0.30
    linear_noise_sd: float = 1e-4
    precision_factor: float = 1000.0
    e1_magnitude_error: float = 1e-6
    sensor_cosine_margin: float = 1e-6
    continuity_rtol: float = 1e-12
    equivalence_head_atol: float = 1e-9
    equivalence_margin: float = 0.05
    bootstrap_resamples: int = 10000
    confidence_level: float = 0.95
    toy_candidates: tuple[int, ...] = (1, 2, 3, 4)
    toy_magnitudes: tuple[float, ...] = (0.05, 0.10, 0.20)

    def as_dict(self):
        return asdict(self)

    def solver_profile(self, name: str) -> SolverToleranceProfile:
        try:
            return {"operational": self.operational, "verification": self.verification}[name]
        except KeyError as error:
            raise ValueError(f"unknown solver tolerance profile: {name}") from error


CONFIG = StudyConfig()


def verify_predeclaration(path=PREDECLARATION):
    from representation_study.gates import require
    actual = sha256_of(Path(path))
    require(actual == CONFIG.predeclaration_sha256, "predeclaration", expected=CONFIG.predeclaration_sha256, actual=actual)
    return actual
