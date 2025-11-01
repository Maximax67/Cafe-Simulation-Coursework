# University Cafeteria Discrete-Event Simulation

A state-of-the-art, object-oriented Python application for simulating university cafeteria operations during peak lunch hours. The system implements a rigorous discrete-event simulation with comprehensive statistics collection, multiple service points, customer routing, and queueing dynamics.

## Features

- **Discrete-Event Simulation Engine**: Custom-built event calendar using heapq for O(log n) performance
- **Multiple Service Points**: Hot food, cold food, drink stations, and cashiers with realistic service times
- **Customer Routing**: Three distinct routes with probabilistic selection and independent customer behavior
- **Comprehensive Statistics**: Time-weighted averages, waiting times, queue lengths, server utilization, and per-route metrics
- **Batch Experiments**: Run N independent replications with automatic aggregation and confidence intervals
- **Publication-Quality Visualizations**: Time series, histograms, boxplots, and summary dashboards
- **GUI Interface**: User-friendly Tkinter interface for configuration and result viewing
- **Reproducibility**: Deterministic seeding ensures repeatable results
- **Parallel Execution**: Optional multiprocessing support for faster batch runs

## Installation

### Requirements

- Python 3.10 or higher
- Required packages: numpy, matplotlib, pandas
- Optional: scipy (for confidence intervals)

### Setup

1. Clone or download the project.
2. Install dependencies:

   ```bash
   pip install numpy matplotlib pandas scipy
   ```

3. Run app:

   ```bash
   python -m app.gui
   ```

## Simulation Model

### System Description

The cafeteria operates during a 90-minute peak period (11:30 to 13:00). Customers arrive in groups and follow one of three routes through service points before paying at a cashier.

### Arrival Process

- **Interarrival Time**: Groups arrive with exponentially distributed interarrival times (default mean: 30 seconds)
- **Group Size**: Sampled from {1, 2, 3, 4} with probabilities {0.5, 0.3, 0.1, 0.1}
- **Individual Behavior**: Each group member independently selects a route

### Service Points

1. **Hot Food Service**

   - Single server
   - Service time: Uniform(50, 120) seconds
   - FIFO queue discipline
2. **Cold Food Service**

   - Single server
   - Service time: Uniform(60, 180) seconds
   - FIFO queue discipline
3. **Drink Station**

   - Self-service (infinite capacity, no queue)
   - Service time: Uniform(5, 20) seconds
4. **Cashier Bank**

   - Multiple servers (default: 2)
   - Each cashier has separate FIFO queue
   - Customers select shortest queue upon arrival
   - Service time depends on customer's route:
     - Visited hot: base + Uniform(20, 40) seconds
     - Visited cold: base + Uniform(5, 15) seconds
     - Drink only: base + Uniform(5, 10) seconds

### Customer Routes

- **Route A** (50%): Hot → Drink → Cashier
- **Route B** (40%): Cold → Drink → Cashier
- **Route C** (10%): Drink → Cashier (no food)

## Statistics Collected

### System-Level Metrics

- Maximum number of customers in system (instantaneous peak)
- Time-average number of customers in system
- Maximum total queue length across all queues
- Time-average total queue length (computed using area-under-curve method)

### Per-Queue Metrics

For each queue (hot, cold, cashier_0, cashier_1, ...):

- Maximum queue length
- Time-average queue length
- Average waiting time
- Maximum waiting time
- Waiting time distribution (percentiles)

### Per-Route Metrics

For each route (A, B, C):

- Number of customers following route
- Average total waiting time per customer
- Maximum total waiting time
- Standard deviation and percentiles

### Server Utilization

- Utilization (fraction of time busy)
- Total busy time
- Average service time

### Aggregation Across Replications

All metrics are aggregated across N replications providing:

- Mean
- Standard deviation
- Min/Max values
- Confidence intervals (95% by default)

## Configuration Parameters

Key parameters (all times in seconds):

| Parameter         | Description                           | Default           |
| ----------------- | ------------------------------------- | ----------------- |
| simulation_length | Total simulation time                 | 5400 (90 min)     |
| warmup_time       | Warmup period before stats collection | 0                 |
| mean_interarrival | Mean time between group arrivals      | 30                |
| group_size_probs  | Probabilities for sizes [1,2,3,4]     | [0.5,0.3,0.1,0.1] |
| route_probs       | Probabilities for routes [A,B,C]      | [0.5,0.4,0.1]     |
| num_cashiers      | Number of cashier servers             | 2                 |
| master_seed       | Random seed for reproducibility       | 42                |

See `config.py` for all available parameters including service time ranges.

## Visualizations

The system generates publication-quality plots:

1. **Time Series Plots**

   - Queue lengths over time (with mean ± std ribbons)
   - System occupancy over time
   - Individual queue evolution
2. **Distribution Plots**

   - Waiting time histograms by route
   - Waiting time boxplots
   - Service time distributions
3. **Comparison Charts**

   - Bar charts comparing queue metrics
   - Route performance comparison
   - Server utilization
4. **Summary Dashboard**

   - Multi-panel figure with key metrics
   - Quick overview of experiment results
   - Ready for publication/presentation

## Output Files

When exporting results, the following files are created:

- `config.json`: Experiment configuration
- `results.csv`: Aggregated statistics (mean, std, min, max)
- `results_detailed.csv`: Per-replication detailed results
- `results.json`: Machine-readable results
- `customers.csv`: Individual customer journey data
- `summary.txt`: Human-readable summary report
- `*.png`: Visualization files
