"""
Entity definitions for cafeteria simulation.

Defines Customer, Group, and Route dataclasses representing the main entities
in the simulation system.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional


class RouteType(Enum):
    """Enumeration of possible customer routes through the cafeteria."""

    ROUTE_A = "A"  # hot → drink → cashier
    ROUTE_B = "B"  # cold → drink → cashier
    ROUTE_C = "C"  # drink → cashier


@dataclass
class Route:
    """
    Represents a customer's path through service points.

    Attributes:
        route_type: The route identifier (A, B, or C)
        visit_hot: Whether customer visits hot service
        visit_cold: Whether customer visits cold service
        visit_drink: Whether customer visits drink station
        visit_cashier: Whether customer visits cashier (always True)
    """

    route_type: RouteType
    visit_hot: bool = False
    visit_cold: bool = False
    visit_drink: bool = True
    visit_cashier: bool = True

    @staticmethod
    def create_route_a() -> "Route":
        """Create Route A: hot → drink → cashier."""
        return Route(
            RouteType.ROUTE_A,
            visit_hot=True,
            visit_cold=False,
            visit_drink=True,
            visit_cashier=True,
        )

    @staticmethod
    def create_route_b() -> "Route":
        """Create Route B: cold → drink → cashier."""
        return Route(
            RouteType.ROUTE_B,
            visit_hot=False,
            visit_cold=True,
            visit_drink=True,
            visit_cashier=True,
        )

    @staticmethod
    def create_route_c() -> "Route":
        """Create Route C: drink → cashier."""
        return Route(
            RouteType.ROUTE_C,
            visit_hot=False,
            visit_cold=False,
            visit_drink=True,
            visit_cashier=True,
        )


@dataclass
class Customer:
    """
    Represents a single customer in the cafeteria.

    Tracks the customer's journey through the system including arrival times,
    service times, waiting times, and routing information.

    Attributes:
        customer_id: Unique identifier
        group_id: ID of the group this customer belongs to
        arrival_time: Time customer arrived at cafeteria
        route: Customer's selected route through service points
        hot_arrival_time: Time arrived at hot service queue (None if not visited)
        hot_service_start: Time hot service started
        hot_service_end: Time hot service ended
        cold_arrival_time: Time arrived at cold service queue
        cold_service_start: Time cold service started
        cold_service_end: Time cold service ended
        drink_arrival_time: Time arrived at drink station
        drink_service_end: Time finished at drink station
        cashier_arrival_time: Time arrived at cashier queue
        cashier_service_start: Time cashier service started
        cashier_service_end: Time finished and left system
        cashier_id: Which cashier served this customer
    """

    customer_id: int
    group_id: int
    arrival_time: float
    route: Route

    # Hot service timestamps
    hot_arrival_time: Optional[float] = None
    hot_service_start: Optional[float] = None
    hot_service_end: Optional[float] = None

    # Cold service timestamps
    cold_arrival_time: Optional[float] = None
    cold_service_start: Optional[float] = None
    cold_service_end: Optional[float] = None

    # Drink station timestamps
    drink_arrival_time: Optional[float] = None
    drink_service_end: Optional[float] = None

    # Cashier timestamps
    cashier_arrival_time: Optional[float] = None
    cashier_service_start: Optional[float] = None
    cashier_service_end: Optional[float] = None
    cashier_id: Optional[int] = None

    def get_hot_waiting_time(self) -> float:
        """Calculate waiting time at hot service (0 if not visited)."""
        if self.hot_arrival_time is None or self.hot_service_start is None:
            return 0.0
        return self.hot_service_start - self.hot_arrival_time

    def get_cold_waiting_time(self) -> float:
        """Calculate waiting time at cold service (0 if not visited)."""
        if self.cold_arrival_time is None or self.cold_service_start is None:
            return 0.0
        return self.cold_service_start - self.cold_arrival_time

    def get_cashier_waiting_time(self) -> float:
        """Calculate waiting time at cashier."""
        if self.cashier_arrival_time is None or self.cashier_service_start is None:
            return 0.0
        return self.cashier_service_start - self.cashier_arrival_time

    def get_total_waiting_time(self) -> float:
        """Calculate total waiting time across all queues."""
        return (
            self.get_hot_waiting_time()
            + self.get_cold_waiting_time()
            + self.get_cashier_waiting_time()
        )

    def get_total_time_in_system(self) -> float:
        """Calculate total time from arrival to departure."""
        if self.cashier_service_end is None:
            return 0.0
        return self.cashier_service_end - self.arrival_time

    def is_complete(self) -> bool:
        """Check if customer has finished their journey."""
        return self.cashier_service_end is not None


@dataclass
class Group:
    """
    Represents a group of customers arriving together.

    Attributes:
        group_id: Unique group identifier
        arrival_time: Time the group arrived
        size: Number of customers in the group
        customers: List of Customer objects in this group
    """

    group_id: int
    arrival_time: float
    size: int
    customers: List[Customer] = field(default_factory=list)

    def __post_init__(self):
        """Validate group size."""
        assert 1 <= self.size <= 4, "Group size must be between 1 and 4"
