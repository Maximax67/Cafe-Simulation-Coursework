"""
Discrete-event simulation engine.

Implements the core event calendar and event processing loop using heapq
for efficient event scheduling.
"""

import heapq
from dataclasses import dataclass, field
from typing import Any, Callable, List, Optional
from enum import Enum, auto


class EventType(Enum):
    """Enumeration of all possible event types in the simulation."""

    ARRIVAL_GROUP = auto()
    ARRIVAL_TO_HOT = auto()
    SERVICE_START_HOT = auto()
    SERVICE_END_HOT = auto()
    ARRIVAL_TO_COLD = auto()
    SERVICE_START_COLD = auto()
    SERVICE_END_COLD = auto()
    ARRIVAL_TO_DRINK = auto()
    DRINK_COMPLETE = auto()
    ARRIVAL_TO_CASHIER = auto()
    SERVICE_START_CASHIER = auto()
    SERVICE_END_CASHIER = auto()


@dataclass
class Event:
    """
    Represents a discrete event in the simulation.

    Events are ordered by time (earlier events have priority).
    For events at the same time, tie-breaking is done by event_id.

    Attributes:
        time: Scheduled time for the event
        event_type: Type of event
        data: Additional data payload for the event (not used in ordering)
        event_id: Unique identifier for tie-breaking (not used in ordering)
    """

    time: float
    event_id: int
    event_type: EventType
    data: Any = None

    def __lt__(self, other):
        if self.time != other.time:
            return self.time < other.time

        return self.event_id > other.event_id


class EventQueue:
    """
    Priority queue for managing future events.

    Uses heapq for O(log n) insertion and O(log n) removal of minimum element.
    Maintains event ordering by time and provides event ID generation.
    """

    def __init__(self):
        """Initialize empty event queue."""
        self._heap: List[Event] = []
        self._next_event_id: int = 0

    def schedule(self, time: float, event_type: EventType, data: Any = None) -> Event:
        """
        Schedule a new event.

        Args:
            time: Time at which event should occur
            event_type: Type of event
            data: Optional data payload

        Returns:
            The created Event object
        """
        event = Event(
            time=time, event_id=self._next_event_id, event_type=event_type, data=data
        )
        self._next_event_id += 1
        heapq.heappush(self._heap, event)
        return event

    def get_next(self) -> Optional[Event]:
        """
        Remove and return the next event (earliest time).

        Returns:
            Next event or None if queue is empty
        """
        if self._heap:
            return heapq.heappop(self._heap)
        return None

    def peek_next(self) -> Optional[Event]:
        """
        View the next event without removing it.

        Returns:
            Next event or None if queue is empty
        """
        if self._heap:
            return self._heap[0]
        return None

    def is_empty(self) -> bool:
        """Check if event queue is empty."""
        return len(self._heap) == 0

    def size(self) -> int:
        """Return number of events in queue."""
        return len(self._heap)

    def clear(self):
        """Remove all events from queue."""
        self._heap.clear()
        self._next_event_id = 0


class SimulationEngine:
    """
    Main discrete-event simulation engine.

    Manages the event queue, current simulation time, and event processing loop.
    Uses callback pattern to delegate event handling to domain-specific handlers.
    """

    def __init__(self, statistic_handler):
        """Initialize simulation engine."""
        self.event_queue = EventQueue()
        self.current_time: float = 0.0
        self._event_handlers: dict[EventType, Callable] = {}
        self._statistic_handler = statistic_handler
        self._running: bool = False
        self._paused: bool = False

    def register_handler(self, event_type: EventType, handler: Callable[[Event], None]):
        """
        Register a callback function for a specific event type.

        Args:
            event_type: Type of event to handle
            handler: Callback function that takes an Event as argument
        """
        self._event_handlers[event_type] = handler

    def schedule_event(
        self, time: float, event_type: EventType, data: Any = None
    ) -> Event:
        """
        Schedule a new event.

        Args:
            time: Absolute simulation time for event
            event_type: Type of event
            data: Optional data payload

        Returns:
            Created Event object
        """
        return self.event_queue.schedule(time, event_type, data)

    def run(self, until: Optional[float] = None, max_events: Optional[int] = None):
        """
        Run the simulation until stopping condition is met.

        Args:
            until: Stop when simulation time reaches this value (optional)
            max_events: Stop after processing this many events (optional)
        """
        self._running = True
        self._paused = False
        events_processed = 0

        while self._running and not self.event_queue.is_empty():
            if self._paused:
                break

            # Get next event
            event = self.event_queue.get_next()
            if event is None:
                break

            # Check time limit
            if until is not None and event.time > until:
                self._statistic_handler(until)
                break

            # Update current time
            if event.time > self.current_time:
                self._statistic_handler(event.time)

            self.current_time = event.time

            # Handle event
            handler = self._event_handlers.get(event.event_type)
            if handler:
                handler(event)

            events_processed += 1

            # Check event limit
            if max_events is not None and events_processed >= max_events:
                break

        self._running = False

    def pause(self):
        """Pause the simulation."""
        self._paused = True

    def stop(self):
        """Stop the simulation."""
        self._running = False

    def reset(self):
        """Reset the simulation engine to initial state."""
        self.event_queue.clear()
        self.current_time = 0.0
        self._running = False
        self._paused = False
