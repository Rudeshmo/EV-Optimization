"""Application service for battery-aware road route calculations."""

from __future__ import annotations

from collections.abc import Hashable, Sequence

import networkx as nx

from evopt.core.schemas import CandidateSite
from evopt.routing.battery_model import BatteryModel
from evopt.routing.route_models import RouteResult
from evopt.routing.route_optimizer import plan_route


class RoutingService:
    """Route service configured with a road graph and travel-time defaults."""

    def __init__(
        self,
        graph: nx.Graph,
        *,
        average_speed_kph: float = 30.0,
        charging_power_kw: float = 50.0,
    ) -> None:
        self._graph = graph
        self._average_speed_kph = average_speed_kph
        self._charging_power_kw = charging_power_kw

    def plan(
        self,
        origin: Hashable,
        destination: Hashable,
        battery: BatteryModel,
        charging_stations: Sequence[CandidateSite] = (),
    ) -> RouteResult:
        """Plan a route using this service's graph and charging defaults."""
        return plan_route(
            self._graph,
            origin,
            destination,
            battery,
            charging_stations,
            average_speed_kph=self._average_speed_kph,
            charging_power_kw=self._charging_power_kw,
        )
