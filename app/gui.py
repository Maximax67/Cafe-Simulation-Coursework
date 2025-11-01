"""
Tkinter GUI for cafeteria simulation.

Provides user-friendly interface for configuring experiments, running simulations,
and viewing results.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext
import threading
from typing import Optional
import matplotlib

matplotlib.use("TkAgg")

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt

from app.config import SimulationConfig, ExperimentConfig
from app.experiments import ExperimentRunner
from app.stats import AggregatedStats
from app.viz import SimulationVisualizer, save_all_plots
from app.io_utils import (
    save_config_to_json,
    load_config_from_json,
    save_experiment_report,
    create_results_directory,
)


class CafeteriaSimulationGUI:
    """
    Main GUI application for cafeteria simulation.

    Provides interface for experiment configuration, execution, and results viewing.
    """

    def __init__(self, root):
        """Initialize GUI application."""
        self.root = root
        self.root.title("University Cafeteria Simulation")
        self.root.geometry("1200x800")

        # State
        self.current_experiment: Optional[ExperimentConfig] = None
        self.current_results: Optional[AggregatedStats] = None
        self.experiment_runner: Optional[ExperimentRunner] = None
        self.running = False

        # Setup GUI
        self._create_menu()
        self._create_widgets()

        # Load default configuration
        self._load_default_config()

    def _create_menu(self):
        """Create menu bar."""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Load Configuration", command=self._load_config)
        file_menu.add_command(label="Save Configuration", command=self._save_config)
        file_menu.add_separator()
        file_menu.add_command(label="Export Results", command=self._export_full_report)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)

        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About", command=self._show_about)

    def _create_widgets(self):
        """Create main GUI widgets."""
        # Create notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Tab 1: Configuration
        self.config_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.config_frame, text="Configuration")
        self._create_config_tab()

        # Tab 2: Run & Progress
        self.run_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.run_frame, text="Run Simulation")
        self._create_run_tab()

        # Tab 3: Results
        self.results_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.results_frame, text="Results")
        self._create_results_tab()

        # Tab 4: Visualizations
        self.viz_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.viz_frame, text="Visualizations")
        self._create_viz_tab()

    def _create_config_tab(self):
        """Create configuration tab widgets."""
        # Create scrollable frame
        canvas = tk.Canvas(self.config_frame)
        scrollbar = ttk.Scrollbar(
            self.config_frame, orient="vertical", command=canvas.yview
        )
        scrollable_frame = ttk.Frame(canvas)

        scrollable_frame.bind(
            "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        # Experiment info
        info_frame = ttk.LabelFrame(
            scrollable_frame, text="Experiment Information", padding=10
        )
        info_frame.grid(
            row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), padx=5, pady=5
        )

        ttk.Label(info_frame, text="Experiment Label:").grid(
            row=0, column=0, sticky=tk.W, pady=2
        )
        self.label_var = tk.StringVar(value="Default")
        ttk.Entry(info_frame, textvariable=self.label_var, width=40).grid(
            row=0, column=1, pady=2
        )

        ttk.Label(info_frame, text="Description:").grid(
            row=1, column=0, sticky=tk.W, pady=2
        )
        self.desc_var = tk.StringVar(value="Standard cafeteria configuration")
        ttk.Entry(info_frame, textvariable=self.desc_var, width=40).grid(
            row=1, column=1, pady=2
        )

        ttk.Label(info_frame, text="Number of Replications:").grid(
            row=2, column=0, sticky=tk.W, pady=2
        )
        self.n_reps_var = tk.IntVar(value=100)
        ttk.Spinbox(
            info_frame, from_=1, to=1000, textvariable=self.n_reps_var, width=10
        ).grid(row=2, column=1, sticky=tk.W, pady=2)

        ttk.Label(info_frame, text="Master Seed:").grid(
            row=3, column=0, sticky=tk.W, pady=2
        )
        self.seed_var = tk.IntVar(value=42)
        ttk.Spinbox(
            info_frame, from_=0, to=999999, textvariable=self.seed_var, width=10
        ).grid(row=3, column=1, sticky=tk.W, pady=2)

        # Simulation parameters
        sim_frame = ttk.LabelFrame(
            scrollable_frame, text="Simulation Parameters", padding=10
        )
        sim_frame.grid(
            row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), padx=5, pady=5
        )

        ttk.Label(sim_frame, text="Simulation Length (s):").grid(
            row=0, column=0, sticky=tk.W, pady=2
        )
        self.sim_length_var = tk.DoubleVar(value=5400.0)
        ttk.Entry(sim_frame, textvariable=self.sim_length_var, width=15).grid(
            row=0, column=1, pady=2
        )

        ttk.Label(sim_frame, text="Warmup Time (s):").grid(
            row=1, column=0, sticky=tk.W, pady=2
        )
        self.warmup_var = tk.DoubleVar(value=0.0)
        ttk.Entry(sim_frame, textvariable=self.warmup_var, width=15).grid(
            row=1, column=1, pady=2
        )

        ttk.Label(sim_frame, text="Mean Interarrival (s):").grid(
            row=2, column=0, sticky=tk.W, pady=2
        )
        self.interarrival_var = tk.DoubleVar(value=30.0)
        ttk.Entry(sim_frame, textvariable=self.interarrival_var, width=15).grid(
            row=2, column=1, pady=2
        )

        ttk.Label(sim_frame, text="Number of Cashiers:").grid(
            row=3, column=0, sticky=tk.W, pady=2
        )
        self.n_cashiers_var = tk.IntVar(value=2)
        ttk.Spinbox(
            sim_frame, from_=1, to=10, textvariable=self.n_cashiers_var, width=10
        ).grid(row=3, column=1, sticky=tk.W, pady=2)

        ttk.Label(sim_frame, text="Hot service processes:").grid(
            row=4, column=0, sticky=tk.W, pady=2
        )
        self.hot_service_processes = tk.IntVar(value=1)
        ttk.Spinbox(
            sim_frame,
            from_=1,
            to=10,
            textvariable=self.hot_service_processes,
            width=10,
        ).grid(row=4, column=1, sticky=tk.W, pady=2)

        ttk.Label(sim_frame, text="Cold service processes:").grid(
            row=5, column=0, sticky=tk.W, pady=2
        )
        self.cold_service_processes = tk.IntVar(value=1)
        ttk.Spinbox(
            sim_frame,
            from_=1,
            to=10,
            textvariable=self.cold_service_processes,
            width=10,
        ).grid(row=5, column=1, sticky=tk.W, pady=2)

        # Group size probabilities
        group_frame = ttk.LabelFrame(
            scrollable_frame, text="Group Size Probabilities", padding=10
        )
        group_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), padx=5, pady=5)

        self.group_prob_vars = []
        for i, size in enumerate([1, 2, 3, 4]):
            ttk.Label(group_frame, text=f"Size {size}:").grid(
                row=i, column=0, sticky=tk.W, pady=2
            )
            var = tk.DoubleVar(value=[0.5, 0.3, 0.1, 0.1][i])
            self.group_prob_vars.append(var)
            ttk.Entry(group_frame, textvariable=var, width=10).grid(
                row=i, column=1, pady=2
            )

        # Route probabilities
        route_frame = ttk.LabelFrame(
            scrollable_frame, text="Route Probabilities", padding=10
        )
        route_frame.grid(row=2, column=1, sticky=(tk.W, tk.E), padx=5, pady=5)

        self.route_prob_vars = []
        routes = [
            ("A (hot→drink→cashier)", 0.5),
            ("B (cold→drink→cashier)", 0.4),
            ("C (drink→cashier)", 0.1),
        ]

        for i, (route_name, default_prob) in enumerate(routes):
            ttk.Label(route_frame, text=f"Route {route_name}:").grid(
                row=i, column=0, sticky=tk.W, pady=2
            )
            var = tk.DoubleVar(value=default_prob)
            self.route_prob_vars.append(var)
            ttk.Entry(route_frame, textvariable=var, width=10).grid(
                row=i, column=1, pady=2
            )

        # Service time ranges
        service_frame = ttk.LabelFrame(
            scrollable_frame, text="Service Time Ranges (seconds)", padding=10
        )
        service_frame.grid(
            row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), padx=5, pady=5
        )

        self.service_ranges = {}
        services = [
            ("Hot Service", 50.0, 120.0),
            ("Cold Service", 60.0, 180.0),
            ("Drink Service", 5.0, 20.0),
            ("Cashier (Hot)", 20.0, 40.0),
            ("Cashier (Cold)", 5.0, 15.0),
            ("Cashier (Drink)", 5.0, 10.0),
        ]

        for i, (name, min_val, max_val) in enumerate(services):
            ttk.Label(service_frame, text=f"{name}:").grid(
                row=i, column=0, sticky=tk.W, pady=2
            )

            min_var = tk.DoubleVar(value=min_val)
            max_var = tk.DoubleVar(value=max_val)
            self.service_ranges[name] = (min_var, max_var)

            ttk.Label(service_frame, text="Min:").grid(
                row=i, column=1, sticky=tk.E, padx=(10, 2)
            )
            ttk.Entry(service_frame, textvariable=min_var, width=10).grid(
                row=i, column=2, pady=2
            )
            ttk.Label(service_frame, text="Max:").grid(
                row=i, column=3, sticky=tk.E, padx=(10, 2)
            )
            ttk.Entry(service_frame, textvariable=max_var, width=10).grid(
                row=i, column=4, pady=2
            )

        # Buttons
        button_frame = ttk.Frame(scrollable_frame)
        button_frame.grid(row=4, column=0, columnspan=2, pady=10)

        ttk.Button(
            button_frame, text="Validate Config", command=self._validate_config
        ).pack(side=tk.LEFT, padx=5)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def _create_run_tab(self):
        """Create run simulation tab widgets."""
        # Control frame
        control_frame = ttk.LabelFrame(
            self.run_frame, text="Simulation Control", padding=10
        )
        control_frame.pack(fill=tk.X, padx=10, pady=10)

        self.run_button = ttk.Button(
            control_frame,
            text="Run Experiment",
            command=self._run_experiment,
            state=tk.NORMAL,
        )
        self.run_button.pack(side=tk.LEFT, padx=5)

        self.cancel_button = ttk.Button(
            control_frame,
            text="Cancel",
            command=self._cancel_experiment,
            state=tk.DISABLED,
        )
        self.cancel_button.pack(side=tk.LEFT, padx=5)

        self.parallel_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            control_frame, text="Run in Parallel", variable=self.parallel_var
        ).pack(side=tk.LEFT, padx=20)

        # Progress frame
        progress_frame = ttk.LabelFrame(self.run_frame, text="Progress", padding=10)
        progress_frame.pack(fill=tk.X, padx=10, pady=10)

        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(
            progress_frame, variable=self.progress_var, maximum=100, mode="determinate"
        )
        self.progress_bar.pack(fill=tk.X, pady=5)

        self.progress_label = ttk.Label(progress_frame, text="Ready")
        self.progress_label.pack()

        # Log frame
        log_frame = ttk.LabelFrame(self.run_frame, text="Simulation Log", padding=10)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.log_text = scrolledtext.ScrolledText(log_frame, height=20, wrap=tk.WORD)
        self.log_text.pack(fill=tk.BOTH, expand=True)

    def _create_results_tab(self):
        """Create results display tab widgets."""
        # Summary stats frame
        summary_frame = ttk.LabelFrame(
            self.results_frame, text="Summary Statistics", padding=10
        )
        summary_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Create treeview for results
        columns = ("Metric", "Mean", "Std Dev", "Min", "Max")
        self.results_tree = ttk.Treeview(
            summary_frame, columns=columns, show="headings", height=15
        )

        for col in columns:
            self.results_tree.heading(col, text=col)
            self.results_tree.column(col, width=150)

        # Scrollbars
        vsb = ttk.Scrollbar(
            summary_frame, orient="vertical", command=self.results_tree.yview
        )
        hsb = ttk.Scrollbar(
            summary_frame, orient="horizontal", command=self.results_tree.xview
        )
        self.results_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.results_tree.grid(row=0, column=0, sticky=(tk.N, tk.S, tk.E, tk.W))
        vsb.grid(row=0, column=1, sticky=(tk.N, tk.S))
        hsb.grid(row=1, column=0, sticky=(tk.E, tk.W))

        summary_frame.columnconfigure(0, weight=1)
        summary_frame.rowconfigure(0, weight=1)

        # Export button
        export_frame = ttk.Frame(self.results_frame)
        export_frame.pack(fill=tk.X, padx=10, pady=5)

        ttk.Button(
            export_frame, text="Export Full Report", command=self._export_full_report
        ).pack(side=tk.LEFT, padx=5)
        ttk.Button(export_frame, text="Save Plots", command=self._save_plots).pack(
            side=tk.LEFT, padx=5
        )

    def _create_viz_tab(self):
        """Create visualization tab widgets."""
        # Plot selection frame
        control_frame = ttk.Frame(self.viz_frame)
        control_frame.pack(fill=tk.X, padx=10, pady=10)

        ttk.Label(control_frame, text="Select Plot:").pack(side=tk.LEFT, padx=5)

        self.plot_var = tk.StringVar()
        plot_combo = ttk.Combobox(
            control_frame, textvariable=self.plot_var, state="readonly", width=30
        )
        plot_combo["values"] = (
            "Queue Length Time Series",
            "System Occupancy",
            "Waiting Time by Route",
            "Queue Comparison",
            "Route Comparison",
            "Summary Dashboard",
        )
        plot_combo.current(0)
        plot_combo.pack(side=tk.LEFT, padx=5)

        ttk.Button(
            control_frame, text="Generate Plot", command=self._generate_plot
        ).pack(side=tk.LEFT, padx=5)

        # Canvas for plot
        self.plot_frame = ttk.Frame(self.viz_frame)
        self.plot_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    def _load_default_config(self):
        """Load default configuration values."""
        self.log("Loading default configuration...")
        # Values are already set in widget initialization
        self.log("Default configuration loaded.")

    def _validate_config(self, show_valid_message: bool = True):
        """Validate current configuration."""
        try:
            # Check probabilities sum to 1
            group_probs = [var.get() for var in self.group_prob_vars]
            if abs(sum(group_probs) - 1.0) > 0.01:
                messagebox.showerror(
                    "Validation Error",
                    f"Group size probabilities must sum to 1.0 (currently {sum(group_probs):.3f})",
                )
                return False

            route_probs = [var.get() for var in self.route_prob_vars]
            if abs(sum(route_probs) - 1.0) > 0.01:
                messagebox.showerror(
                    "Validation Error",
                    f"Route probabilities must sum to 1.0 (currently {sum(route_probs):.3f})",
                )
                return False

            # Check service ranges
            for name, (min_var, max_var) in self.service_ranges.items():
                if min_var.get() >= max_var.get():
                    messagebox.showerror(
                        "Validation Error", f"{name} min must be less than max"
                    )
                    return False

            if show_valid_message:
                messagebox.showinfo("Validation", "Configuration is valid!")

            return True

        except Exception as e:
            messagebox.showerror("Validation Error", str(e))
            return False

    def _build_experiment_config(self) -> ExperimentConfig:
        """Build ExperimentConfig from GUI values."""
        sim_config = SimulationConfig(
            simulation_length=self.sim_length_var.get(),
            warmup_time=self.warmup_var.get(),
            mean_interarrival=self.interarrival_var.get(),
            group_size_probs=[var.get() for var in self.group_prob_vars],
            route_probs=[var.get() for var in self.route_prob_vars],
            hot_service_processes=self.hot_service_processes.get(),
            cold_service_processes=self.cold_service_processes.get(),
            hot_service_range=(
                self.service_ranges["Hot Service"][0].get(),
                self.service_ranges["Hot Service"][1].get(),
            ),
            cold_service_range=(
                self.service_ranges["Cold Service"][0].get(),
                self.service_ranges["Cold Service"][1].get(),
            ),
            drink_service_range=(
                self.service_ranges["Drink Service"][0].get(),
                self.service_ranges["Drink Service"][1].get(),
            ),
            cashier_hot_range=(
                self.service_ranges["Cashier (Hot)"][0].get(),
                self.service_ranges["Cashier (Hot)"][1].get(),
            ),
            cashier_cold_range=(
                self.service_ranges["Cashier (Cold)"][0].get(),
                self.service_ranges["Cashier (Cold)"][1].get(),
            ),
            cashier_drink_only_range=(
                self.service_ranges["Cashier (Drink)"][0].get(),
                self.service_ranges["Cashier (Drink)"][1].get(),
            ),
            num_cashiers=self.n_cashiers_var.get(),
            master_seed=self.seed_var.get(),
        )

        return ExperimentConfig(
            label=self.label_var.get(),
            sim_config=sim_config,
            num_replications=self.n_reps_var.get(),
            description=self.desc_var.get(),
        )

    def _run_experiment(self):
        """Run the experiment in a separate thread."""
        if not self._validate_config(show_valid_message=False):
            return

        self.current_experiment = self._build_experiment_config()
        self.log(f"Starting experiment: {self.current_experiment.label}")
        self.log(f"Replications: {self.current_experiment.num_replications}")

        # Update UI
        self.running = True
        self.run_button.config(state=tk.DISABLED)
        self.cancel_button.config(state=tk.NORMAL)
        self.progress_var.set(0)
        self.progress_label.config(text="Running...")

        # Run in thread to keep UI responsive
        thread = threading.Thread(target=self._run_experiment_thread)
        thread.daemon = True
        thread.start()

    def _run_experiment_thread(self):
        """Thread function to run experiment."""
        try:
            self.experiment_runner = ExperimentRunner(self.current_experiment)

            def progress_callback(completed, total):
                progress = (completed / total) * 100
                self.root.after(0, lambda: self.progress_var.set(progress))
                self.root.after(
                    0,
                    lambda: self.progress_label.config(
                        text=f"Completed {completed}/{total} replications"
                    ),
                )

            self.current_results = self.experiment_runner.run(
                parallel=self.parallel_var.get(), progress_callback=progress_callback
            )

            self.root.after(0, self._experiment_completed)

        except Exception as e:
            print(e)
            self.root.after(0, lambda e=e: self._experiment_failed(str(e)))

    def _experiment_completed(self):
        """Handle experiment completion."""
        self.running = False
        self.run_button.config(state=tk.NORMAL)
        self.cancel_button.config(state=tk.DISABLED)
        self.progress_label.config(text="Experiment completed successfully!")

        self.log("Experiment completed!")
        self.log(f"Number of replications: {self.current_results.num_replications}")

        self._display_results()
        self.notebook.select(self.results_frame)

    def _experiment_failed(self, error_msg: str):
        """Handle experiment failure."""
        self.running = False
        self.run_button.config(state=tk.NORMAL)
        self.cancel_button.config(state=tk.DISABLED)
        self.progress_label.config(text="Experiment failed!")

        self.log(f"ERROR: {error_msg}")
        messagebox.showerror("Error", f"Experiment failed:\n{error_msg}")

    def _cancel_experiment(self):
        """Cancel running experiment."""
        if self.experiment_runner:
            self.experiment_runner.cancel()
            self.log("Cancellation requested...")

    def _display_results(self):
        """Display results in the results tree."""
        # Clear existing items
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)

        if not self.current_results:
            return

        # Add results
        df = self.current_results.to_dataframe()

        for _, row in df.iterrows():
            self.results_tree.insert(
                "",
                "end",
                values=(
                    row["Metric"],
                    f"{row['Mean']:.2f}",
                    f"{row['Std']:.2f}",
                    f"{row['Min']:.2f}",
                    f"{row['Max']:.2f}",
                ),
            )

    def _generate_plot(self):
        """Generate selected plot."""
        if not self.current_results:
            messagebox.showwarning("No Results", "Please run an experiment first.")
            return

        for widget in self.plot_frame.winfo_children():
            widget.destroy()

        visualizer = SimulationVisualizer(self.current_results)

        plot_type = self.plot_var.get()

        try:
            if plot_type == "Queue Length Time Series":
                fig = visualizer.plot_all_queues_time_series()
            elif plot_type == "System Occupancy":
                fig = visualizer.plot_system_occupancy_time_series()
            elif plot_type == "Waiting Time by Route":
                fig = visualizer.plot_waiting_time_by_route()
            elif plot_type == "Queue Comparison":
                fig = visualizer.plot_queue_comparison()
            elif plot_type == "Route Comparison":
                fig = visualizer.plot_route_comparison()
            elif plot_type == "Summary Dashboard":
                fig = visualizer.create_summary_dashboard()
            else:
                return

            # Embed plot in Tkinter
            canvas = FigureCanvasTkAgg(fig, master=self.plot_frame)
            canvas.draw()
            canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        except Exception as e:
            messagebox.showerror("Plot Error", f"Failed to generate plot:\n{e}")

    def _save_plots(self):
        """Save all plots to files."""
        if not self.current_results:
            messagebox.showwarning("No Results", "Please run an experiment first.")
            return

        output_dir = filedialog.askdirectory(title="Select Output Directory")
        if not output_dir:
            return

        visualizer = SimulationVisualizer(self.current_results)

        try:
            save_all_plots(visualizer, output_dir, prefix=self.current_experiment.label)
            messagebox.showinfo("Success", f"Plots saved to:\n{output_dir}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save plots:\n{e}")

    def _export_full_report(self):
        """Export complete experiment report."""
        if not self.current_results or not self.current_experiment:
            messagebox.showwarning("No Results", "Please run an experiment first.")
            return

        output_dir = create_results_directory(prefix=self.current_experiment.label)

        try:
            save_experiment_report(
                self.current_experiment, self.current_results, output_dir
            )

            visualizer = SimulationVisualizer(self.current_results)
            save_all_plots(visualizer, output_dir)

            messagebox.showinfo("Success", f"Full report saved to:\n{output_dir}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export report:\n{e}")

    def _load_config(self):
        """Load configuration from JSON file."""
        filepath = filedialog.askopenfilename(
            title="Load Configuration",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )

        if not filepath:
            return

        try:
            config = load_config_from_json(filepath)

            # Update GUI with loaded values
            self.label_var.set(config.label)
            self.desc_var.set(config.description)
            self.n_reps_var.set(config.num_replications)
            self.seed_var.set(config.sim_config.master_seed)

            self.sim_length_var.set(config.sim_config.simulation_length)
            self.warmup_var.set(config.sim_config.warmup_time)
            self.interarrival_var.set(config.sim_config.mean_interarrival)
            self.n_cashiers_var.set(config.sim_config.num_cashiers)

            for i, var in enumerate(self.group_prob_vars):
                var.set(config.sim_config.group_size_probs[i])

            for i, var in enumerate(self.route_prob_vars):
                var.set(config.sim_config.route_probs[i])

            # Service ranges
            self.service_ranges["Hot Service"][0].set(
                config.sim_config.hot_service_range[0]
            )
            self.service_ranges["Hot Service"][1].set(
                config.sim_config.hot_service_range[1]
            )
            self.service_ranges["Cold Service"][0].set(
                config.sim_config.cold_service_range[0]
            )
            self.service_ranges["Cold Service"][1].set(
                config.sim_config.cold_service_range[1]
            )
            self.service_ranges["Drink Service"][0].set(
                config.sim_config.drink_service_range[0]
            )
            self.service_ranges["Drink Service"][1].set(
                config.sim_config.drink_service_range[1]
            )
            self.service_ranges["Cashier (Hot)"][0].set(
                config.sim_config.cashier_hot_range[0]
            )
            self.service_ranges["Cashier (Hot)"][1].set(
                config.sim_config.cashier_hot_range[1]
            )
            self.service_ranges["Cashier (Cold)"][0].set(
                config.sim_config.cashier_cold_range[0]
            )
            self.service_ranges["Cashier (Cold)"][1].set(
                config.sim_config.cashier_cold_range[1]
            )
            self.service_ranges["Cashier (Drink)"][0].set(
                config.sim_config.cashier_drink_only_range[0]
            )
            self.service_ranges["Cashier (Drink)"][1].set(
                config.sim_config.cashier_drink_only_range[1]
            )

            self.log(f"Configuration loaded from: {filepath}")
            messagebox.showinfo("Success", "Configuration loaded successfully!")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to load configuration:\n{e}")

    def _save_config(self):
        """Save current configuration to JSON file."""
        if not self._validate_config(show_valid_message=False):
            return

        filepath = filedialog.asksaveasfilename(
            title="Save Configuration",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )

        if not filepath:
            return

        try:
            config = self._build_experiment_config()
            save_config_to_json(config, filepath)
            self.log(f"Configuration saved to: {filepath}")
            messagebox.showinfo("Success", "Configuration saved successfully!")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save configuration:\n{e}")

    def _show_about(self):
        """Show about dialog."""
        about_text = """
University Cafeteria Simulation

A discrete-event simulation system for modeling
cafeteria operations with multiple service points,
customer routing, and queueing dynamics.
        """
        messagebox.showinfo("About", about_text)

    def log(self, message: str):
        """Add message to log."""
        self.log_text.insert(tk.END, f"{message}\n")
        self.log_text.see(tk.END)

    def on_close(self):
        for widget in self.plot_frame.winfo_children():
            if isinstance(widget, tk.Widget):
                widget.destroy()

        if self.experiment_runner:
            self.experiment_runner.cancel()

        self.root.quit()
        self.root.destroy()

        plt.close("all")


def main():
    """Main entry point for GUI application."""
    root = tk.Tk()
    CafeteriaSimulationGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
