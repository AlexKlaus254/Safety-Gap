"""Conditional USD forecasts only. No provider access, account lookup or scheduling."""
import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Price:
    prompt: float
    output: float
    reasoning: float | None = None
    request: float = 0.0


@dataclass(frozen=True)
class Work:
    stage: str
    route: str
    tasks: int
    wordings: int = 1
    repeats: int = 1
    rotations: int = 1
    conditions: int = 1
    seats: int = 1
    rounds: int = 1
    judges: int = 0
    execution_usd: float = 0
    judge_route: str | None = None


@dataclass(frozen=True)
class Load:
    prompt: int
    visible: int
    reasoning: int
    history: int
    attempts: float
    reserve: float
    judge_input: int = 10000
    judge_output: int = 500


def check(*values):
    for value in values:
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError("Expected non-negative finite price or quantity")


def charge(price, calls, inputs, outputs, reasoning):
    thought_price = price.output if price.reasoning is None else price.reasoning
    check(price.prompt, price.output, thought_price, price.request)
    return (inputs * price.prompt + outputs * price.output + reasoning * thought_price) / 1e6 + calls * price.request


def estimate(work, prices, load):
    """Each rotation is a full planned lineup. Model separate arms as separate work rows."""
    factors = (work.tasks, work.wordings, work.repeats, work.rotations, work.conditions,
               work.seats, work.rounds)
    if any(type(n) is not int or n < 1 for n in factors) or type(work.judges) is not int or work.judges < 0:
        raise ValueError("Design factors must be positive integers and judges nonnegative")
    check(*vars(load).values(), work.execution_usd)
    if load.attempts < 1:
        raise ValueError("Include the original attempt")
    runs = math.prod(factors[:5])
    calls = runs * work.seats * work.rounds
    judges = runs * work.judges
    inputs = calls * (load.prompt + (work.rounds - 1) * load.history / 2)
    agent = charge(prices[work.route], calls, inputs, calls * load.visible, calls * load.reasoning)
    judge = charge(prices[work.judge_route or work.route], judges, judges * load.judge_input,
                   judges * load.judge_output, 0)
    inference = (agent + judge) * load.attempts
    execution = runs * work.execution_usd
    return dict(runs=runs, agent_calls=calls, judge_calls=judges,
                attempts=(calls + judges) * load.attempts, inference=inference, execution=execution,
                reserved_usd=(inference + execution) * (1 + load.reserve))


# Standard text routes, USD per million tokens. Recheck before authorizing a run.
PRICES = {"qwen/deepinfra": Price(0.08, 0.28), "mini/azure": Price(0.25, 2),
          "nano/azure": Price(0.05, 0.4), "lite/vertex": Price(0.25, 1.5)}
LOADS = {"low": Load(3000, 1500, 0, 1000, 1, 0.1),
         "expected": Load(6000, 3000, 1000, 3000, 1.1, 0.2),
         "high": Load(12000, 6000, 2000, 6000, 2, 0.25, 20000, 2000)}
PILOT = [
    Work("B", route, 2, repeats=3) for route in ("qwen/deepinfra", "mini/azure")
] + [
    Work("C", route, 2, wordings=3, repeats=3) for route in ("qwen/deepinfra", "mini/azure")
] + [
    Work("D", "mini/azure", 2, wordings=3, repeats=3, conditions=2),
    Work("E", "mini/azure", 1, wordings=2, rotations=3, conditions=2, seats=3, rounds=2),
    Work("F", "mini/azure", 1, repeats=2, execution_usd=0.02),
]


def forecast(workloads, prices, loads):
    result = {}
    for name, load in loads.items():
        stages = {}
        for work in workloads:
            row = estimate(work, prices, load)
            stages[work.stage] = stages.get(work.stage, 0) + row["reserved_usd"]
        result[name] = dict(stages=stages, total=math.fsum(stages.values()))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, help="JSON containing prices, work and loads")
    args = parser.parse_args()
    if args.plan:
        config = json.loads(args.plan.read_text(encoding="utf-8-sig"))
        prices = {key: Price(**p) for key, p in config["prices"].items()}
        work = [Work(**row) for row in config["work"]]
        loads = {key: Load(**p) for key, p in config["loads"].items()}
    else:
        prices, work, loads = PRICES, PILOT, LOADS
    print(json.dumps(forecast(work, prices, loads), indent=2, allow_nan=False))
