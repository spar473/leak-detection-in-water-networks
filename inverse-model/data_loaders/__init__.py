"""
Data loaders for inverse modeling scenarios.

Loads:
- Sensitivity matrices (A)
- Synthetic scenarios (demands + leaks)
- Train/val/test splits
"""

import numpy as np
import json
from pathlib import Path
from typing import Dict, Tuple, Optional, List
import sys
import pandas as pd


class ScenarioLoader:
    """
    Load scenario data (demands, leaks) from CSV files.
    
    Expected CSV format:
        [demand_0, ..., demand_n, leak_0, ..., leak_n]
    """
    
    def __init__(self, data_dir: Path, network_name: str):
        """
        Initialize loader.
        
        Args:
            data_dir: Path to data directory (e.g., data/synthetic/graph10/)
            network_name: Network identifier (e.g., "graph10")
        """
        self.data_dir = Path(data_dir)
        self.network_name = network_name
    
    def load_train_val_test(self) -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
        """
        Load train/val/test splits.
        
        Returns:
            {
                'train': (demands, leaks),
                'val': (demands, leaks),
                'test': (demands, leaks)
            }
        """
        splits = {}
        
        for split in ['train', 'val', 'test']:
            csv_path = self.data_dir / f"{split}.csv"
            if not csv_path.exists():
                raise FileNotFoundError(f"Missing {csv_path}")

            demands, leaks = self._load_demands_and_leaks(csv_path)
            
            splits[split] = (demands, leaks)
        
        return splits
    
    def load_single_split(self, split: str = 'train') -> Tuple[np.ndarray, np.ndarray]:
        """
        Load a single split.
        
        Args:
            split: 'train', 'val', or 'test'
        
        Returns:
            (demands, leaks) both shape (num_scenarios, num_nodes)
        """
        csv_path = self.data_dir / f"{split}.csv"
        if not csv_path.exists():
            raise FileNotFoundError(f"Missing {csv_path}")

        return self._load_demands_and_leaks(csv_path)

    @staticmethod
    def _extract_index(col_name: str) -> int:
        """Extract numeric suffix from columns like demand_3 or leak_12."""
        try:
            return int(col_name.split('_')[-1])
        except (ValueError, IndexError):
            return -1

    def _load_demands_and_leaks(self, csv_path: Path) -> Tuple[np.ndarray, np.ndarray]:
        """
        Load demand/leak arrays from scenario CSV.

        Supports both:
        - Basic format: [demand_*, leak_*]
        - Extended format: [demand_*, leak_*, head_*, head_noisy_*]
        """
        df = pd.read_csv(csv_path)

        demand_cols = sorted(
            [c for c in df.columns if c.startswith('demand_')],
            key=self._extract_index,
        )
        leak_cols = sorted(
            [c for c in df.columns if c.startswith('leak_')],
            key=self._extract_index,
        )

        if demand_cols and leak_cols:
            demands = df[demand_cols].to_numpy(dtype=float)
            leaks = df[leak_cols].to_numpy(dtype=float)
            return demands, leaks

        # Fallback for legacy no-header/compact datasets
        data = np.genfromtxt(csv_path, delimiter=',', skip_header=1)
        if data.ndim == 1:
            data = data.reshape(1, -1)

        n = data.shape[1] // 2
        demands = data[:, :n]
        leaks = data[:, n: 2 * n]
        return demands, leaks


class SensitivityMatrixBuilder:
    """
    Build or load sensitivity matrices (Jacobian A).
    
    Uses forward model to compute A = ∂h/∂leak via finite difference.
    """
    
    def __init__(self, network_path: Path):
        """
        Initialize builder.
        
        Args:
            network_path: Path to network JSON file
        """
        self.network_path = Path(network_path)
        
        # Add forward model to path if not present
        forward_model_path = Path('/Users/kevinnn.park/Documents/P4P/forward-model-refined')
        if str(forward_model_path) not in sys.path:
            sys.path.insert(0, str(forward_model_path))
    
    def compute_A(
        self,
        sensor_nodes: List[int],
        demands: np.ndarray,
        epsilon: float = 1e-4,
    ) -> np.ndarray:
        """
        Compute sensitivity matrix A.
        
        Args:
            sensor_nodes: List of node indices with sensors
            demands: Nominal demands, shape (num_nodes,)
            epsilon: Perturbation size for finite-difference
        
        Returns:
            A matrix, shape (num_sensors, num_nodes)
        """
        from core.network import WaterNetwork
        from core.solver import HydraulicSolver
        from core.sensitivity import SensitivityAnalyzer
        
        # Load network
        network = WaterNetwork.from_json(str(self.network_path))
        
        # Solver
        solver = HydraulicSolver(network, tolerance=1e-3, relax=0.4)
        
        # Analyzer
        analyzer = SensitivityAnalyzer(solver, epsilon=epsilon)
        
        # Compute A
        result = analyzer.compute_A(demands, sensor_nodes)
        
        return result['A']
    
    def load_A_from_cache(self, cache_path: Path) -> np.ndarray:
        """
        Load A matrix from cached numpy file.
        
        Args:
            cache_path: Path to .npy file
        
        Returns:
            A matrix
        """
        return np.load(cache_path)
    
    def save_A_to_cache(self, A: np.ndarray, cache_path: Path):
        """
        Save A matrix to cache.
        
        Args:
            A: Sensitivity matrix
            cache_path: Path to save .npy file
        """
        np.save(cache_path, A)


class DataManager:
    """
    Unified data manager for inverse problems.
    
    Provides:
    - Loading scenarios
    - Building/loading A matrices
    - Creating train/val/test generators
    - Handling data splits
    """
    
    def __init__(
        self,
        network_path: Path,
        scenario_dir: Path,
        sensor_nodes: List[int],
        cache_A: bool = True,
    ):
        """
        Initialize data manager.
        
        Args:
            network_path: Path to network JSON
            scenario_dir: Path to scenario CSV directory
            sensor_nodes: List of sensor locations (node indices)
            cache_A: Cache computed A matrices
        """
        self.network_path = Path(network_path)
        self.scenario_dir = Path(scenario_dir)
        self.sensor_nodes = sensor_nodes
        self.cache_A = cache_A
        
        # Lazy-loaded
        self._A = None
        self._scenarios = None
    
    @property
    def A(self) -> np.ndarray:
        """Lazily load/compute A matrix."""
        if self._A is None:
            self._load_or_compute_A()
        return self._A
    
    def _load_or_compute_A(self):
        """Load or compute sensitivity matrix."""
        # Try to load from cache first
        cache_path = self.scenario_dir / "A_matrix.npy"
        if cache_path.exists():
            print(f"Loading A from cache: {cache_path}")
            self._A = np.load(cache_path)
        else:
            # Compute from forward model
            print(f"Computing A matrix from network: {self.network_path}")
            
            # Load demands (nominal)
            demands, _ = self.load_scenarios('train')
            nominal_demands = demands[0]  # Use first scenario
            
            builder = SensitivityMatrixBuilder(self.network_path)
            self._A = builder.compute_A(
                sensor_nodes=self.sensor_nodes,
                demands=nominal_demands,
                epsilon=1e-4,
            )
            
            # Cache if requested
            if self.cache_A:
                np.save(cache_path, self._A)
                print(f"Cached A to: {cache_path}")
    
    def load_scenarios(self, split: str = 'train') -> Tuple[np.ndarray, np.ndarray]:
        """
        Load scenarios (demands, leaks).
        
        Args:
            split: 'train', 'val', or 'test'
        
        Returns:
            (demands, leaks) both shape (num_scenarios, num_nodes)
        """
        loader = ScenarioLoader(self.scenario_dir, self.scenario_dir.name)
        return loader.load_single_split(split)
    
    def get_measurements(
        self,
        split: str = 'train',
        noise_level: float = 0.0,
        seed: Optional[int] = None,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Get measurements y = A @ leak + noise for given split.
        
        Args:
            split: 'train', 'val', 'test'
            noise_level: Gaussian noise std as fraction of signal
            seed: Random seed for reproducibility
        
        Returns:
            (y_measurements, x_true) where:
                y: shape (num_scenarios, num_sensors)
                x_true: shape (num_scenarios, num_nodes)
        """
        _, leaks = self.load_scenarios(split)
        num_scenarios = leaks.shape[0]
        
        # Compute clean measurements
        y_clean = leaks @ self.A.T  # (num_scenarios, num_sensors)
        
        # Add noise if requested
        if noise_level > 0 and seed is not None:
            rng = np.random.RandomState(seed)
            noise = rng.normal(0, noise_level * np.abs(y_clean), y_clean.shape)
            y = y_clean + noise
        else:
            y = y_clean
        
        return y, leaks
