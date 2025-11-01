"""
Main cafeteria simulation module.

Orchestrates the discrete-event simulation of the university cafeteria,
managing arrivals, service points, routing, and statistics collection.
"""

import numpy as np
from typing import Dict
from app.config import SimulationConfig
from app.engine import SimulationEngine, EventType
from app.entities import Customer, Group, Route, RouteType
from app.servers import HotServicePoint, ColdServicePoint, DrinkStation, CashierBank
from app.queues import QueueMonitor
from app.stats import StatsCollector, ReplicationStats


class CafeteriaSimulation:
    """
    Main simulation class for the university cafeteria.

    Implements the discrete-event simulation logic including group arrivals,
    customer routing, service point interactions, and statistics collection.
    """

    def __init__(self, config: SimulationConfig, replication_id: int = 0):
        """
        Initialize cafeteria simulation.

        Args:
            config: Simulation configuration parameters
            replication_id: Unique ID for this replication (for seeding)
        """
        self.config = config
        self.replication_id = replication_id

        # Initialize random number generator with deterministic seed
        seed = config.master_seed + replication_id
        self.rng = np.random.Generator(np.random.PCG64(seed))

        # Initialize simulation engine
        self.engine = SimulationEngine(self._handle_queue_sample)

        # Initialize service points
        self.hot_service = HotServicePoint(
            self.rng, self.config.hot_service_processes, self.config.hot_service_range
        )
        self.cold_service = ColdServicePoint(
            self.rng, self.config.cold_service_processes, self.config.cold_service_range
        )
        self.drink_station = DrinkStation(self.rng, self.config.drink_service_range)
        self.cashier_bank = CashierBank(
            self.config.num_cashiers,
            self.rng,
            base_overhead=self.config.cashier_base_overhead,
            hot_range=self.config.cashier_hot_range,
            cold_range=self.config.cashier_cold_range,
            drink_only_range=self.config.cashier_drink_only_range,
        )

        # Initialize queue monitor
        self.queue_monitor = QueueMonitor()
        self.queue_monitor.register_queue(self.hot_service.queue)
        self.queue_monitor.register_queue(self.cold_service.queue)
        for cashier in self.cashier_bank.get_all_cashiers():
            self.queue_monitor.register_queue(cashier.queue)

        # Initialize statistics collector
        self.stats_collector = StatsCollector(
            replication_id, config.simulation_length, config.warmup_time
        )

        # Tracking
        self.next_customer_id = 0
        self.next_group_id = 0
        self.customers_in_system: Dict[int, Customer] = {}

        # Register event handlers
        self._register_event_handlers()

    def _register_event_handlers(self):
        """Register callback functions for all event types."""
        self.engine.register_handler(
            EventType.ARRIVAL_GROUP, self._handle_group_arrival
        )
        self.engine.register_handler(EventType.ARRIVAL_TO_HOT, self._handle_hot_arrival)
        self.engine.register_handler(
            EventType.SERVICE_START_HOT, self._handle_hot_service_start
        )
        self.engine.register_handler(
            EventType.SERVICE_END_HOT, self._handle_hot_service_end
        )
        self.engine.register_handler(
            EventType.ARRIVAL_TO_COLD, self._handle_cold_arrival
        )
        self.engine.register_handler(
            EventType.SERVICE_START_COLD, self._handle_cold_service_start
        )
        self.engine.register_handler(
            EventType.SERVICE_END_COLD, self._handle_cold_service_end
        )
        self.engine.register_handler(
            EventType.ARRIVAL_TO_DRINK, self._handle_drink_arrival
        )
        self.engine.register_handler(
            EventType.DRINK_COMPLETE, self._handle_drink_complete
        )
        self.engine.register_handler(
            EventType.ARRIVAL_TO_CASHIER, self._handle_cashier_arrival
        )
        self.engine.register_handler(
            EventType.SERVICE_START_CASHIER, self._handle_cashier_service_start
        )
        self.engine.register_handler(
            EventType.SERVICE_END_CASHIER, self._handle_cashier_service_end
        )

    def run(self) -> ReplicationStats:
        """
        Run the simulation and return statistics.

        Returns:
            ReplicationStats object with collected metrics
        """
        self.stats_collector.num_cachiers = self.config.num_cashiers

        # Schedule first group arrival
        first_arrival_time = self.rng.exponential(self.config.mean_interarrival)
        self.engine.schedule_event(first_arrival_time, EventType.ARRIVAL_GROUP)
        self.engine.run(until=self.config.simulation_length)

        # Finalize statistics
        servers_dict = {
            "hot_service": self.hot_service,
            "cold_service": self.cold_service,
            "drink_station": self.drink_station,
        }
        for cashier in self.cashier_bank.get_all_cashiers():
            servers_dict[cashier.name] = cashier

        self.stats_collector.finalize(
            self.queue_monitor, servers_dict, self.engine.current_time
        )

        return self.stats_collector.stats

    def _handle_queue_sample(self, time: float):
        """Take a snapshot of all queue lengths."""

        if time < self.config.warmup_time:
            return

        queue_lengths = {}
        for name, queue in self.queue_monitor.queues.items():
            queue_lengths[name] = queue.length()

        self.stats_collector.take_system_snapshot(time, queue_lengths)

    def _handle_group_arrival(self, event):
        """Handle arrival of a group of customers."""
        current_time = event.time

        # Generate group size
        group_size = self.rng.choice([1, 2, 3, 4], p=self.config.group_size_probs)

        # Create group
        group = Group(
            group_id=self.next_group_id, arrival_time=current_time, size=group_size
        )
        self.next_group_id += 1

        # Create customers in the group
        for _ in range(group_size):
            # Select route for this customer
            route = self._select_route()

            customer = Customer(
                customer_id=self.next_customer_id,
                group_id=group.group_id,
                arrival_time=current_time,
                route=route,
            )
            self.next_customer_id += 1
            group.customers.append(customer)

            # Track customer in system
            self.customers_in_system[customer.customer_id] = customer
            self.stats_collector.update_system_count(current_time, +1)

            # Route customer to first service point
            self._route_customer_to_first_service(customer, current_time)

        # Schedule next group arrival (if before simulation end)
        next_arrival = current_time + self.rng.exponential(
            self.config.mean_interarrival
        )
        if next_arrival < self.config.simulation_length:
            self.engine.schedule_event(next_arrival, EventType.ARRIVAL_GROUP)

        # Start collecting stats after warmup
        if (
            current_time >= self.config.warmup_time
            and not self.stats_collector._collecting
        ):
            self.stats_collector.start_collecting()

    def _select_route(self) -> Route:
        """Select a route for a customer based on probabilities."""
        route_choice = self.rng.choice([0, 1, 2], p=self.config.route_probs)

        if route_choice == 0:
            return Route.create_route_a()
        elif route_choice == 1:
            return Route.create_route_b()
        else:
            return Route.create_route_c()

    def _route_customer_to_first_service(self, customer: Customer, current_time: float):
        """Route customer to their first service point based on route."""
        if customer.route.visit_hot:
            self.engine.schedule_event(current_time, EventType.ARRIVAL_TO_HOT, customer)
        elif customer.route.visit_cold:
            self.engine.schedule_event(
                current_time, EventType.ARRIVAL_TO_COLD, customer
            )
        else:
            # Route C: go directly to drink
            self.engine.schedule_event(
                current_time, EventType.ARRIVAL_TO_DRINK, customer
            )

    # Hot service handlers
    def _handle_hot_arrival(self, event):
        """Handle customer arrival at hot service."""
        customer = event.data
        current_time = event.time
        customer.hot_arrival_time = current_time

        # Add to queue
        self.hot_service.queue.enqueue(customer, current_time)

        # Try to start service if server is free
        if self.hot_service.can_serve_immediately():
            self.engine.schedule_event(current_time, EventType.SERVICE_START_HOT)

    def _handle_hot_service_start(self, event):
        """Start service at hot service point."""
        current_time = event.time

        if self.hot_service.queue.is_empty():
            return

        customer = self.hot_service.queue.dequeue(current_time)
        customer.hot_service_start = current_time

        service_time, process = self.hot_service.start_service(customer, current_time)
        end_time = current_time + service_time

        self.engine.schedule_event(
            end_time,
            EventType.SERVICE_END_HOT,
            {"customer": customer, "process": process},
        )

    def _handle_hot_service_end(self, event):
        """Complete service at hot service point."""
        data = event.data
        customer = data["customer"]
        process = data["process"]
        current_time = event.time
        customer.hot_service_end = current_time

        self.hot_service.end_service(process, current_time)

        # Try to serve next customer
        if not self.hot_service.queue.is_empty():
            self.engine.schedule_event(current_time, EventType.SERVICE_START_HOT)

        # Route customer to drink station
        self.engine.schedule_event(current_time, EventType.ARRIVAL_TO_DRINK, customer)

    # Cold service handlers
    def _handle_cold_arrival(self, event):
        """Handle customer arrival at cold service."""
        customer = event.data
        current_time = event.time
        customer.cold_arrival_time = current_time

        self.cold_service.queue.enqueue(customer, current_time)

        if self.cold_service.can_serve_immediately():
            self.engine.schedule_event(current_time, EventType.SERVICE_START_COLD)

    def _handle_cold_service_start(self, event):
        """Start service at cold service point."""
        current_time = event.time

        if self.cold_service.queue.is_empty():
            return

        customer = self.cold_service.queue.dequeue(current_time)
        customer.cold_service_start = current_time

        service_time, process = self.cold_service.start_service(customer, current_time)
        end_time = current_time + service_time

        self.engine.schedule_event(
            end_time,
            EventType.SERVICE_END_COLD,
            {"customer": customer, "process": process},
        )

    def _handle_cold_service_end(self, event):
        """Complete service at cold service point."""
        data = event.data
        customer = data["customer"]
        process = data["process"]
        current_time = event.time
        customer.cold_service_end = current_time

        self.cold_service.end_service(process, current_time)

        if not self.cold_service.queue.is_empty():
            self.engine.schedule_event(current_time, EventType.SERVICE_START_COLD)

        # Route to drink station
        self.engine.schedule_event(current_time, EventType.ARRIVAL_TO_DRINK, customer)

    # Drink station handlers
    def _handle_drink_arrival(self, event):
        """Handle customer arrival at drink station (no queue)."""
        customer = event.data
        current_time = event.time
        customer.drink_arrival_time = current_time

        # Drink station has infinite capacity - serve immediately
        service_time = self.drink_station.generate_service_time(customer)
        end_time = current_time + service_time

        self.engine.schedule_event(end_time, EventType.DRINK_COMPLETE, customer)

    def _handle_drink_complete(self, event):
        """Complete drink service."""
        customer = event.data
        current_time = event.time
        customer.drink_service_end = current_time

        # Route to cashier
        self.engine.schedule_event(current_time, EventType.ARRIVAL_TO_CASHIER, customer)

    # Cashier handlers
    def _handle_cashier_arrival(self, event):
        """Handle customer arrival at cashier bank."""
        customer = event.data
        current_time = event.time
        customer.cashier_arrival_time = current_time

        # Select shortest queue
        cashier = self.cashier_bank.select_shortest_queue()
        customer.cashier_id = cashier.cashier_id

        cashier.queue.enqueue(customer, current_time)

        if cashier.can_serve_immediately():
            self.engine.schedule_event(
                current_time, EventType.SERVICE_START_CASHIER, cashier
            )

    def _handle_cashier_service_start(self, event):
        """Start service at a cashier."""
        cashier = event.data
        current_time = event.time

        if cashier.queue.is_empty():
            return

        customer = cashier.queue.dequeue(current_time)
        customer.cashier_service_start = current_time

        service_time, process = cashier.start_service(customer, current_time)
        end_time = current_time + service_time

        self.engine.schedule_event(
            end_time,
            EventType.SERVICE_END_CASHIER,
            {"cashier": cashier, "customer": customer, "process": process},
        )

    def _handle_cashier_service_end(self, event):
        """Complete service at cashier (customer leaves system)."""
        data = event.data
        cashier = data["cashier"]
        customer = data["customer"]
        process = data["process"]
        current_time = event.time
        customer.cashier_service_end = current_time

        cashier.end_service(process, current_time)

        # Customer leaves system
        self.stats_collector.update_system_count(current_time, -1)
        self.stats_collector.add_completed_customer(customer)
        del self.customers_in_system[customer.customer_id]

        # Try to serve next customer
        if not cashier.queue.is_empty():
            self.engine.schedule_event(
                current_time, EventType.SERVICE_START_CASHIER, cashier
            )


def run_single_replication(
    config: SimulationConfig, replication_id: int
) -> ReplicationStats:
    """
    Run a single simulation replication.

    Args:
        config: Simulation configuration
        replication_id: Unique replication identifier

    Returns:
        ReplicationStats object with results
    """
    sim = CafeteriaSimulation(config, replication_id)
    return sim.run()
