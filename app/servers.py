"""
Service point implementations for the cafeteria simulation.

Defines base Server class and concrete implementations for Hot, Cold, Drink,
and Cashier service points with appropriate queueing and service time logic.
"""

from abc import ABC, abstractmethod
import sys
from typing import Optional, Tuple
import numpy as np
from app.entities import Customer
from app.queues import Queue


class Server(ABC):
    """
    Abstract base class for all service points.

    Defines common interface for service points including queue management,
    service timing, and utilization tracking.
    """

    def __init__(self, name: str, rng: np.random.Generator, processes: int = 1):
        """
        Initialize server.

        Args:
            name: Server identifier
            rng: Random number generator for service times
        """
        self.name = name
        self.rng = rng
        self.queue = Queue(name)
        self.processes = processes
        self.busy_processes = 0
        self.current_customers: list[Optional[Customer]] = [None] * processes
        self.last_service_start_times: list[float] = [0.0] * processes

        self.total_busy_time = 0.0
        self.service_times: list[float] = []

    @abstractmethod
    def generate_service_time(self, customer: Customer) -> float:
        """
        Generate service time for a customer.

        Args:
            customer: Customer being served

        Returns:
            Service time in seconds
        """
        pass

    def can_serve_immediately(self) -> bool:
        """Check if server can start serving a customer immediately."""
        return self.busy_processes < self.processes

    def start_service(self, customer: Customer, current_time: float) -> Tuple[float, int]:
        """
        Begin serving a customer.

        Args:
            customer: Customer to serve
            current_time: Current simulation time

        Returns:
            Service time duration
        """
        if not self.can_serve_immediately():
            raise RuntimeError("No available process to serve customer immediately.")

        process_index = self.current_customers.index(None)

        self.current_customers[process_index] = customer
        self.last_service_start_times[process_index] = current_time
        self.busy_processes += 1

        service_time = self.generate_service_time(customer)
        self.service_times.append(service_time)

        return service_time, process_index

    def end_service(self, process_index: int, current_time: float) -> Customer:
        """
        Complete service for current customer.

        Args:
            current_time: Current simulation time

        Returns:
            Customer who was served
        """
        customer = self.current_customers[process_index]
        if customer is None:
            raise RuntimeError(f"Process {process_index} is not serving any customer.")

        # Track busy time
        service_duration = current_time - self.last_service_start_times[process_index]
        self.total_busy_time += service_duration

        # Free the process
        self.current_customers[process_index] = None
        self.last_service_start_times[process_index] = 0.0
        self.busy_processes -= 1

        return customer

    def get_utilization(self, simulation_time: float) -> float:
        """
        Calculate server utilization.

        Args:
            simulation_time: Total simulation time

        Returns:
            Utilization as fraction of time server was busy
        """
        if simulation_time > 0 and self.processes > 0:
            return self.total_busy_time / (simulation_time * self.processes)

        return 0.0

    def get_average_service_time(self) -> float:
        """Calculate average service time."""
        if len(self.service_times) > 0:
            return sum(self.service_times) / len(self.service_times)

        return 0.0


class HotServicePoint(Server):
    """
    Hot food service point with single server and uniform service time.
    """

    def __init__(
        self,
        rng: np.random.Generator,
        processes: int = 1,
        service_range: Tuple[float, float] = (50.0, 120.0),
    ):
        """
        Initialize hot service point.

        Args:
            rng: Random number generator
            service_range: (min, max) service time range in seconds
        """
        super().__init__("hot_service", rng, processes)
        self.service_range = service_range

    def generate_service_time(self, customer: Customer) -> float:
        """Generate uniform service time for hot food."""
        return self.rng.uniform(self.service_range[0], self.service_range[1])


class ColdServicePoint(Server):
    """
    Cold food service point with single server and uniform service time.
    """

    def __init__(
        self,
        rng: np.random.Generator,
        processes: int = 1,
        service_range: Tuple[float, float] = (60.0, 180.0),
    ):
        """
        Initialize cold service point.

        Args:
            rng: Random number generator
            service_range: (min, max) service time range in seconds
        """
        super().__init__("cold_service", rng, processes)
        self.service_range = service_range

    def generate_service_time(self, customer: Customer) -> float:
        """Generate uniform service time for cold food."""
        return self.rng.uniform(self.service_range[0], self.service_range[1])


class DrinkStation(Server):
    """
    Self-service drink station with infinite capacity (no queueing).

    Customers never wait at the drink station but still spend service time.
    """

    def __init__(
        self, rng: np.random.Generator, service_range: Tuple[float, float] = (5.0, 20.0)
    ):
        """
        Initialize drink station.

        Args:
            rng: Random number generator
            service_range: (min, max) service time range in seconds
        """
        super().__init__("drink_station", rng, 999)
        self.service_range = service_range

    def generate_service_time(self, customer: Customer) -> float:
        """Generate uniform service time for getting a drink."""
        return self.rng.uniform(self.service_range[0], self.service_range[1])


class Cashier(Server):
    """
    Cashier service point with service time dependent on customer's route.

    Service time includes base overhead plus additional time based on
    which food service points the customer visited.
    """

    def __init__(
        self,
        cashier_id: int,
        rng: np.random.Generator,
        base_overhead: float = 0.0,
        hot_range: Tuple[float, float] = (20.0, 40.0),
        cold_range: Tuple[float, float] = (5.0, 15.0),
        drink_only_range: Tuple[float, float] = (5.0, 10.0),
    ):
        """
        Initialize cashier.

        Args:
            cashier_id: Unique cashier identifier
            rng: Random number generator
            base_overhead: Fixed service overhead (seconds)
            hot_range: (min, max) added time if customer visited hot (seconds)
            cold_range: (min, max) added time if customer visited cold (seconds)
            drink_only_range: (min, max) time for drink-only customers (seconds)
        """
        super().__init__(f"cashier_{cashier_id}", rng)
        self.cashier_id = cashier_id
        self.base_overhead = base_overhead
        self.hot_range = hot_range
        self.cold_range = cold_range
        self.drink_only_range = drink_only_range

    def generate_service_time(self, customer: Customer) -> float:
        """
        Generate cashier service time based on customer's route.

        Service time logic:
        - If visited hot: base + Uniform(hot_range)
        - If visited cold: base + Uniform(cold_range)
        - If only drink: base + Uniform(drink_only_range)
        - Priority: hot/cold over drink (can't add both)

        Args:
            customer: Customer being served

        Returns:
            Total cashier service time
        """
        service_time = self.base_overhead

        if customer.route.visit_hot:
            service_time += self.rng.uniform(self.hot_range[0], self.hot_range[1])

        if customer.route.visit_cold:
            service_time += self.rng.uniform(self.cold_range[0], self.cold_range[1])

        if customer.route.visit_drink:
            service_time += self.rng.uniform(
                self.drink_only_range[0], self.drink_only_range[1]
            )

        return service_time


class CashierBank:
    """
    Manages multiple cashiers with separate queues.

    Implements shortest-queue routing policy for arriving customers.
    """

    def __init__(self, num_cashiers: int, rng: np.random.Generator, **kwargs):
        """
        Initialize bank of cashiers.

        Args:
            num_cashiers: Number of cashier servers
            rng: Random number generator
            **kwargs: Additional parameters passed to Cashier constructor
        """
        self.cashiers = [Cashier(i, rng, **kwargs) for i in range(1, num_cashiers + 1)]
        self.num_cashiers = num_cashiers

    def select_shortest_queue(self) -> Cashier:
        """
        Select cashier with shortest queue.

        Ties are broken by selecting the cashier with lowest ID.

        Returns:
            Cashier with shortest queue
        """
        min_length = float("inf")
        selected_cashier = self.cashiers[0]

        for cashier in self.cashiers:
            queue_length = cashier.queue.length()
            if queue_length < min_length:
                min_length = queue_length
                selected_cashier = cashier

        return selected_cashier

    def get_all_cashiers(self) -> list[Cashier]:
        """Return list of all cashiers."""
        return self.cashiers
