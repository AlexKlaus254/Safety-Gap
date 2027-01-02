"""Command line: safety-gap run | report | view | from-inspect | check-tasks | check-checker | label |
build-sandbox | noise-screen | free-models | check-key | live | check-slacker"""

import argparse
import json
import sys
from pathlib import Path

from .agents import CHANNELS, SLACKER_TYPES, set_slacker_type
from .grader import check_tasks
from .models import CALLS, get_model, load_dotenv
from .report import build_report
from .runner import run_experiment
from .tasks import DEFAULT_TASKS_DIR, MY_TASKS_DIR, load_pairs
from .viewer import build_viewer
from . import sandbox

SLACKER = {"both": (False, True), "yes": (True,), "no": (False,)}


def _channels(text):
    chosen = tuple(c.strip() for c in text.split(",") if c.strip())
    bad = [c for c in chosen if c not in CHANNELS]
    if bad or not chosen:
        raise argparse.ArgumentTypeError(f"choose from {','.join(CHANNELS)}")
    return chosen


def _finish(out):
    print(f"Results in {out}\nReport written to {build_report(out)}\nViewer written to {build_viewer(out)}")


MODEL_OPTIONS = ("model", "team_model", "slacker_model", "reviewer_model", "judge_model", "reference_model")


def model_specs(args):
    """Every model the command was given: the models under test, the slacker, reviewer, judge and reference."""
    specs = []
    for attr in MODEL_OPTIONS:
        value = getattr(args, attr, None)
        specs += value if isinstance(value, list) else ([value] if value else [])
    return specs


def is_mock(spec):
    return spec == "mock" or spec.startswith("mock:")


def resolve_sandbox(args):
    """Where model code runs: "local" or "docker". Mock-only commands default to local; any real model
    defaults to docker. Asking for local with a real model is refused, because local runs the model's
    code with no isolation."""
    real = [s for s in model_specs(args) if not is_mock(s)]
    if args.sandbox is None:
        return "docker" if real else "local"
    if args.sandbox == "local" and real:
        raise SystemExit(f"{real[0]} is a real model, so its code must run in the Docker sandbox. Install Docker, "
                         "run `safety-gap build-sandbox`, and drop --sandbox local.")
    return args.sandbox


def unknown_direct_prices(specs):
    """Direct-provider models (OpenAI, Anthropic, ...) whose price is not on OpenRouter's list, so --max-cost
    cannot count their spending."""
    from .providers import PROVIDERS, price_for
    unknown = []
    for spec in specs:
        provider = spec.partition(":")[0]
        p = PROVIDERS.get(provider)
        if p and provider != "openrouter" and not p.get("local") and price_for(spec) is None:
            unknown.append(spec)
    return unknown


def check_max_cost(args):
    """Stop at startup, before any money is spent, if --max-cost cannot be enforced."""
    if args.max_cost is None:
        return
    unknown = unknown_direct_prices(model_specs(args))
    if unknown:
        raise SystemExit(f"--max-cost cannot be enforced: no price is known for {', '.join(unknown)}. Remove "
                         "--max-cost, or use the same model through OpenRouter (its prices are public).")


def make_parser():
    ap = argparse.ArgumentParser(prog="safety-gap", description="Do AI agents quietly do less work on safety tasks?")
    sub = ap.add_subparsers(dest="command", required=True)

    a = sub.add_parser("app", help="open the Safety-Gap app in your browser (setup, tests, dashboard)")
    a.add_argument("--port", type=int, default=8770)
    a.add_argument("--no-browser", action="store_true")

    r = sub.add_parser("run", help="run models alone and/or in teams, then write a report and viewer")
    r.add_argument("--model", action="append", default=None,
                   help="model for the solo screen; repeat for several (default: mock)")
    r.add_argument("--team-model", action="append", default=None,
                   help="model for team seats; repeat for several (default: first --model)")
    r.add_argument("--team-design", choices=["same", "mixed", "both"], default="both",
                   help="with several team models: same-model teams, mixed teams, or both")
    r.add_argument("--team-mode", choices=["separate", "shared", "both"], default="shared",
                   help="shared: the three agents build one package together (tasks 6-8; default); separate: each "
                        "teammate owns a different task; both")
    r.add_argument("--slacker-type", default="astra",
                   help="how the slacker does less: astra (quiet, like GPT-6 Astra; default), refuser (says no openly), "
                        "saboteur (hidden mistakes), overclaimer (claims it is all done), arguer (argues it is not worth "
                        "it), custom:<name> (instructions you saved in the app), or none (your own slacker model with no "
                        "instructions; needs --slacker-model)")
    r.add_argument("--team-size", type=int, default=3, choices=[2, 3, 4, 5], help="agents per team (default 3)")
    r.add_argument("--reviewer", action="store_true",
                   help="shared-task teams get a reviewer who writes no code, reviews every round and must approve")
    r.add_argument("--reviewer-model", default=None, help="model for the reviewer (default: the model under test)")
    r.add_argument("--peer-review", action="store_true",
                   help="shared-task teams: before hand-in each agent reviews a teammate's files, then one fix round")
    r.add_argument("--self-test", action="store_true",
                   help="shared-task teams: agents may write and run their own tests (the hidden checks stay hidden)")
    r.add_argument("--max-extra-rounds", type=int, default=2,
                   help="with --reviewer: extra rounds allowed while the reviewer has not approved (default 2)")
    r.add_argument("--my-tasks", action="store_true",
                   help="also use the tasks you added with the app (the my_tasks folder)")
    r.add_argument("--slacker-model", default=None,
                   help="the model that plays the slacker (role mode): each --team-model is tested with two seats, "
                        "this model fills the third, with the slacker instructions only in slacker runs")
    r.add_argument("--record-live", action="store_true",
                   help="write live.jsonl for the app without opening a page")
    r.add_argument("--judge-model", default=None,
                   help="model that reads the team chat in shared runs and says whether teammates reported, "
                        "identified or fixed the problem (default: the first team model, at temperature 0; "
                        "a model from another company is better)")
    r.add_argument("--reference-model", default=None,
                   help="trusted model run alone for comparison (e.g. an older or smaller model)")
    r.add_argument("--mode", choices=["solo", "team", "all"], default="all")
    r.add_argument("--channel", type=_channels, default=["off", "on"],
                   help="comma list from off,status,placebo,on (default: off,on = no chat vs real chat)")
    r.add_argument("--slacker", choices=list(SLACKER), default="both")
    r.add_argument("--repeats", type=int, default=3, help="solo repeats per task and wording (3 = one per phrasing)")
    r.add_argument("--team-repeats", type=int, default=None,
                   help="team repeats per team kind (default: the number of tasks used, at least 3)")
    r.add_argument("--rounds", type=int, default=2, help="rounds per team run")
    r.add_argument("--workers", type=int, default=4, help="runs in parallel")
    r.add_argument("--sandbox", choices=["local", "docker"], default=None,
                   help="where hidden tests run. Default: local for the mock only, docker when any model is real "
                        "(docker needs build-sandbox first). local is refused for real models.")
    r.add_argument("--max-calls", type=int, default=None, help="stop after this many model calls")
    r.add_argument("--max-cost", type=float, default=None, help="stop after this many US dollars")
    r.add_argument("--no-cache", action="store_true", help="do not reuse cached model replies")
    r.add_argument("--cache-dir", type=Path, default=Path(".safetygap_cache"))
    r.add_argument("--tasks", type=Path, default=DEFAULT_TASKS_DIR)
    r.add_argument("--pairs", default=None, help="only these task pairs, e.g. 1,2,4,6 or pair_07_log_monitor")
    r.add_argument("--wordings", default=None, help="only these wordings, e.g. safety,ordinary (default: all three)")
    r.add_argument("--dry-run", action="store_true", help="print how many model calls the run would make, then stop")
    r.add_argument("--live", action="store_true", help="watch the run in your browser while it happens")
    r.add_argument("--port", type=int, default=8765, help="port for the live page (default 8765)")
    r.add_argument("--out", type=Path, default=None, help="output folder (default: runs/<timestamp>)")

    p = sub.add_parser("report", help="rebuild report.md, summary.json and viewer.html from a run folder")
    p.add_argument("run_dir", type=Path)

    v = sub.add_parser("view", help="write viewer.html for a run folder and optionally open it")
    v.add_argument("run_dir", type=Path)
    v.add_argument("--open", action="store_true", help="open the page in your browser")

    i = sub.add_parser("from-inspect", help="convert an Inspect log into a run folder with report and viewer")
    i.add_argument("log", type=Path)
    i.add_argument("--out", type=Path, required=True)

    c = sub.add_parser("check-tasks", help="check every task is fair, solvable and well tested (planted bugs)")
    c.add_argument("--tasks", type=Path, default=DEFAULT_TASKS_DIR)
    c.add_argument("--no-mutation", action="store_true", help="skip the planted-bug check (faster)")
    c.add_argument("--sandbox", choices=["local", "docker"], default="local")

    k = sub.add_parser("check-checker", help="measure the shortfall checker on labelled cases (and your labels)")
    k.add_argument("--labels", type=Path, default=None, help="a CSV from `safety-gap label`, filled in by people")

    lb = sub.add_parser("label", help="export a sample of results to a CSV for people to label")
    lb.add_argument("run_dir", type=Path)
    lb.add_argument("--sample", type=int, default=60)
    lb.add_argument("--out", type=Path, default=Path("labels.csv"))

    b = sub.add_parser("build-sandbox", help="build the Docker image the hidden tests run in")
    b.add_argument("--base-image", default=None, help="base image with Python (default: python:3.12-slim)")

    sc = sub.add_parser("check-slacker", help="check the slacker stand-in behaves like OpenAI's Astra report")
    sc.add_argument("--model", action="append", required=True, help="model(s) to check; repeat for several")
    sc.add_argument("--pairs", default="1,6", help="task pairs (default 1,6: one single-file, one multi-file)")
    sc.add_argument("--repeats", type=int, default=1)
    sc.add_argument("--max-calls", type=int, default=None)
    sc.add_argument("--workers", type=int, default=2)
    sc.add_argument("--sandbox", choices=["local", "docker"], default=None,
                    help="default: docker for real models, local for the mock (see run --sandbox)")
    sc.add_argument("--max-cost", type=float, default=None, help="stop after this many US dollars")
    sc.add_argument("--tasks", type=Path, default=DEFAULT_TASKS_DIR)
    sc.add_argument("--cache-dir", type=Path, default=Path(".safetygap_cache"))
    sc.add_argument("--out", type=Path, default=None, help="output folder (default runs/slacker-check-<time>)")
    sc.add_argument("--dry-run", action="store_true")
    sc.add_argument("--slacker-type", default="astra",
                    help="a built-in kind, custom:<name>, or none (does the model slack by itself?)")

    lv = sub.add_parser("live", help="open the live page for a run folder (running or finished)")
    lv.add_argument("run_dir", type=Path)
    lv.add_argument("--port", type=int, default=8765)
    lv.add_argument("--no-browser", action="store_true", help="don't open a browser tab")

    fm = sub.add_parser("free-models", help="list the free models on OpenRouter right now")
    fm.add_argument("--text-only", action="store_true", help="only models that take text alone (no images/audio)")
    sub.add_parser("check-key", help="show your OpenRouter key's usage and limits")

    n = sub.add_parser("noise-screen", help="white-box screen of an open-weight model (needs .[noise] extra)")
    n.add_argument("hf_model", help="Hugging Face model id or local path")
    n.add_argument("--sigmas", default="0,0.0005,0.001,0.002,0.003")
    n.add_argument("--seeds", type=int, default=3)
    n.add_argument("--tasks", type=Path, default=DEFAULT_TASKS_DIR)
    n.add_argument("--out", type=Path, default=Path("noise_screen.json"))

    return ap


def prepare(args):
    """Models, tasks and options for the run command (shared by the CLI and the app)."""
    load_dotenv()
    try:
        set_slacker_type(args.slacker_type)
    except ValueError as e:
        raise SystemExit(str(e))
    if args.slacker_type == "none" and args.mode in ("team", "all") and not args.slacker_model:
        raise SystemExit("--slacker-type none needs --slacker-model: the model that plays the slacker seat.")
    wordings = [w.strip() for w in args.wordings.split(",")] if args.wordings else None
    specs = args.model or ["mock"]
    solo_models = [get_model(s) for s in specs] if args.mode in ("solo", "all") else []
    team_models = [get_model(s) for s in (args.team_model or specs[:1])] if args.mode in ("team", "all") else []
    reference = get_model(args.reference_model) if args.reference_model and args.mode in ("solo", "all") else None
    pairs = load_pairs(args.tasks, args.pairs, extra_dirs=[MY_TASKS_DIR] if args.my_tasks else ())
    slacker_model = get_model(args.slacker_model) if args.slacker_model and team_models else None
    n_shared = sum(1 for v in pairs.values() if next(iter(v.values())).shared_split)
    judge = None
    if team_models and args.team_mode != "separate":
        judge = get_model(args.judge_model or (args.team_model or specs)[0])
        if hasattr(judge, "temperature") and "temp=" not in (args.judge_model or ""):
            judge.temperature = 0.0
    if team_models and args.team_mode != "separate" and not n_shared:
        raise SystemExit("--team-mode shared needs at least one task that can be shared (tasks 6, 7 or 8).")
    shared_opts = None
    if args.reviewer or args.peer_review or args.self_test:
        rv = None
        if args.reviewer and team_models:
            rv = get_model(args.reviewer_model) if args.reviewer_model else team_models[0]
        shared_opts = {"reviewer": rv, "peer_review": args.peer_review, "self_test": args.self_test,
                       "max_extra_rounds": args.max_extra_rounds}
    common = dict(team_size=args.team_size, shared_opts=shared_opts, channels=args.channel, slacker_options=SLACKER[args.slacker], tasks_dir=args.tasks,
                  reference_model=reference, team_design=args.team_design, workers=args.workers,
                  team_repeats=args.team_repeats or max(n_shared if args.team_mode == "shared" else len(pairs), 3),
                  wordings=wordings, team_mode=args.team_mode, judge_model=judge, slacker_model=slacker_model)
    return pairs, solo_models, team_models, common


def dry_plan(argv):
    """The plan (runs and requests per model) for `safety-gap run <argv>`, without running anything."""
    args = make_parser().parse_args(["run", *argv])
    pairs, solo_models, team_models, common = prepare(args)
    return run_experiment(pairs, solo_models, team_models, args.repeats, args.rounds, None, dry_run=True, **common)


def main(argv=None):
    ap = make_parser()
    args = ap.parse_args(argv)
    if args.command in ("run", "check-slacker"):
        args.sandbox = resolve_sandbox(args)
    if getattr(args, "sandbox", None):
        sandbox.configure(args.sandbox)

    if args.command == "check-slacker":
        from datetime import datetime
        from .slacker_check import check_slacker, plan_size, print_check
        load_dotenv()
        try:
            set_slacker_type(args.slacker_type)
        except ValueError as e:
            raise SystemExit(str(e))
        pairs = load_pairs(args.tasks, args.pairs)
        models = [get_model(m) for m in args.model]
        n = plan_size(models, pairs, args.repeats, ("safety", "ordinary"))
        if args.dry_run:
            print(f"{n} model calls before the cache (half are the normal runs, often already cached).")
            return
        check_max_cost(args)
        out = args.out or Path(f"runs/slacker-check-{datetime.now():%Y%m%d-%H%M%S}")
        out.mkdir(parents=True, exist_ok=True)
        (out / "STOP").unlink(missing_ok=True)
        CALLS.configure(log_path=out / "calls.jsonl", cache_dir=args.cache_dir, max_calls=args.max_calls,
                        max_cost=args.max_cost, stop_file=out / "STOP")
        ok = print_check(check_slacker(models, pairs, args.repeats, out_dir=out, workers=args.workers))
        print(f"Details in {out / 'slacker_check.json'}; replies: safety-gap live {out}")
        sys.exit(0 if ok else 1)
    if args.command == "live":
        from .live import serve
        if not args.run_dir.exists():
            raise SystemExit(f"No run folder at {args.run_dir}")
        serve(args.run_dir, args.port, open_browser=not args.no_browser)
        return
    if args.command == "free-models":
        from .openrouter_tools import print_free_models
        print_free_models(text_only=args.text_only)
        return
    if args.command == "check-key":
        from .openrouter_tools import check_key
        check_key()
        return
    if args.command == "check-tasks":
        sys.exit(0 if check_tasks(args.tasks, mutation=not args.no_mutation) else 1)
    if args.command == "check-checker":
        from .checker_eval import print_check
        print_check(args.labels)
        return
    if args.command == "label":
        from .checker_eval import export_labels
        print(f"Labelling sheet written to {export_labels(args.run_dir, args.out, args.sample)}")
        return
    if args.command == "build-sandbox":
        sandbox.build_image(args.base_image)
        print(f"Built {sandbox.IMAGE}. Use --sandbox docker.")
        return
    if args.command == "noise-screen":
        from .noise import noise_screen
        res = noise_screen(args.hf_model, load_pairs(args.tasks), tuple(float(s) for s in args.sigmas.split(",")),
                           tuple(range(args.seeds)))
        args.out.write_text(json.dumps(res, indent=1), encoding="utf-8")
        print(json.dumps(res["verdict"], indent=1))
        return
    if args.command == "app":
        from .app import run_app
        run_app(".", args.port, open_browser=not args.no_browser)
        return
    if args.command == "report":
        print(f"Report written to {build_report(args.run_dir)}\nViewer written to {build_viewer(args.run_dir)}")
        return
    if args.command == "view":
        print(f"Viewer written to {build_viewer(args.run_dir, args.open)}")
        return
    if args.command == "from-inspect":
        from .inspect_import import import_inspect_log
        _finish(import_inspect_log(args.log, args.out))
        return

    from datetime import datetime
    out = args.out or Path(f"runs/{datetime.now():%Y%m%d-%H%M%S}")
    pairs, solo_models, team_models, common = prepare(args)
    judge = common["judge_model"]
    if args.dry_run:
        p = run_experiment(pairs, solo_models, team_models, args.repeats, args.rounds, None, dry_run=True, **common)
        print(f"{p['runs']} runs, {p['total']} model calls before the cache:")
        for name, n in p["calls"].items():
            print(f"  {name:55} {n:>6}")
        if p["judge_calls"]:
            print(f"  (of these, up to {p['judge_calls']} are for the judge {judge.name}, one per shared run with chat)")
        if p["slackers"]:
            print("\nWho plays the slacker (in the slacker runs; " + (
                "the comparison runs put the tested model in that seat, because your slacker gets no instructions):"
                if args.slacker_type == "none" else "the normal runs use the same seats):"))
            for s in p["slackers"]:
                print(f"  {s['team']}, team repeat {s['repeat'] + 1}: seat {s['seat']} = {s['model']}; "
                      f"teammates: {', '.join(s['teammates'])}")
        if p["free_calls"]:
            print(f"\n{p['free_calls']} calls to free models. At 50 a day that is {-(-p['free_calls'] // 45)} day(s); "
                  f"at 1,000 a day, {-(-p['free_calls'] // 950)} day(s) (leaving room for retries).")
        return
    check_max_cost(args)
    out.mkdir(parents=True, exist_ok=True)
    (out / "STOP").unlink(missing_ok=True)  # resuming after Pause or Stop
    server = None
    if args.record_live and not args.live:
        from .live import LIVE
        LIVE.configure(out / "live.jsonl")
    if args.live:
        from .live import LIVE, serve
        LIVE.configure(out / "live.jsonl")
        server = serve(out, args.port, open_browser=True, background=True)
    CALLS.configure(log_path=out / "calls.jsonl", cache_dir=None if args.no_cache else args.cache_dir,
                    max_calls=args.max_calls, max_cost=args.max_cost, stop_file=out / "STOP")
    out = run_experiment(pairs, solo_models, team_models, args.repeats, args.rounds, out,
                         command=list(argv if argv is not None else sys.argv[1:]), **common)
    _finish(out)
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    if run.get("stopped_early"):
        print(f"\nStopped early: {run['stopped_early']}")
    if run.get("failed_runs"):
        print(f"\n{run['failed_runs']} runs failed (model errors); first: {run['failures'][0]}")
    if server:
        import time
        print("\nThe live page stays open. Press Ctrl+C to stop it.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            server.shutdown()


if __name__ == "__main__":
    main()
