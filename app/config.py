"""
Configuration module for cafeteria simulation.

Defines default parameters and configuration dataclasses used throughout the simulation.
All time units are in seconds.
"""

from dataclasses import dataclass, field
from typing import Tuple, List


@dataclass
class SimulationConfig:
    """
    Configuration for a single simulation run.

    Attributes:
        simulation_length: Total simulation time in seconds (default 5400 = 90 minutes)
        warmup_time: Warmup period before statistics collection begins (seconds)
        mean_interarrival: Mean time between group arrivals (seconds)
        group_size_probs: Probabilities for group sizes [1, 2, 3, 4]
        route_probs: Probabilities for routes [A, B, C]
        hot_service_processes: Number of processes for hot service point
        cold_service_processes: Number of processes for cold service point
        hot_service_range: (min, max) service time for hot service point (seconds)
        cold_service_range: (min, max) service time for cold service point (seconds)
        drink_service_range: (min, max) service time for drink station (seconds)
        cashier_base_overhead: Fixed overhead for cashier service (seconds)
        cashier_hot_range: (min, max) added time if customer visited hot (seconds)
        cashier_cold_range: (min, max) added time if customer visited cold (seconds)
        cashier_drink_only_range: (min, max) added time for drink-only customers (seconds)
        num_cashiers: Number of cashier servers (default 2)
        master_seed: Random seed for reproducibility
    """

    simulation_length: float = 5400.0  # 90 minutes
    warmup_time: float = 0.0  # No warmup by default
    mean_interarrival: float = 30.0
    group_size_probs: List[float] = field(default_factory=lambda: [0.5, 0.3, 0.1, 0.1])
    route_probs: List[float] = field(default_factory=lambda: [0.5, 0.4, 0.1])
    hot_service_processes: int = 1
    cold_service_processes: int = 1
    hot_service_range: Tuple[float, float] = (50.0, 120.0)
    cold_service_range: Tuple[float, float] = (60.0, 180.0)
    drink_service_range: Tuple[float, float] = (5.0, 20.0)
    cashier_base_overhead: float = 0.0
    cashier_hot_range: Tuple[float, float] = (20.0, 40.0)
    cashier_cold_range: Tuple[float, float] = (5.0, 15.0)
    cashier_drink_only_range: Tuple[float, float] = (5.0, 10.0)
    num_cashiers: int = 2
    master_seed: int = 42

    def __post_init__(self):
        """Validate configuration parameters."""
        assert len(self.group_size_probs) == 4, "Must have 4 group size probabilities"
        assert (
            abs(sum(self.group_size_probs) - 1.0) < 1e-6
        ), "Group size probs must sum to 1"
        assert len(self.route_probs) == 3, "Must have 3 route probabilities"
        assert abs(sum(self.route_probs) - 1.0) < 1e-6, "Route probs must sum to 1"
        assert self.num_cashiers >= 1, "Must have at least 1 cashier"
        assert self.simulation_length > 0, "Simulation length must be positive"
        assert self.warmup_time >= 0, "Warmup time cannot be negative"
        assert (
            self.hot_service_processes > 0
        ), "Hot service processes should be positive"
        assert (
            self.cold_service_processes > 0
        ), "Cold service processes should be positive"


@dataclass
class ExperimentConfig:
    """
    Configuration for a batch experiment consisting of N replications.

    Attributes:
        label: Human-readable experiment name
        sim_config: Simulation configuration to use
        num_replications: Number of independent simulation runs
        description: Optional detailed description
    """

    label: str
    sim_config: SimulationConfig
    num_replications: int = 100
    description: str = ""

    def __post_init__(self):
        """Validate experiment configuration."""
        assert self.num_replications >= 1, "Must have at least 1 replication"


DEFAULT_CONFIG = SimulationConfig()
