"""
Input/Output utilities for cafeteria simulation.

Handles saving/loading configurations and exporting results to various formats.
"""

import json
import os
from typing import Dict, Optional
from datetime import datetime
import pandas as pd
from app.config import SimulationConfig, ExperimentConfig
from app.stats import AggregatedStats


def save_config_to_json(config: ExperimentConfig, filepath: str):
    """
    Save experiment configuration to JSON file.

    Args:
        config: ExperimentConfig object
        filepath: Output file path
    """
    data = {
        "label": config.label,
        "description": config.description,
        "num_replications": config.num_replications,
        "simulation": {
            "simulation_length": config.sim_config.simulation_length,
            "warmup_time": config.sim_config.warmup_time,
            "mean_interarrival": config.sim_config.mean_interarrival,
            "group_size_probs": config.sim_config.group_size_probs,
            "route_probs": config.sim_config.route_probs,
            "hot_service_processes": config.sim_config.hot_service_processes,
            "cold_service_processes": config.sim_config.cold_service_processes,
            "hot_service_range": list(config.sim_config.hot_service_range),
            "cold_service_range": list(config.sim_config.cold_service_range),
            "drink_service_range": list(config.sim_config.drink_service_range),
            "cashier_base_overhead": config.sim_config.cashier_base_overhead,
            "cashier_hot_range": list(config.sim_config.cashier_hot_range),
            "cashier_cold_range": list(config.sim_config.cashier_cold_range),
            "cashier_drink_only_range": list(
                config.sim_config.cashier_drink_only_range
            ),
            "num_cashiers": config.sim_config.num_cashiers,
            "master_seed": config.sim_config.master_seed,
        },
    }

    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

    print(f"Configuration saved to: {filepath}")


def load_config_from_json(filepath: str) -> ExperimentConfig:
    """
    Load experiment configuration from JSON file.

    Args:
        filepath: Input file path

    Returns:
        ExperimentConfig object
    """
    with open(filepath, "r") as f:
        data = json.load(f)

    sim_data = data["simulation"]

    sim_config = SimulationConfig(
        simulation_length=sim_data["simulation_length"],
        warmup_time=sim_data.get("warmup_time", 0.0),
        mean_interarrival=sim_data["mean_interarrival"],
        group_size_probs=sim_data["group_size_probs"],
        route_probs=sim_data["route_probs"],
        hot_service_processes=sim_data["hot_service_processes"],
        cold_service_processes=sim_data["cold_service_processes"],
        hot_service_range=tuple(sim_data["hot_service_range"]),
        cold_service_range=tuple(sim_data["cold_service_range"]),
        drink_service_range=tuple(sim_data["drink_service_range"]),
        cashier_base_overhead=sim_data.get("cashier_base_overhead", 0.0),
        cashier_hot_range=tuple(sim_data["cashier_hot_range"]),
        cashier_cold_range=tuple(sim_data["cashier_cold_range"]),
        cashier_drink_only_range=tuple(sim_data["cashier_drink_only_range"]),
        num_cashiers=sim_data["num_cashiers"],
        master_seed=sim_data["master_seed"],
    )

    return ExperimentConfig(
        label=data["label"],
        sim_config=sim_config,
        num_replications=data["num_replications"],
        description=data.get("description", ""),
    )


def save_results_to_csv(
    aggregated_stats: AggregatedStats, filepath: str, include_details: bool = True
):
    """
    Save aggregated results to CSV file.

    Args:
        aggregated_stats: AggregatedStats object
        filepath: Output file path
        include_details: Include detailed per-replication data
    """
    # Convert results to DataFrame
    df = aggregated_stats.to_dataframe()
    df.to_csv(filepath, index=False)

    print(f"Results saved to: {filepath}")

    if include_details:
        # Save detailed per-replication results
        base_path = os.path.splitext(filepath)[0]
        detail_path = f"{base_path}_detailed.csv"

        rows = []
        for rep in aggregated_stats.replications:
            row = {
                "replication_id": rep.replication_id,
                "max_in_system": rep.max_in_system,
                "avg_in_system": rep.average_in_system,
                "max_total_queue": rep.max_total_queue_length,
                "avg_total_queue": rep.time_average_total_queue_length,
                "num_customers": len(rep.completed_customers),
            }

            # Add route statistics
            for route in ["A", "B", "C"]:
                row[f"route_{route}_count"] = rep.route_counts.get(route, 0)
                row[f"route_{route}_avg_wait"] = rep.route_avg_wait.get(route, 0)
                row[f"route_{route}_max_wait"] = rep.route_max_wait.get(route, 0)

            rows.append(row)

        detail_df = pd.DataFrame(rows)
        detail_df.to_csv(detail_path, index=False)
        print(f"Detailed results saved to: {detail_path}")


def save_results_to_json(aggregated_stats: AggregatedStats, filepath: str):
    """
    Save aggregated results to JSON file.

    Args:
        aggregated_stats: AggregatedStats object
        filepath: Output file path
    """
    # Convert results dictionary to JSON-serializable format
    results_dict = {}

    for key, value in aggregated_stats.results.items():
        results_dict[key] = {
            "mean": float(value["mean"]),
            "std": float(value["std"]),
            "min": float(value["min"]),
            "max": float(value["max"]),
        }

    output = {
        "num_replications": aggregated_stats.num_replications,
        "timestamp": datetime.now().isoformat(),
        "results": results_dict,
    }

    with open(filepath, "w") as f:
        json.dump(output, f, indent=2)

    print(f"Results saved to: {filepath}")


def export_customer_data(replications: list, filepath: str):
    """
    Export individual customer data from all replications.

    Args:
        replications: List of ReplicationStats objects
        filepath: Output CSV file path
    """
    rows = []

    for rep in replications:
        for customer in rep.completed_customers:
            rows.append(
                {
                    "replication_id": rep.replication_id,
                    "customer_id": customer.customer_id,
                    "group_id": customer.group_id,
                    "route": customer.route.route_type.value,
                    "arrival_time": customer.arrival_time,
                    "departure_time": customer.cashier_service_end,
                    "total_time_in_system": customer.get_total_time_in_system(),
                    "total_waiting_time": customer.get_total_waiting_time(),
                    "hot_waiting_time": customer.get_hot_waiting_time(),
                    "cold_waiting_time": customer.get_cold_waiting_time(),
                    "cashier_waiting_time": customer.get_cashier_waiting_time(),
                    "cashier_id": customer.cashier_id,
                }
            )

    df = pd.DataFrame(rows)
    df.to_csv(filepath, index=False)
    print(f"Customer data exported to: {filepath}")


def create_results_directory(
    base_dir: str = "results", prefix: Optional[str] = None
) -> str:
    """
    Create a timestamped results directory.

    Args:
        base_dir: Base directory name

    Returns:
        Path to created directory
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dir_name = f"{prefix}_{timestamp}" if prefix else timestamp
    dir_path = os.path.join(base_dir, dir_name)
    os.makedirs(dir_path, exist_ok=True)
    return dir_path


def save_experiment_report(
    experiment_config: ExperimentConfig,
    aggregated_stats: AggregatedStats,
    output_dir: str,
):
    """
    Save a complete experiment report with all outputs.

    Args:
        experiment_config: Experiment configuration
        aggregated_stats: Results from experiment
        output_dir: Directory to save outputs
    """
    os.makedirs(output_dir, exist_ok=True)

    # Save configuration
    config_path = os.path.join(output_dir, "config.json")
    save_config_to_json(experiment_config, config_path)

    # Save aggregated results
    results_csv = os.path.join(output_dir, "results.csv")
    save_results_to_csv(aggregated_stats, results_csv, include_details=True)

    results_json = os.path.join(output_dir, "results.json")
    save_results_to_json(aggregated_stats, results_json)

    # Save customer data
    customer_csv = os.path.join(output_dir, "customers.csv")
    export_customer_data(aggregated_stats.replications, customer_csv)

    # Create summary text file
    summary_path = os.path.join(output_dir, "summary.txt")
    with open(summary_path, "w") as f:
        f.write(f"Cafeteria Simulation Experiment Report\n")
        f.write(f"{'=' * 50}\n\n")
        f.write(f"Experiment: {experiment_config.label}\n")
        f.write(f"Description: {experiment_config.description}\n")
        f.write(f"Number of Replications: {experiment_config.num_replications}\n\n")

        f.write(f"Key Results (Mean ± Std):\n")
        f.write(f"{'-' * 50}\n")

        key_metrics = [
            ("max_in_system", "Maximum in System"),
            ("average_in_system", "Average in System"),
            ("max_total_queue_length", "Maximum Total Queue"),
            ("time_average_total_queue_length", "Average Total Queue"),
            ("route_avg_wait_A", "Route A Avg Wait"),
            ("route_avg_wait_B", "Route B Avg Wait"),
            ("route_avg_wait_C", "Route C Avg Wait"),
        ]

        for key, label in key_metrics:
            if key in aggregated_stats.results:
                data = aggregated_stats.results[key]
                f.write(f"{label:30s}: {data['mean']:8.2f} ± {data['std']:6.2f}\n")

        f.write(f"\nReport generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    print(f"\nComplete experiment report saved to: {output_dir}")


def compare_experiments_to_csv(results_dict: Dict[str, AggregatedStats], filepath: str):
    """
    Export comparison of multiple experiments to CSV.

    Args:
        results_dict: Dictionary mapping experiment labels to AggregatedStats
        filepath: Output CSV file path
    """
    rows = []

    for label, stats in results_dict.items():
        row = {"experiment": label}

        for key, value in stats.results.items():
            row[f"{key}_mean"] = value["mean"]
            row[f"{key}_std"] = value["std"]

        rows.append(row)

    df = pd.DataFrame(rows)
    df.to_csv(filepath, index=False)
    print(f"Experiment comparison saved to: {filepath}")
