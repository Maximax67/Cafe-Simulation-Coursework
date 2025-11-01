"""
Visualization module for cafeteria simulation results.

Produces publication-quality plots including time series, histograms,
boxplots, and summary dashboards.
"""

from math import ceil
import re
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import numpy as np
import pandas as pd
from typing import List, Dict, Optional, Tuple
from app.stats import ReplicationStats, AggregatedStats


plt.rcParams["figure.dpi"] = 100
plt.rcParams["savefig.dpi"] = 300
plt.rcParams["font.size"] = 10
plt.rcParams["axes.labelsize"] = 11
plt.rcParams["axes.titlesize"] = 12
plt.rcParams["xtick.labelsize"] = 9
plt.rcParams["ytick.labelsize"] = 9
plt.rcParams["legend.fontsize"] = 9


class SimulationVisualizer:
    """
    Creates visualizations for simulation results.

    Generates time series plots, histograms, boxplots, and summary dashboards.
    """

    def __init__(self, aggregated_stats: AggregatedStats):
        """
        Initialize visualizer with aggregated statistics.

        Args:
            aggregated_stats: Results from multiple replications
        """
        self.stats = aggregated_stats
        self.replications = aggregated_stats.replications

    def plot_all_queues_time_series(
        self, figsize: Tuple[int, int] = (12, 8)
    ) -> plt.Figure:
        """
        Plot time series for all queues in subplots.

        Args:
            figsize: Figure size

        Returns:
            matplotlib Figure object
        """
        # Identify available queues
        queue_names = set()
        for rep in self.replications:
            if rep.queue_max_lengths:
                queue_names.update(rep.queue_max_lengths.keys())

        queue_names = sorted(queue_names)
        n_queues = len(queue_names) + 1  # +1 for total

        fig, axes = plt.subplots(n_queues, 1, figsize=figsize, sharex=True)
        if n_queues == 1:
            axes = [axes]

        # Plot total queue length
        self._plot_single_queue_series(axes[0], None, "Total Queue Length")

        # Plot individual queues
        for i, queue_name in enumerate(queue_names):
            self._plot_single_queue_series(
                axes[i + 1], queue_name, queue_name.replace("_", " ").title()
            )

        axes[-1].set_xlabel("Simulation Time (seconds)")
        plt.tight_layout()
        return fig

    def _plot_single_queue_series(self, ax, queue_name: Optional[str], title: str):
        """Helper to plot a single queue time series with unequal time interpolation."""

        rep_series = []

        for rep in self.replications:
            times = []
            lengths = []

            for snapshot in rep.system_snapshots:
                if queue_name:
                    if "cashier" in queue_name:
                        cashier_id = int(queue_name.split("_")[1])
                        length = (
                            snapshot.cashier_queue_lengths[cashier_id - 1]
                            if cashier_id <= len(snapshot.cashier_queue_lengths)
                            else 0
                        )
                    else:
                        queue_name_key = queue_name + "_queue_length"
                        length = (
                            getattr(snapshot, queue_name_key, 0)
                            if hasattr(snapshot, queue_name_key)
                            else 0
                        )
                else:
                    length = snapshot.total_queue_length

                times.append(snapshot.time)
                lengths.append(length)

            rep_series.append(pd.Series(data=lengths, index=times).sort_index())

        time_grid, mean_values, std_values = self._interpolate_replication_series(
            rep_series
        )

        # Plot
        ax.plot(time_grid, mean_values, linewidth=1.5, color="steelblue")
        ax.fill_between(
            time_grid,
            np.maximum(mean_values - std_values, 0),
            mean_values + std_values,
            alpha=0.3,
            color="steelblue",
        )

        ax.set_ylabel("Queue Length")
        ax.set_title(title, fontsize=10)
        ax.grid(True, alpha=0.3)

    def _interpolate_replication_series(
        self, rep_series_list: List[pd.Series], num_points: Optional[int] = None
    ):
        """
        Interpolates a list of time series (one per replication) onto a common time grid.

        Args:
            rep_series_list: List of pandas Series, indexed by time
            num_points: Number of points in the uniform time grid, ceil(t_max - t_min) by default

        Returns:
            (time_grid, mean_values, std_values)
        """
        if not rep_series_list:
            return None, None, None

        all_times = np.concatenate([s.index.values for s in rep_series_list])
        t_min, t_max = np.min(all_times), np.max(all_times)
        time_grid = np.linspace(t_min, t_max, num_points or ceil(t_max - t_min))

        interp_data = []
        for s in rep_series_list:
            interp_values = np.interp(time_grid, s.index, s.values)
            interp_data.append(interp_values)

        interp_data = np.array(interp_data)

        mean_values = np.mean(interp_data, axis=0)
        std_values = np.std(interp_data, axis=0)

        return time_grid, mean_values, std_values

    def plot_system_occupancy_time_series(
        self, figsize: Tuple[int, int] = (12, 6)
    ) -> plt.Figure:
        """
        Plot number of customers in system over time across multiple replications,
        handling unequal time intervals by interpolating onto a common grid.

        Args:
            figsize: Figure size

        Returns:
            matplotlib Figure object
        """
        fig, ax = plt.subplots(figsize=figsize)

        rep_series = []

        for rep in self.replications:
            times = []
            counts = []

            for snapshot in rep.system_snapshots:
                times.append(snapshot.time)
                counts.append(snapshot.num_in_system)

            if len(times) > 1:
                rep_series.append(pd.Series(data=counts, index=times).sort_index())

        if not rep_series:
            ax.text(0.5, 0.5, "No data available", ha="center", va="center")
            return fig

        time_grid, mean_values, std_values = self._interpolate_replication_series(
            rep_series
        )

        ax.plot(
            time_grid,
            mean_values,
            linewidth=2,
            label="Mean",
            color="darkgreen",
        )
        ax.fill_between(
            time_grid,
            np.maximum(mean_values - std_values, 0),
            mean_values + std_values,
            alpha=0.3,
            color="darkgreen",
            label="± 1 Std Dev",
        )

        ax.set_xlabel("Simulation Time (seconds)")
        ax.set_ylabel("Number of Customers in System")
        ax.set_title("System Occupancy Over Time")
        ax.legend()
        ax.grid(True, alpha=0.3)

        plt.tight_layout()
        return fig

    def plot_waiting_time_by_route(
        self, figsize: Tuple[int, int] = (10, 6)
    ) -> plt.Figure:
        """
        Plot waiting time distributions by route (boxplots and histograms).

        Args:
            figsize: Figure size

        Returns:
            matplotlib Figure object
        """
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=figsize)

        # Collect waiting times by route
        routes_data = {"A": [], "B": [], "C": []}

        for rep in self.replications:
            for customer in rep.completed_customers:
                route_key = customer.route.route_type.value
                routes_data[route_key].append(customer.get_total_waiting_time())

        # Boxplot
        data_for_box = [routes_data["A"], routes_data["B"], routes_data["C"]]
        box = ax1.boxplot(
            data_for_box,
            labels=[
                "Route A\n(hot→drink→cashier)",
                "Route B\n(cold→drink→cashier)",
                "Route C\n(drink→cashier)",
            ],
            patch_artist=True,
        )

        for patch, color in zip(
            box["boxes"], ["lightcoral", "lightskyblue", "lightgreen"]
        ):
            patch.set_facecolor(color)

        ax1.set_ylabel("Total Waiting Time (seconds)")
        ax1.set_title("Waiting Time Distribution by Route")
        ax1.grid(True, alpha=0.3, axis="y")

        # Histogram
        colors = ["lightcoral", "lightskyblue", "lightgreen"]
        labels = ["Route A", "Route B", "Route C"]

        # Flatten all waiting times (ignore empty)
        all_waiting_times = np.concatenate(
            [routes_data[r] for r in routes_data if routes_data[r]]
        )

        # Compute min/max rounded to nearest 50
        min_val = np.floor(min(all_waiting_times) / 50) * 50
        max_val = np.ceil(max(all_waiting_times) / 50) * 50

        # Dynamically choose bin width
        range_span = max_val - min_val
        step = 50
        max_bins = 25

        step = max(int(np.ceil(range_span / max_bins / 50)) * 50, 50)
        bins = np.arange(min_val, max_val + step, step)

        # Plot histograms with same bins
        for route_key, color, label in zip(["A", "B", "C"], colors, labels):
            if routes_data[route_key]:
                ax2.hist(
                    routes_data[route_key],
                    bins=bins,
                    alpha=0.6,
                    color=color,
                    label=label,
                    edgecolor="black",
                    linewidth=0.5,
                )

        ax2.set_xlabel("Total Waiting Time (seconds)")
        ax2.set_ylabel("Frequency")
        ax2.set_title("Waiting Time Histogram by Route")
        ax2.legend()
        ax2.grid(True, alpha=0.3)

        if len(bins) > 4:
            ax2.set_xticks(bins[::4])
        else:
            ax2.set_xticks(bins)

        return fig

    def plot_queue_comparison(self, figsize: Tuple[int, int] = (12, 5)) -> plt.Figure:
        """
        Create bar charts comparing queue metrics, with values displayed on each bar.

        Args:
            figsize: Figure size

        Returns:
            matplotlib Figure object
        """
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=figsize)

        queue_names = []
        avg_lengths = []
        max_lengths = []
        avg_waits = []

        for queue_name in sorted(self.stats.replications[0].queue_max_lengths.keys()):
            queue_names.append(queue_name.replace("_", "\n"))

            key_avg = f"queue_time_averages_{queue_name}"
            key_max = f"queue_max_lengths_{queue_name}"
            key_wait = f"queue_average_waits_{queue_name}"

            avg_lengths.append(self.stats.results.get(key_avg, {}).get("mean", 0))
            max_lengths.append(self.stats.results.get(key_max, {}).get("mean", 0))
            avg_waits.append(self.stats.results.get(key_wait, {}).get("mean", 0))

        x = np.arange(len(queue_names))
        width = 0.35

        # --- Queue lengths subplot ---
        bars_avg = ax1.bar(
            x - width / 2,
            avg_lengths,
            width,
            label="Avg Length",
            color="steelblue",
            alpha=0.8,
        )
        bars_max = ax1.bar(
            x + width / 2,
            max_lengths,
            width,
            label="Max Length",
            color="coral",
            alpha=0.8,
        )

        ax1.set_ylabel("Queue Length (customers)")
        ax1.set_title("Average and Maximum Queue Lengths")
        ax1.set_xticks(x)
        ax1.set_xticklabels(queue_names, fontsize=8)
        ax1.legend()
        ax1.grid(True, alpha=0.3, axis="y")

        # Add labels on bars (formatted to one decimal place)
        for bar in bars_avg + bars_max:
            height = bar.get_height()
            ax1.text(
                bar.get_x() + bar.get_width() / 2,
                height,
                f"{height:.3f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )

        # --- Average waiting times subplot ---
        bars_wait = ax2.bar(x, avg_waits, color="mediumseagreen", alpha=0.8)
        ax2.set_ylabel("Average Waiting Time (seconds)")
        ax2.set_title("Average Waiting Time by Queue")
        ax2.set_xticks(x)
        ax2.set_xticklabels(queue_names, fontsize=8)
        ax2.grid(True, alpha=0.3, axis="y")

        for bar in bars_wait:
            height = bar.get_height()
            ax2.text(
                bar.get_x() + bar.get_width() / 2,
                height,
                f"{height:.2f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )

        plt.tight_layout()
        return fig

    def plot_route_comparison(self, figsize: Tuple[int, int] = (10, 6)) -> plt.Figure:
        """
        Create bar chart comparing routes by waiting time.

        Args:
            figsize: Figure size

        Returns:
            matplotlib Figure object
        """
        fig, ax = plt.subplots(figsize=figsize)

        routes = ["A", "B", "C"]
        avg_waits = [
            self.stats.results.get(f"route_avg_wait_{r}", {}).get("mean", 0)
            for r in routes
        ]
        std_waits = [
            self.stats.results.get(f"route_avg_wait_{r}", {}).get("std", 0)
            for r in routes
        ]

        x = np.arange(len(routes))
        colors = ["lightcoral", "lightskyblue", "lightgreen"]

        bars = ax.bar(
            x,
            avg_waits,
            color=colors,
            alpha=0.8,
            yerr=std_waits,
            capsize=5,
            edgecolor="black",
            linewidth=1,
        )

        ax.set_ylabel("Average Waiting Time (seconds)")
        ax.set_title("Average Waiting Time by Route (with std dev error bars)")
        ax.set_xticks(x)
        ax.set_xticklabels(
            [
                "Route A\n(hot→drink→cashier)",
                "Route B\n(cold→drink→cashier)",
                "Route C\n(drink→cashier)",
            ]
        )
        ax.grid(True, alpha=0.3, axis="y")

        plt.tight_layout()
        return fig

    def create_summary_dashboard(
        self, figsize: Tuple[int, int] = (16, 10)
    ) -> plt.Figure:
        """
        Create comprehensive dashboard with key metrics and plots.

        Args:
            figsize: Figure size

        Returns:
            matplotlib Figure object
        """
        fig = plt.figure(figsize=figsize)
        gs = gridspec.GridSpec(3, 3, figure=fig, hspace=0.3, wspace=0.3)

        # Top: Time series
        ax1 = fig.add_subplot(gs[0, :])
        self._plot_single_queue_series(ax1, None, "Total Queue Length Over Time")

        # Middle left: System occupancy
        ax2 = fig.add_subplot(gs[1, 0])
        rep_series = []
        for rep in self.replications:
            times = []
            counts = []
            for snapshot in rep.system_snapshots:
                times.append(snapshot.time)
                counts.append(snapshot.num_in_system)

            if len(times) > 1:
                rep_series.append(pd.Series(data=counts, index=times).sort_index())

        time_grid, mean_values, std_values = self._interpolate_replication_series(
            rep_series
        )

        if time_grid is not None:
            ax2.plot(time_grid, mean_values, linewidth=1.5, color="darkgreen")
            ax2.fill_between(
                time_grid,
                np.maximum(mean_values - std_values, 0),
                mean_values + std_values,
                alpha=0.3,
                color="darkgreen",
            )

        ax2.set_xlabel("Time (s)", fontsize=9)
        ax2.set_ylabel("In System", fontsize=9)
        ax2.set_title("System Occupancy", fontsize=10)
        ax2.grid(True, alpha=0.3)

        # Middle center: Route waiting times
        ax3 = fig.add_subplot(gs[1, 1])
        routes = ["A", "B", "C"]
        avg_waits = [
            self.stats.results.get(f"route_avg_wait_{r}", {}).get("mean", 0)
            for r in routes
        ]
        colors = ["coral", "skyblue", "green"]
        bars_wait = ax3.bar(
            routes, avg_waits, color=colors, alpha=0.8, edgecolor="black"
        )
        ax3.set_ylabel("Avg Wait (s)", fontsize=9)
        ax3.set_title("Waiting Time by Route", fontsize=10)
        ax3.grid(True, alpha=0.3, axis="y")

        ax3.set_ylim(0, max(avg_waits) * 1.15)

        for bar in bars_wait:
            height = bar.get_height()
            ax3.text(
                bar.get_x() + bar.get_width() / 2,
                height + 0.02 * max(avg_waits),
                f"{height:.2f}",
                ha="center",
                va="bottom",
                fontsize=8,
                color="black",
            )

        # Middle right: Server utilization
        ax4 = fig.add_subplot(gs[1, 2])
        server_names = []
        utilizations = []
        for key, value in self.stats.results.items():
            if key == "server_utilization_drink_station":
                continue

            if "server_utilization" in key:
                server_name = re.sub(
                    r"_(\w+)",
                    lambda m: (" " if m.group(1).isdigit() else "\n") + m.group(1),
                    key.replace("server_utilization_", ""),
                )
                server_names.append(server_name)
                utilizations.append(value["mean"] * 100)
        if server_names:
            bars_util = ax4.barh(
                server_names, utilizations, color="steelblue", alpha=0.8
            )
            ax4.set_xlabel("Utilization (%)", fontsize=9)
            ax4.set_title("Server Utilization", fontsize=10)
            ax4.grid(True, alpha=0.3, axis="x")

            # Extend x-axis slightly to make room for outside labels
            ax4.set_xlim(0, max(utilizations) * 1.1)

            max_width = max(utilizations)

            # Add value labels on bars
            for bar in bars_util:
                width = bar.get_width()

                # If bar is wide (≥70% of the largest), put label inside; else outside
                if width >= 0.7 * max_width:
                    x = width - 1  # slightly inside
                    ha = "right"
                    color = "white"
                else:
                    x = width + 1  # just outside
                    ha = "left"
                    color = "black"

                ax4.text(
                    x,
                    bar.get_y() + bar.get_height() / 2,
                    f"{width:.2f}%",
                    ha=ha,
                    va="center",
                    fontsize=8,
                    color=color,
                )

        # Bottom: Summary table
        ax5 = fig.add_subplot(gs[2, :])
        ax5.axis("off")

        summary_data = [
            ["Metric", "Mean", "Std Dev"],
            [
                "Max in System",
                f"{self.stats.results['max_in_system']['mean']:.2f}",
                f"{self.stats.results['max_in_system']['std']:.2f}",
            ],
            [
                "Avg in System",
                f"{self.stats.results['average_in_system']['mean']:.2f}",
                f"{self.stats.results['average_in_system']['std']:.2f}",
            ],
            [
                "Max Total Queue",
                f"{self.stats.results['max_total_queue_length']['mean']:.2f}",
                f"{self.stats.results['max_total_queue_length']['std']:.2f}",
            ],
            [
                "Avg Total Queue",
                f"{self.stats.results['time_average_total_queue_length']['mean']:.2f}",
                f"{self.stats.results['time_average_total_queue_length']['std']:.2f}",
            ],
        ]

        table = ax5.table(
            cellText=summary_data,
            cellLoc="center",
            loc="center",
            bbox=[0.1, 0.1, 0.8, 0.8],
        )
        table.auto_set_font_size(False)
        table.set_fontsize(9)
        table.scale(1, 2)

        # Style header row
        for i in range(3):
            table[(0, i)].set_facecolor("#4CAF50")
            table[(0, i)].set_text_props(weight="bold", color="white")

        fig.suptitle("Simulation Summary Dashboard", fontsize=14, fontweight="bold")

        return fig


def save_all_plots(
    visualizer: SimulationVisualizer, output_dir: str = "output", prefix: str = "plot"
):
    """
    Generate and save all standard plots.

    Args:
        visualizer: SimulationVisualizer instance
        output_dir: Directory to save plots
        prefix: Filename prefix
    """
    import os

    os.makedirs(output_dir, exist_ok=True)

    plots = [
        ("queue_time_series", visualizer.plot_all_queues_time_series),
        ("system_occupancy", visualizer.plot_system_occupancy_time_series),
        ("waiting_by_route", visualizer.plot_waiting_time_by_route),
        ("queue_comparison", visualizer.plot_queue_comparison),
        ("route_comparison", visualizer.plot_route_comparison),
        ("summary_dashboard", visualizer.create_summary_dashboard),
    ]

    for name, plot_func in plots:
        try:
            fig = plot_func()
            filename = os.path.join(output_dir, f"{prefix}_{name}.png")
            fig.savefig(filename, dpi=300, bbox_inches="tight")
            print(f"Saved: {filename}")
        except Exception as e:
            print(f"Error creating {name}: {e}")
