"""
Statistics collection and aggregation for cafeteria simulation.

Collects detailed metrics per replication and aggregates across multiple runs.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional
import numpy as np
import pandas as pd
from app.entities import Customer, RouteType


@dataclass
class SystemSnapshot:
    """Snapshot of system state at a point in time."""

    time: float
    num_in_system: int
    hot_service_queue_length: int = 0
    cold_service_queue_length: int = 0
    cashier_queue_lengths: List[int] = field(default_factory=list)
    total_queue_length: int = 0


@dataclass
class ReplicationStats:
    """
    Complete statistics for a single simulation replication.

    Contains all metrics collected during one simulation run.
    """

    replication_id: int
    simulation_length: float
    warmup_time: float

    # Customer-level data
    completed_customers: List[Customer] = field(default_factory=list)

    # System-level metrics
    max_in_system: int = 0
    average_in_system: float = 0.0

    # Queue metrics (aggregated across all queues)
    max_total_queue_length: int = 0
    time_average_total_queue_length: float = 0.0

    # Per-queue metrics
    queue_max_lengths: Dict[str, int] = field(default_factory=dict)
    queue_time_averages: Dict[str, float] = field(default_factory=dict)
    queue_average_waits: Dict[str, float] = field(default_factory=dict)
    queue_max_waits: Dict[str, float] = field(default_factory=dict)

    # Per-route metrics
    route_counts: Dict[str, int] = field(default_factory=dict)
    route_avg_wait: Dict[str, float] = field(default_factory=dict)
    route_max_wait: Dict[str, float] = field(default_factory=dict)
    route_wait_std: Dict[str, float] = field(default_factory=dict)
    route_wait_percentiles: Dict[str, Dict[str, float]] = field(default_factory=dict)

    # Server utilization
    server_utilization: Dict[str, float] = field(default_factory=dict)

    # Time series for visualization
    system_snapshots: List[SystemSnapshot] = field(default_factory=list)

    def compute_statistics(self):
        """Compute all derived statistics from collected data."""
        self._compute_route_statistics()
        self._compute_global_statistics()

    def _compute_route_statistics(self):
        """Compute per-route waiting time statistics."""
        routes_data = {"A": [], "B": [], "C": []}

        # Collect waiting times by route
        for customer in self.completed_customers:
            route_key = customer.route.route_type.value
            total_wait = customer.get_total_waiting_time()
            routes_data[route_key].append(total_wait)

        # Compute statistics for each route
        percentiles = [10, 25, 50, 75, 90, 99]

        for route_key, wait_times in routes_data.items():
            self.route_counts[route_key] = len(wait_times)

            if len(wait_times) > 0:
                self.route_avg_wait[route_key] = np.mean(wait_times)
                self.route_max_wait[route_key] = np.max(wait_times)
                self.route_wait_std[route_key] = np.std(wait_times)

                self.route_wait_percentiles[route_key] = {
                    f"p{p}": np.percentile(wait_times, p) for p in percentiles
                }
            else:
                self.route_avg_wait[route_key] = 0.0
                self.route_max_wait[route_key] = 0.0
                self.route_wait_std[route_key] = 0.0
                self.route_wait_percentiles[route_key] = {
                    f"p{p}": 0.0 for p in percentiles
                }

    def _compute_global_statistics(self):
        """Compute global waiting time statistics."""
        all_waits = [c.get_total_waiting_time() for c in self.completed_customers]

        if all_waits:
            self.global_avg_wait = np.mean(all_waits)
            self.global_max_wait = np.max(all_waits)
            self.global_wait_std = np.std(all_waits)
        else:
            self.global_avg_wait = 0.0
            self.global_max_wait = 0.0
            self.global_wait_std = 0.0


class StatsCollector:
    """
    Collects statistics during a single simulation replication.

    Tracks customers, queue states, and system states throughout the simulation.
    """

    def __init__(
        self,
        replication_id: int,
        simulation_length: float,
        warmup_time: float = 0.0,
    ):
        """
        Initialize statistics collector.

        Args:
            replication_id: Unique identifier for this replication
            simulation_length: Total simulation time
            warmup_time: Warmup period (stats collected only after this)
        """
        self.replication_id = replication_id
        self.num_cachiers = 0
        self.simulation_length = simulation_length
        self.warmup_time = warmup_time
        self.stats = ReplicationStats(
            replication_id=replication_id,
            simulation_length=simulation_length,
            warmup_time=warmup_time,
        )

        # Track customers in system for time-average calculation
        self._num_in_system = 0
        self._area_in_system = 0.0
        self._last_change_time = 0.0

        self._collecting = False  # Only collect after warmup

    def start_collecting(self):
        """Begin statistics collection (after warmup)."""
        self._collecting = True

    def add_completed_customer(self, customer: Customer):
        """
        Record a customer who has completed their journey.

        Args:
            customer: Completed customer
        """
        if self._collecting and customer.is_complete():
            self.stats.completed_customers.append(customer)

    def update_system_count(self, current_time: float, change: int):
        """
        Update the number of customers in system.

        Args:
            current_time: Current simulation time
            change: Change in count (+1 for arrival, -1 for departure)
        """
        if self._collecting:
            # Update area under curve
            time_delta = current_time - self._last_change_time
            self._area_in_system += self._num_in_system * time_delta

        self._num_in_system += change
        self._last_change_time = current_time

        if self._collecting and self._num_in_system > self.stats.max_in_system:
            self.stats.max_in_system = self._num_in_system

    def take_system_snapshot(self, current_time: float, queue_lengths: Dict[str, int]):
        """
        Record current system state.

        Args:
            current_time: Current simulation time
            queue_lengths: Dictionary mapping queue names to lengths
        """
        if not self._collecting:
            return

        snapshot = SystemSnapshot(
            time=current_time,
            num_in_system=self._num_in_system,
            hot_service_queue_length=queue_lengths.get("hot_service", 0),
            cold_service_queue_length=queue_lengths.get("cold_service", 0),
            cashier_queue_lengths=[
                queue_lengths.get(f"cashier_{i}", 0)
                for i in range(1, self.num_cachiers + 1)
            ],
            total_queue_length=sum(queue_lengths.values()),
        )
        self.stats.system_snapshots.append(snapshot)

    def finalize(
        self, queue_monitor, servers: Dict[str, any], simulation_end_time: float
    ):
        """
        Finalize statistics collection and compute derived metrics.

        Args:
            queue_monitor: QueueMonitor object with all queue stats
            servers: Dictionary of server objects
            simulation_end_time: Actual end time of simulation
        """
        # Finalize time-average in-system calculation
        effective_time = simulation_end_time - self.warmup_time
        if effective_time > 0:
            time_delta = simulation_end_time - self._last_change_time
            total_area = self._area_in_system + self._num_in_system * time_delta
            self.stats.average_in_system = total_area / effective_time

        # Collect queue statistics
        for queue_name, queue in queue_monitor.queues.items():
            self.stats.queue_max_lengths[queue_name] = queue.stats.max_length
            self.stats.queue_time_averages[queue_name] = (
                queue.stats.get_time_average_length(simulation_end_time)
            )
            self.stats.queue_average_waits[queue_name] = (
                queue.stats.get_average_waiting_time()
            )
            self.stats.queue_max_waits[queue_name] = queue.stats.get_max_waiting_time()

        # Aggregate queue metrics
        self.stats.max_total_queue_length = max(
            self.stats.queue_max_lengths.values(), default=0
        )
        self.stats.time_average_total_queue_length = sum(
            self.stats.queue_time_averages.values()
        )

        # Server utilization
        for name, server in servers.items():
            self.stats.server_utilization[name] = server.get_utilization(
                simulation_end_time
            )

        # Compute route and global statistics
        self.stats.compute_statistics()


class AggregatedStats:
    """
    Aggregates statistics across multiple simulation replications.

    Computes means, standard deviations, and confidence intervals.
    """

    def __init__(self, replications: List[ReplicationStats]):
        """
        Initialize with list of replication statistics.

        Args:
            replications: List of ReplicationStats objects
        """
        self.replications = replications
        self.num_replications = len(replications)
        self.results: Dict = {}

        if self.num_replications > 0:
            self._aggregate()

    def _aggregate(self):
        """Compute aggregated statistics across replications."""
        # System metrics
        self._aggregate_metric("max_in_system")
        self._aggregate_metric("average_in_system")
        self._aggregate_metric("max_total_queue_length")
        self._aggregate_metric("time_average_total_queue_length")

        # Global waiting times
        self._aggregate_metric("global_avg_wait")
        self._aggregate_metric("global_max_wait")

        # Per-route metrics
        for route in ["A", "B", "C"]:
            self._aggregate_route_metric(route, "route_avg_wait")
            self._aggregate_route_metric(route, "route_max_wait")
            self._aggregate_route_metric(route, "route_counts")

        # Per-queue metrics
        if self.replications[0].queue_max_lengths:
            for queue_name in self.replications[0].queue_max_lengths.keys():
                self._aggregate_queue_metric(queue_name, "queue_max_lengths")
                self._aggregate_queue_metric(queue_name, "queue_time_averages")
                self._aggregate_queue_metric(queue_name, "queue_average_waits")
                self._aggregate_queue_metric(queue_name, "queue_max_waits")

        # Server utilization
        if self.replications[0].server_utilization:
            for server_name in self.replications[0].server_utilization.keys():
                self._aggregate_server_metric(server_name, "server_utilization")

    def _aggregate_metric(self, metric_name: str):
        """Aggregate a simple metric across replications."""
        values = [getattr(rep, metric_name, 0.0) for rep in self.replications]
        self.results[metric_name] = {
            "mean": np.mean(values),
            "std": np.std(values, ddof=1) if len(values) > 1 else 0.0,
            "min": np.min(values),
            "max": np.max(values),
            "values": values,
        }

    def _aggregate_route_metric(self, route: str, dict_name: str):
        """Aggregate a per-route metric."""
        key = f"{dict_name}_{route}"
        values = [getattr(rep, dict_name).get(route, 0.0) for rep in self.replications]
        self.results[key] = {
            "mean": np.mean(values),
            "std": np.std(values, ddof=1) if len(values) > 1 else 0.0,
            "min": np.min(values),
            "max": np.max(values),
            "values": values,
        }

    def _aggregate_queue_metric(self, queue_name: str, dict_name: str):
        """Aggregate a per-queue metric."""
        key = f"{dict_name}_{queue_name}"
        values = [
            getattr(rep, dict_name).get(queue_name, 0.0) for rep in self.replications
        ]
        self.results[key] = {
            "mean": np.mean(values),
            "std": np.std(values, ddof=1) if len(values) > 1 else 0.0,
            "min": np.min(values),
            "max": np.max(values),
            "values": values,
        }

    def _aggregate_server_metric(self, server_name: str, dict_name: str):
        """Aggregate a per-server metric."""
        key = f"{dict_name}_{server_name}"
        values = [
            getattr(rep, dict_name).get(server_name, 0.0) for rep in self.replications
        ]
        self.results[key] = {
            "mean": np.mean(values),
            "std": np.std(values, ddof=1) if len(values) > 1 else 0.0,
            "min": np.min(values),
            "max": np.max(values),
            "values": values,
        }

    def to_dataframe(self) -> pd.DataFrame:
        """Convert aggregated results to pandas DataFrame."""
        rows = []
        for key, data in self.results.items():
            rows.append(
                {
                    "Metric": key,
                    "Mean": data["mean"],
                    "Std": data["std"],
                    "Min": data["min"],
                    "Max": data["max"],
                }
            )
        return pd.DataFrame(rows)

    def get_confidence_interval(
        self, metric_name: str, confidence: float = 0.95
    ) -> tuple:
        """
        Calculate confidence interval for a metric.

        Args:
            metric_name: Name of metric
            confidence: Confidence level (default 0.95)

        Returns:
            (lower_bound, upper_bound) tuple
        """
        if metric_name not in self.results:
            return (0.0, 0.0)

        data = self.results[metric_name]
        mean = data["mean"]
        std = data["std"]
        n = self.num_replications

        if n <= 1:
            return (mean, mean)

        # Use t-distribution for small samples
        from scipy import stats

        t_value = stats.t.ppf((1 + confidence) / 2, n - 1)
        margin = t_value * std / np.sqrt(n)

        return (mean - margin, mean + margin)
