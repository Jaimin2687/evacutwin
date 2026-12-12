"""Independent two-rake acceptance fixture. All times are minutes after 09:00."""
import json
from math import ceil

import simpy
from ortools.sat.python import cp_model


def schedule(deadlines=(180, 90), durations=(60, 60)):
    horizon = sum(durations)
    model = cp_model.CpModel()
    intervals = []
    starts = []
    exposure = []
    for index, deadline in enumerate(deadlines):
        start = model.new_int_var(0, horizon - durations[index], f"start_{index}")
        end = model.new_int_var(durations[index], horizon, f"end_{index}")
        intervals.append(model.new_interval_var(start, durations[index], end, f"load_{index}"))
        hours = model.new_int_var(0, ceil(horizon / 60), f"excess_hours_{index}")
        model.add(60 * hours >= end - deadline)
        starts.append(start)
        exposure.append(hours * 59 * 150)
    model.add_no_overlap(intervals)
    model.minimize(sum(exposure))
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    status = solver.solve(model)
    if status != cp_model.OPTIMAL:
        raise RuntimeError(solver.status_name(status))
    return sorted(range(len(starts)), key=lambda i: solver.value(starts[i]))


def replay(order, deadlines=(180, 90), durations=(60, 60)):
    env = simpy.Environment()
    loader = simpy.Resource(env, capacity=1)
    jobs = list(zip(("A", "B"), deadlines, durations))
    releases = []

    def load(name, deadline, duration):
        with loader.request() as request:
            yield request
            yield env.timeout(duration)
            excess = max(0, env.now - deadline)
            releases.append(dict(rake=name, start_minute=env.now-duration, deadline=deadline, release_minute=env.now,
                                 excess_minutes=excess, exposure_rupees=59 * 150 * ceil(excess / 60)))

    for i in order:
        env.process(load(*jobs[i]))
    env.run()
    return releases


if __name__ == "__main__":
    fifo = replay([0, 1])
    optimized = replay(schedule())
    assert [item["exposure_rupees"] for item in fifo] == [0, 8850]
    assert [item["exposure_rupees"] for item in optimized] == [0, 0]
    print(json.dumps(dict(fifo=fifo, optimized=optimized), indent=2))
