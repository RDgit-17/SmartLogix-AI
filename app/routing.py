import numpy as np
import pandas as pd
from math import radians, sin, cos, asin, sqrt
from ortools.constraint_solver import pywrapcp, routing_enums_pb2


def distance_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))


def naive_distance(batch):
    # one vehicle visits the orders in the order they come, then returns to the depot
    depot = (batch['destination_lat'].mean(), batch['destination_lon'].mean())
    points = [depot] + list(zip(batch['destination_lat'], batch['destination_lon']))
    total = 0
    for i in range(len(points) - 1):
        total = total + distance_km(*points[i], *points[i + 1])
    total = total + distance_km(*points[-1], *points[0])
    return round(total, 1)


def plan(batch, vehicles, seconds=10):
    batch = batch.reset_index(drop=True)
    vehicles = vehicles.reset_index(drop=True)

    depot = (batch['destination_lat'].mean(), batch['destination_lon'].mean())
    points = [depot] + list(zip(batch['destination_lat'], batch['destination_lon']))
    n = len(points)
    demand = [0] + [int(np.ceil(w)) for w in batch['package_weight']]       # kg per stop

    dist = [[distance_km(*points[i], *points[j]) for j in range(n)] for i in range(n)]
    dist_m = [[int(x * 1000) for x in row] for row in dist]

    # delivery scheduling: latest arrival (minutes after dispatch) by priority
    deadline = {'Same-Day': 240, 'Express': 360, 'Standard': 600, 'Economy': 720}
    latest = [0] + [deadline.get(p, 600) for p in batch['delivery_priority']]

    nv = len(vehicles)
    manager = pywrapcp.RoutingIndexManager(n, nv, 0)
    routing = pywrapcp.RoutingModel(manager)

    # goal: shortest distance
    cost = routing.RegisterTransitCallback(lambda a, b: dist_m[manager.IndexToNode(a)][manager.IndexToNode(b)])
    routing.SetArcCostEvaluatorOfAllVehicles(cost)

    # payload: each vehicle has its own capacity_kg
    load = routing.RegisterUnaryTransitCallback(lambda a: demand[manager.IndexToNode(a)])
    routing.AddDimensionWithVehicleCapacity(load, 0, [int(c) for c in vehicles['capacity_kg']], True, "payload")

    # battery / range: each vehicle has its own max_range_km
    routing.AddDimensionWithVehicleCapacity(cost, 0, [int(x * 1000) for x in vehicles['max_range_km']], True, "range")

    # time: travel time depends on each vehicle's speed, plus 10 min at each stop
    time_callbacks = []
    for v in range(nv):
        speed = vehicles['avg_speed_kmph'][v]

        def minutes(a, b, speed=speed):
            i, j = manager.IndexToNode(a), manager.IndexToNode(b)
            return int(dist[i][j] / speed * 60) + (10 if i != 0 else 0)
        time_callbacks.append(routing.RegisterTransitCallback(minutes))
    routing.AddDimensionWithVehicleTransits(time_callbacks, 0, 1000, False, "time")
    time = routing.GetDimensionOrDie("time")
    time.SetGlobalSpanCostCoefficient(200)           # also try to finish early and share the work

    for i in range(1, n):
        time.CumulVar(manager.NodeToIndex(i)).SetRange(0, latest[i])   # deadline per order
        routing.AddDisjunction([manager.NodeToIndex(i)], 100000)       # an order may be skipped if impossible

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.seconds = seconds
    solution = routing.SolveWithParameters(params)

    rows = []
    routes = {}                     # vehicle id -> the batch rows it visits, in order
    served = 0
    total = 0
    for v in range(nv):
        index = routing.Start(v)
        stops = 0
        km = 0
        kg = 0
        visited = []
        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)
            nxt = solution.Value(routing.NextVar(index))
            km += dist[node][manager.IndexToNode(nxt)]
            if node != 0:
                stops += 1
                kg += demand[node]
                visited.append(node - 1)
            index = nxt
        if stops > 0:
            rows.append({"vehicle": vehicles['vehicle_id'][v], "type": vehicles['vehicle_type'][v],
                         "stops": stops, "load_kg": kg, "capacity_kg": vehicles['capacity_kg'][v],
                         "route_km": round(km, 1), "range_km": vehicles['max_range_km'][v],
                         "finish_min": solution.Min(time.CumulVar(routing.End(v)))})
            routes[vehicles['vehicle_id'][v]] = visited
            served += stops
            total += km
    return pd.DataFrame(rows), served, round(total, 1), routes, depot