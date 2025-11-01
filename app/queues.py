"""
Queue management and monitoring for the cafeteria simulation.

Implements FIFO queues with comprehensive statistics tracking including
time-weighted averages for queue length.
"""

from collections import deque
from dataclasses import dataclass, field
from typing import List, Optional
from app.entities import Customer


@dataclass
class QueueStats:
    """
    Statistics collected for a single queue during simulation.

    Tracks both instantaneous measurements and time-weighted averages.
    """

    queue_name: str
    total_arrivals: int = 0
    total_departures: int = 0
    max_length: int = 0
    waiting_times: List[float] = field(default_factory=list)

    # For time-weighted average queue length
    area_under_curve: float = 0.0  # Integral of queue length over time
    last_change_time: float = 0.0
    last_length: int = 0

    def update_time_average(self, current_time: float, new_length: int):
        """
        Update the time-weighted average calculation.

        Called whenever queue length changes.

        Args:
            current_time: Current simulation time
            new_length: New queue length after the change
        """
        time_delta = current_time - self.last_change_time
        self.area_under_curve += self.last_length * time_delta
        self.last_change_time = current_time
        self.last_length = new_length

        if new_length > self.max_length:
            self.max_length = new_length

    def get_time_average_length(self, simulation_end_time: float) -> float:
        """
        Calculate time-weighted average queue length.

        Args:
            simulation_end_time: End time of simulation

        Returns:
            Average queue length over the simulation period
        """
        # Add final period
        time_delta = simulation_end_time - self.last_change_time
        total_area = self.area_under_curve + self.last_length * time_delta

        if simulation_end_time > 0:
            return total_area / simulation_end_time
        return 0.0

    def get_average_waiting_time(self) -> float:
        """Calculate average waiting time for customers in this queue."""
        if len(self.waiting_times) > 0:
            return sum(self.waiting_times) / len(self.waiting_times)
        return 0.0

    def get_max_waiting_time(self) -> float:
        """Get maximum waiting time observed in this queue."""
        if len(self.waiting_times) > 0:
            return max(self.waiting_times)
        return 0.0


class Queue:
    """
    FIFO queue for customers with comprehensive statistics tracking.

    Maintains queue discipline and tracks detailed statistics including
    time-weighted metrics.
    """

    def __init__(self, name: str):
        """
        Initialize queue.

        Args:
            name: Human-readable queue identifier
        """
        self.name = name
        self._queue: deque[Customer] = deque()
        self.stats = QueueStats(queue_name=name)
        self._arrival_times: dict[int, float] = {}  # customer_id -> arrival_time

    def enqueue(self, customer: Customer, current_time: float):
        """
        Add customer to the queue.

        Args:
            customer: Customer to add
            current_time: Current simulation time
        """
        self._queue.append(customer)
        self._arrival_times[customer.customer_id] = current_time
        self.stats.total_arrivals += 1
        self.stats.update_time_average(current_time, len(self._queue))

    def dequeue(self, current_time: float) -> Optional[Customer]:
        """
        Remove and return the first customer in queue.

        Args:
            current_time: Current simulation time

        Returns:
            Customer object or None if queue is empty
        """
        if not self._queue:
            return None

        customer = self._queue.popleft()
        self.stats.total_departures += 1

        # Record waiting time
        arrival_time = self._arrival_times.pop(customer.customer_id, current_time)
        waiting_time = current_time - arrival_time
        self.stats.waiting_times.append(waiting_time)

        self.stats.update_time_average(current_time, len(self._queue))

        return customer

    def peek(self) -> Optional[Customer]:
        """
        View the first customer without removing them.

        Returns:
            Customer object or None if queue is empty
        """
        if self._queue:
            return self._queue[0]
        return None

    def is_empty(self) -> bool:
        """Check if queue is empty."""
        return len(self._queue) == 0

    def length(self) -> int:
        """Get current queue length."""
        return len(self._queue)

    def get_waiting_time(self, customer_id: int, current_time: float) -> float:
        """
        Calculate current waiting time for a customer in queue.

        Args:
            customer_id: ID of customer
            current_time: Current simulation time

        Returns:
            Waiting time in seconds
        """
        if customer_id in self._arrival_times:
            return current_time - self._arrival_times[customer_id]
        return 0.0


class QueueMonitor:
    """
    Monitors all queues in the system and aggregates statistics.

    Provides centralized access to queue metrics and sampling capabilities.
    """

    def __init__(self):
        """Initialize queue monitor."""
        self.queues: dict[str, Queue] = {}
        self.samples: List[dict] = []  # Time-series samples

    def register_queue(self, queue: Queue):
        """
        Register a queue for monitoring.

        Args:
            queue: Queue object to monitor
        """
        self.queues[queue.name] = queue

    def take_snapshot(self, current_time: float):
        """
        Record current state of all queues.

        Args:
            current_time: Current simulation time
        """
        snapshot = {"time": current_time}
        total_length = 0

        for name, queue in self.queues.items():
            length = queue.length()
            snapshot[name] = length
            total_length += length

        snapshot["total"] = total_length
        self.samples.append(snapshot)

    def get_total_max_length(self) -> int:
        """Get maximum total queue length across all queues."""
        max_length = 0
        for queue in self.queues.values():
            max_length = max(max_length, queue.stats.max_length)
        return max_length

    def get_combined_max_length(self) -> int:
        """Get maximum simultaneous queue length across all queues."""
        if not self.samples:
            return 0
        return max(sample["total"] for sample in self.samples)

    def get_average_total_length(self, simulation_end_time: float) -> float:
        """
        Calculate time-weighted average of total queue length.

        Args:
            simulation_end_time: End time of simulation

        Returns:
            Average total queue length
        """
        return sum(
            q.stats.get_time_average_length(simulation_end_time)
            for q in self.queues.values()
        )

    def get_all_waiting_times(self) -> List[float]:
        """Get all waiting times from all queues."""
        all_times = []
        for queue in self.queues.values():
            all_times.extend(queue.stats.waiting_times)
        return all_times
