"""
Batch experiment runner for cafeteria simulation.

Manages execution of multiple simulation replications and aggregates results.
Supports optional parallel execution using multiprocessing.
"""

from typing import Optional, Callable, List
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing as mp
from app.config import ExperimentConfig
from app.stats import ReplicationStats, AggregatedStats
from app.main import run_single_replication


class ExperimentRunner:
    """
    Manages execution of simulation experiments with multiple replications.

    Supports both sequential and parallel execution modes.
    """

    def __init__(self, experiment_config: ExperimentConfig):
        """
        Initialize experiment runner.

        Args:
            experiment_config: Experiment configuration including number of replications
        """
        self.config = experiment_config
        self.replications: List[ReplicationStats] = []
        self.aggregated_stats: Optional[AggregatedStats] = None
        self._cancel_requested = False

    def run(
        self,
        parallel: bool = False,
        max_workers: Optional[int] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> AggregatedStats:
        """
        Execute all replications of the experiment.

        Args:
            parallel: If True, use multiprocessing for parallel execution
            max_workers: Maximum number of worker processes (None = CPU count)
            progress_callback: Optional callback function(completed, total) for progress updates

        Returns:
            AggregatedStats object with results across all replications
        """
        self._cancel_requested = False
        self.replications = []

        if parallel:
            results = self._run_parallel(max_workers, progress_callback)
        else:
            results = self._run_sequential(progress_callback)

        self.replications = results
        self.aggregated_stats = AggregatedStats(results)

        return self.aggregated_stats

    def _run_sequential(
        self, progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> List[ReplicationStats]:
        """
        Run replications sequentially (single process).

        Args:
            progress_callback: Optional progress callback

        Returns:
            List of ReplicationStats from all replications
        """
        results = []
        total = self.config.num_replications

        for rep_id in range(total):
            if self._cancel_requested:
                break

            stats = run_single_replication(self.config.sim_config, rep_id)
            results.append(stats)

            if progress_callback:
                progress_callback(rep_id + 1, total)

        return results

    def _run_parallel(
        self,
        max_workers: Optional[int] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> List[ReplicationStats]:
        """
        Run replications in parallel using multiprocessing.

        Each worker process gets a deterministic seed based on replication ID.

        Args:
            max_workers: Maximum number of worker processes
            progress_callback: Optional progress callback

        Returns:
            List of ReplicationStats from all replications
        """
        if max_workers is None:
            max_workers = mp.cpu_count()

        results = []
        total = self.config.num_replications
        completed = 0

        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            # Submit all replications
            futures = {
                executor.submit(
                    run_single_replication, self.config.sim_config, rep_id
                ): rep_id
                for rep_id in range(total)
            }

            # Collect results as they complete
            for future in as_completed(futures):
                if self._cancel_requested:
                    # Cancel remaining futures
                    for f in futures:
                        f.cancel()
                    break

                rep_id = futures[future]
                try:
                    stats = future.result()
                    results.append(stats)
                    completed += 1

                    if progress_callback:
                        progress_callback(completed, total)

                except Exception as exc:
                    print(f"Replication {rep_id} generated an exception: {exc}")

        # Sort results by replication ID to maintain order
        results.sort(key=lambda x: x.replication_id)

        return results

    def cancel(self):
        """Request cancellation of the experiment run."""
        self._cancel_requested = True

    def get_results(self) -> Optional[AggregatedStats]:
        """
        Get aggregated results from the experiment.

        Returns:
            AggregatedStats object or None if experiment hasn't run
        """
        return self.aggregated_stats


class ExperimentBatch:
    """
    Manages multiple experiments with different configurations.

    Allows comparison across different parameter settings.
    """

    def __init__(self):
        """Initialize experiment batch."""
        self.experiments: List[ExperimentConfig] = []
        self.results: dict[str, AggregatedStats] = {}

    def add_experiment(self, experiment_config: ExperimentConfig):
        """
        Add an experiment to the batch.

        Args:
            experiment_config: Experiment configuration
        """
        self.experiments.append(experiment_config)

    def run_all(
        self,
        parallel: bool = False,
        max_workers: Optional[int] = None,
        progress_callback: Optional[Callable[[str, int, int], None]] = None,
    ) -> dict[str, AggregatedStats]:
        """
        Run all experiments in the batch.

        Args:
            parallel: Use parallel execution for replications
            max_workers: Maximum worker processes per experiment
            progress_callback: Callback(experiment_label, completed, total)

        Returns:
            Dictionary mapping experiment labels to their AggregatedStats
        """
        self.results = {}

        for exp_config in self.experiments:
            print(f"\nRunning experiment: {exp_config.label}")

            def exp_progress(completed, total):
                if progress_callback:
                    progress_callback(exp_config.label, completed, total)

            runner = ExperimentRunner(exp_config)
            aggregated = runner.run(parallel, max_workers, exp_progress)

            self.results[exp_config.label] = aggregated
            print(f"Completed experiment: {exp_config.label}")

        return self.results

    def get_results(self) -> dict[str, AggregatedStats]:
        """
        Get results from all experiments.

        Returns:
            Dictionary of experiment results
        """
        return self.results

    def compare_experiments(self, metric_name: str) -> dict[str, dict]:
        """
        Compare a specific metric across all experiments.

        Args:
            metric_name: Name of metric to compare

        Returns:
            Dictionary mapping experiment labels to metric statistics
        """
        comparison = {}

        for label, stats in self.results.items():
            if metric_name in stats.results:
                comparison[label] = stats.results[metric_name]

        return comparison


def create_example_experiment(label: str = "Default") -> ExperimentConfig:
    """
    Create an example experiment configuration with default parameters.

    Args:
        label: Experiment label

    Returns:
        ExperimentConfig object
    """
    from config import SimulationConfig

    sim_config = SimulationConfig(
        simulation_length=5400.0,  # 90 minutes
        warmup_time=0.0,
        mean_interarrival=30.0,
        master_seed=42,
    )

    return ExperimentConfig(
        label=label,
        sim_config=sim_config,
        num_replications=100,
        description="Default cafeteria configuration",
    )


def create_comparison_experiments() -> List[ExperimentConfig]:
    """
    Create a set of experiments for comparing different scenarios.

    Returns:
        List of ExperimentConfig objects
    """
    from config import SimulationConfig

    experiments = []

    # Baseline
    experiments.append(
        ExperimentConfig(
            label="Baseline",
            sim_config=SimulationConfig(mean_interarrival=30.0, num_cashiers=2),
            num_replications=100,
            description="Standard configuration with 2 cashiers",
        )
    )

    # Heavy traffic
    experiments.append(
        ExperimentConfig(
            label="Heavy_Traffic",
            sim_config=SimulationConfig(
                mean_interarrival=15.0,
                group_size_probs=[0.3, 0.3, 0.2, 0.2],
                num_cashiers=2,
            ),
            num_replications=100,
            description="Heavy traffic: faster arrivals, larger groups",
        )
    )

    # Additional cashier
    experiments.append(
        ExperimentConfig(
            label="Three_Cashiers",
            sim_config=SimulationConfig(mean_interarrival=30.0, num_cashiers=3),
            num_replications=30,
            description="Baseline with 3 cashiers",
        )
    )

    # Light traffic
    experiments.append(
        ExperimentConfig(
            label="Light_Traffic",
            sim_config=SimulationConfig(
                mean_interarrival=60.0,
                group_size_probs=[0.7, 0.2, 0.05, 0.05],
                num_cashiers=2,
            ),
            num_replications=30,
            description="Light traffic: slower arrivals, smaller groups",
        )
    )

    return experiments
