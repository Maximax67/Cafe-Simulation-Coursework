"""
University Cafeteria Discrete-Event Simulation Package

A comprehensive simulation system for modeling cafeteria operations
with queueing, routing, and resource management.

Modules:
    config: Configuration and parameter management
    engine: Discrete-event simulation engine
    entities: Customer, Group, and Route data structures
    servers: Service point implementations
    queues: Queue management and monitoring
    stats: Statistics collection and aggregation
    experiments: Batch experiment runner
    viz: Visualization and plotting
    io_utils: I/O and file operations
    main: Main simulation orchestration
    gui: Tkinter GUI application
"""

from app.config import SimulationConfig, ExperimentConfig
from app.entities import Customer, Group, Route, RouteType
from app.engine import SimulationEngine, EventType, Event
from app.main import CafeteriaSimulation, run_single_replication
from app.experiments import ExperimentRunner, ExperimentBatch
from app.stats import AggregatedStats, ReplicationStats
from app.viz import SimulationVisualizer

__all__ = [
    "SimulationConfig",
    "ExperimentConfig",
    "Customer",
    "Group",
    "Route",
    "RouteType",
    "SimulationEngine",
    "EventType",
    "Event",
    "CafeteriaSimulation",
    "run_single_replication",
    "ExperimentRunner",
    "ExperimentBatch",
    "AggregatedStats",
    "ReplicationStats",
    "SimulationVisualizer",
]
