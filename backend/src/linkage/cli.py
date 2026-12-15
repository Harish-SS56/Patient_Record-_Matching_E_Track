"""Command line: python -m linkage <command>. One command per pipeline stage, each re-runnable."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from . import config, db


def _conn():
    return db.connect(autocommit=False)


def cmd_migrate(args) -> int:
    with _conn() as conn:
        applied = db.migrate(conn)
    print("applied:", ", ".join(applied) if applied else "nothing (up to date)")
    return 0


def cmd_reset(args) -> int:
    if not args.yes:
        print("refusing to drop the schema without --yes", file=sys.stderr)
        return 2
    with _conn() as conn:
        db.reset_schema(conn)
        applied = db.migrate(conn)
    print("schema rebuilt:", ", ".join(applied))
    return 0


def cmd_ingest(args) -> int:
    from . import ingest, truth

    data_dir = Path(args.data_dir or config.DATA_DIR)
    partition_of = None
    if args.partitions:
        parts = truth.load_partitions(data_dir, include_kickoff=True)
        partition_of = lambda source, key: parts.get((source, key))   # noqa: E731
    t0 = time.time()
    with _conn() as conn:
        counts = ingest.ingest_directory(conn, data_dir / "raw", batch=args.batch, partition_of=partition_of)
    total = sum(counts.values())
    print(f"ingested {total} records in {time.time() - t0:.1f}s:", dict(counts))
    return 0


def cmd_load(args) -> int:
    """Everything the demo needs in one command: migrate, ingest the four sources, block, cluster."""
    import argparse

    with _conn() as conn:
        db.migrate(conn)
        existing = conn.execute("SELECT count(*) FROM source_record").fetchone()[0]
    if existing:
        print(f"the database already holds {existing} records; run `python -m linkage reset --yes` first to load again",
              file=sys.stderr)
        return 2
    t0 = time.time()
    for step, fn, ns in (("ingest", cmd_ingest, argparse.Namespace(data_dir=args.data_dir, batch="initial", partitions=True)),
                         ("block", cmd_block, argparse.Namespace(partition=None)),
                         ("cluster", cmd_cluster, argparse.Namespace(partition=None))):
        print(f"== {step} ==")
        code = fn(ns)
        if code:
            return code
    print(f"loaded in {time.time() - t0:.0f}s")
    return 0


def cmd_block(args) -> int:
    import json

    from . import blocking

    with _conn() as conn:
        stats = blocking.generate_candidates(conn, args.partition)
    print(json.dumps(stats, indent=2))
    return 0


def cmd_train(args) -> int:
    from . import training

    with _conn() as conn:
        model = training.train(conn, threads=args.threads)
        mid = training.register(conn, model)
    print(f"model {model.name} registered as model_version {mid} and set active")
    return 0


def cmd_evaluate(args) -> int:
    import json

    from . import config, report, training

    with _conn() as conn:
        model = training.load_active_model(conn)
        res = report.evaluate_partition(conn, model, args.partition, final=args.final)
    out_dir = Path(args.out_dir) if args.out_dir else config.DOCS_DIR / "evaluation"
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = args.tag or args.partition
    path = out_dir / f"results_{tag}.json"
    path.write_text(json.dumps(res, indent=2, default=float), encoding="utf-8")
    (out_dir / f"error_analysis_{tag}.md").write_text(report.to_markdown(res), encoding="utf-8")
    for k in ("E0_exact_match", "E1_rules", "E2_model_components_only", "E2_model_consistent_clusters"):
        m = res[k]
        print(f"{k:32s} P={m['precision']:.4f} R={m['recall']:.4f} F1={m['f1']:.4f}")
    b = res["blocking"]
    print(f"blocking: recall={b['recall']:.4f} pairs={b['candidate_pairs']} reduction={b['reduction_ratio']:.5f}")
    print("wrote", path)
    return 0


def cmd_cluster(args) -> int:
    """Score a partition's candidate pairs, cluster, and write entities, links and pair scores."""
    from . import batch, training

    with _conn() as conn:
        model = training.load_active_model(conn)
        run = batch.score_and_cluster(conn, model, args.partition)
        info = batch.write_run(conn, run)
    r = run.result
    print(f"{args.partition or 'all'}: {len(r.labels)} records -> {len(set(r.labels.values()))} entities; "
          f"{r.n_refined} components refined, {len(r.split_components)} split, {len(r.big_components)} larger than 25; {info}")
    return 0


def cmd_predict(args) -> int:
    """Write predictions/<partition>_predictions.csv: one entity id per record (no labels read)."""
    import csv

    from . import batch, config, training

    if args.partition == "test" and not args.final:
        print("the test partition is sealed; pass --final", file=sys.stderr)
        return 2
    with _conn() as conn:
        model = training.load_active_model(conn)
        run = batch.score_and_cluster(conn, model, args.partition, use_review=False)
        keys = {rid: (code, key) for rid, code, key in conn.execute(
            "SELECT r.record_id, s.code, r.source_record_key FROM source_record r JOIN source_system s USING (source_system_id) "
            "WHERE r.partition = %s", (args.partition,))}
    out = config.PREDICTIONS_DIR / f"{args.partition}_predictions.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["source", "source_record_key", "entity_id"])
        for rid in sorted(run.result.labels, key=lambda r: keys[r]):
            w.writerow([*keys[rid], f"P{run.result.labels[rid]:07d}"])
    print(f"wrote {len(run.result.labels)} rows to {out} ({len(set(run.result.labels.values()))} entities)")
    return 0


def cmd_experiments(args) -> int:
    from . import experiments

    with _conn() as conn:
        experiments.run(conn)
    return 0


def cmd_explain(args) -> int:
    from . import explain

    with db.connect(autocommit=True) as conn:
        explain.run(conn)
    return 0


def cmd_openapi(args) -> int:
    import json

    from . import config
    from .api.app import create_app

    path = config.DOCS_DIR / "api" / "openapi.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(create_app().openapi(), indent=2), encoding="utf-8")
    print(f"wrote {path}")
    return 0


def cmd_robustness(args) -> int:
    from . import robustness

    levels = args.levels.split(",") if args.levels else list(robustness.LEVELS)
    if args.summary_only:
        robustness.summarise()
    else:
        robustness.run(levels, records=args.records, retrain=not args.no_retrain)
    return 0


def cmd_assistant_eval(args) -> int:
    from . import adjudication, config, training

    with db.connect(autocommit=True) as conn:
        model = training.load_active_model(conn)
        res = adjudication.run(conn, model, partition=args.partition, url=config.database_url(), workers=args.workers)
    adjudication.write(res)
    print(adjudication.to_markdown(res))
    return 0


def cmd_warm_suggestions(args) -> int:
    """Pre-fill the copilot's second opinion for the top of the review queue (needs ANTHROPIC_API_KEY and credit)."""
    from . import batch, config, review, training
    from .assistant import copilot

    if not config.assistant_enabled():
        print("ANTHROPIC_API_KEY is not set; nothing to do", file=sys.stderr)
        return 2
    with db.connect(autocommit=True) as conn:
        model = training.load_active_model(conn)
        mv = batch.active_model_version(conn)
        total, queue = review.queue_pairs(conn, mv, model.thresholds, limit=args.limit)
    print(f"{total} pairs wait in the review queue; asking about the {len(queue)} most uncertain")
    res = copilot.warm(config.database_url(), model, mv, [(a, b) for a, b, _s, _why in queue], workers=args.workers)
    if "stopped_because" in res:
        print("stopped:", res["stopped_because"], file=sys.stderr)
        return 1
    return 0


def cmd_onboard_source(args) -> int:
    from pathlib import Path

    from . import onboarding
    from .sources.declarative import SourceSpec, save_spec

    path = Path(args.file)
    if not path.exists():
        print(f"no such file: {path}")
        return 2
    if args.spec:
        spec = SourceSpec.model_validate_json(Path(args.spec).read_text(encoding="utf-8"))
        report, how = onboarding.check(spec, path), f"spec file {args.spec}"
    else:
        spec, report, how = onboarding.propose(path, args.code.upper(), description=args.description, use_llm=not args.no_llm,
                                               sample_values=args.sample_values)
    print(onboarding.render(spec, report, how))
    if not args.write:
        print("\nDry run: nothing was saved. Add --write to save the spec and register the source.")
        return 0 if report["ok"] else 1
    if not report["ok"]:
        return 1
    with db.connect(autocommit=True) as conn:
        sid = onboarding.register(conn, spec)
    print(f"\nsaved {save_spec(spec)} and registered source_system id {sid}. Put {spec.filename} in the data directory, then:")
    print(f"  python -m linkage link-source {spec.code}")
    return 0


def cmd_link_source(args) -> int:
    from collections import Counter
    from pathlib import Path

    from . import config, incremental, training
    from .normalize import normalise
    from .sources import ADAPTERS

    code = args.code.upper()
    if code not in ADAPTERS:
        print(f"unknown source {code}; onboard it first (python -m linkage onboard-source)")
        return 2
    directory = Path(args.dir) if args.dir else config.DATA_DIR
    adapter = ADAPTERS[code]
    expected: dict[str, tuple[str, str]] = {}
    if args.expect:
        import csv
        with open(args.expect, newline="", encoding="utf-8") as fh:
            expected = {r["key"]: (r["derived_from_source"], r["derived_from_key"]) for r in csv.DictReader(fh)}
    counts: Counter = Counter()
    outcome: Counter = Counter()
    with db.connect(autocommit=True) as conn:
        model = training.load_active_model(conn)
        mv = conn.execute("SELECT model_version_id FROM model_version WHERE is_active").fetchone()[0]
        ids = dict(conn.execute("SELECT code, source_system_id FROM source_system").fetchall())
        if code not in ids:
            print(f"{code} is not registered in source_system; run onboard-source --write")
            return 2
        for n, staged in enumerate(adapter.read(directory), 1):
            if args.limit and n > args.limit:
                break
            rec = normalise(staged, code)
            res = incremental.link_record(conn, model, rec, batch=args.batch, model_version_id=mv)
            counts[res["action"]] += 1
            if res["needs_review"]:
                counts["needs_review"] += 1
            if rec.source_record_key in expected:
                src, key = expected[rec.source_record_key]
                if key:
                    want = conn.execute(
                        "SELECT l.entity_id FROM source_record r JOIN source_system s USING (source_system_id) "
                        "JOIN record_entity_link l ON l.record_id = r.record_id AND l.is_current "
                        "WHERE s.code = %s AND r.source_record_key = %s", (src, key)).fetchone()
                    attached = res["action"] == "attached"
                    outcome["should_attach"] += 1
                    if attached and want and res["entity_id"] == want[0]:
                        outcome["attached_correctly"] += 1
                    elif attached:
                        outcome["attached_wrongly"] += 1
                    else:
                        outcome["missed"] += 1
                else:
                    outcome["new_person"] += 1
                    if res["action"] == "attached":
                        outcome["wrongly_attached_new_person"] += 1
            if n % 100 == 0:
                print(f"  {n} records linked", flush=True)
    print(f"linked {sum(counts[k] for k in ('attached', 'new_entity', 'new_entity_review', 'review'))} records from {code}: "
          + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    if outcome:
        sa = outcome["should_attach"]
        wrong = outcome["attached_wrongly"] + outcome["wrongly_attached_new_person"]
        right = outcome["attached_correctly"]
        print(f"against the known origin of each row: {sa} rows describe people already in the system, {outcome['new_person']} are new people")
        print(f"  attached to the right entity {right}, to a wrong one {wrong}, left as a new entity (needs review or missed) {outcome['missed']}")
        print(f"  attach precision {right / max(1, right + wrong):.3f}, recall {right / max(1, sa):.3f}")
    return 0


def cmd_mcp(args) -> int:
    from . import mcp_server

    return mcp_server.main()


def cmd_late_batch(args) -> int:
    """Ingest and link a late-batch source file incrementally without re-clustering everything."""
    import json

    from . import batch, config, late_batch, report, training

    data_dir = Path(args.data_dir or config.DATA_DIR)
    src = args.source
    file_path = Path(args.file) if args.file else data_dir / "kickoff" / f"{src.lower()}.tsv"
    records = late_batch.iter_source_file(file_path, src)
    partition_of = None
    if args.partitions:
        from . import truth
        parts = truth.load_partitions(data_dir, include_kickoff=True)
        partition_of = lambda s, k: parts.get((s, k))   # noqa: E731
        if args.partition:
            records = [r for r in records if partition_of(r.source, r.source_record_key) == args.partition]

    with _conn() as conn:
        model = training.load_active_model(conn)
        mv = batch.active_model_version(conn)
        summary = late_batch.run_late_batch(
            conn,
            model,
            records,
            batch=args.batch,
            model_version_id=mv,
            partition_of=partition_of,
            limit=args.limit,
        )
        out: dict = {k: v for k, v in summary.items() if k != "record_ids"}
        if args.evaluate:
            part = args.partition or "dev"
            out["comparison"] = report.compare_incremental_vs_batch(
                conn, model, part, final=args.final, include_kickoff=True
            )
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0


def cmd_create_user(args) -> int:
    import getpass
    import os

    from . import auth
    password = os.environ.get(args.password_env) if args.password_env else None
    if not password:
        password = getpass.getpass("password (10+ characters): ")
        if password != getpass.getpass("again: "):
            print("the two passwords differ", file=sys.stderr)
            return 2
    with _conn() as conn:
        conn.autocommit = True
        try:
            if args.reset:
                ok = auth.set_password(conn, args.username, password)
                print("password changed" if ok else f"no user {args.username}")
                return 0 if ok else 1
            uid = auth.create_user(conn, args.username, password, args.role, args.display_name)
        except ValueError as exc:
            print(exc, file=sys.stderr)
            return 2
    print(f"created {args.role} {args.username} (id {uid})")
    return 0


def cmd_llm_check(args) -> int:
    from .assistant import check
    return check.run()


def cmd_serve(args) -> int:
    import uvicorn

    uvicorn.run("linkage.api.app:app", host=args.host, port=args.port, reload=False)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="linkage", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("migrate", help="apply pending SQL migrations")
    s.set_defaults(func=cmd_migrate)

    s = sub.add_parser("reset", help="drop everything and re-apply migrations")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(func=cmd_reset)

    s = sub.add_parser("ingest", help="load data/raw/* into source_record")
    s.add_argument("--data-dir", help="directory containing raw/ (default: repo data/)")
    s.add_argument("--batch", default="initial")
    s.add_argument("--partitions", action="store_true",
                   help="label records train/calib/dev/test from data/truth/split.csv (rehearsal runs only)")
    s.set_defaults(func=cmd_ingest)

    s = sub.add_parser("load", help="migrate, ingest data/raw (with partitions), block and cluster: the demo database in one command")
    s.add_argument("--data-dir", help="directory containing raw/ (default: repo data/)")
    s.set_defaults(func=cmd_load)

    s = sub.add_parser("block", help="generate candidate pairs (blocking passes B1-B11)")
    s.add_argument("--partition", choices=["train", "calib", "dev", "test"],
                   help="restrict to one rehearsal partition (default: all records)")
    s.set_defaults(func=cmd_block)

    s = sub.add_parser("train", help="train, calibrate and register the pair model (train/calib/dev partitions)")
    s.add_argument("--threads", type=int, default=0, help="LightGBM threads (0 = all cores)")
    s.set_defaults(func=cmd_train)

    s = sub.add_parser("evaluate", help="evaluation report for a partition (E0, E1, model, error analysis)")
    s.add_argument("--partition", default="dev", choices=["calib", "dev", "test"])
    s.add_argument("--final", action="store_true", help="required to score the sealed test partition")
    s.add_argument("--tag", help="name of the output files (default: the partition name)")
    s.add_argument("--out-dir", help="directory for the results (default: docs/evaluation)")
    s.set_defaults(func=cmd_evaluate)

    s = sub.add_parser("cluster", help="score + cluster a partition and write entities and links to the database")
    s.add_argument("--partition", choices=["train", "calib", "dev", "test"])
    s.set_defaults(func=cmd_cluster)

    s = sub.add_parser("predict", help="write a predictions CSV (one entity id per record) for a partition")
    s.add_argument("--partition", default="dev", choices=["calib", "dev", "test"])
    s.add_argument("--final", action="store_true", help="required for the sealed test partition")
    s.set_defaults(func=cmd_predict)

    s = sub.add_parser("experiments", help="model comparison and ablations on dev (writes docs/evaluation/ablations.*)")
    s.set_defaults(func=cmd_experiments)

    s = sub.add_parser("explain", help="EXPLAIN ANALYZE evidence for the blocking indexes (docs/data-model/query_plans.md)")
    s.set_defaults(func=cmd_explain)

    s = sub.add_parser("openapi", help="write the OpenAPI document to docs/api/openapi.json (input of the UI client)")
    s.set_defaults(func=cmd_openapi)

    s = sub.add_parser("robustness", help="evaluate on harder generated datasets (noise x1.5/2/3, more look-alikes)")
    s.add_argument("--levels", help="comma separated subset of noise1.5,noise2,noise3,hard (default: all)")
    s.add_argument("--records", type=int, default=120_000)
    s.add_argument("--no-retrain", action="store_true")
    s.add_argument("--summary-only", action="store_true")
    s.set_defaults(func=cmd_robustness)

    s = sub.add_parser("assistant-eval", help="measure the language-model copilot against ground truth on dev (needs ANTHROPIC_API_KEY)")
    s.add_argument("--partition", default="dev", choices=["train", "calib", "dev"])
    s.add_argument("--workers", type=int, default=8)
    s.set_defaults(func=cmd_assistant_eval)

    s = sub.add_parser("warm-suggestions", help="store the copilot's second opinion for the top of the review queue, ahead of a demo")
    s.add_argument("--limit", type=int, default=40, help="how many of the most uncertain pairs (default 40)")
    s.add_argument("--workers", type=int, default=4)
    s.set_defaults(func=cmd_warm_suggestions)

    s = sub.add_parser("onboard-source", help="profile a new source file, propose and check a mapping, optionally register it")
    s.add_argument("file", help="the source file (CSV-like)")
    s.add_argument("--code", default="NEW", help="source code, upper case, e.g. LAB")
    s.add_argument("--description", default="")
    s.add_argument("--spec", help="use this reviewed spec JSON instead of proposing one")
    s.add_argument("--no-llm", action="store_true", help="heuristics only; nothing leaves the machine")
    s.add_argument("--sample-values", type=int, default=5, help="sample values per column shown to the language model (0 = headers only)")
    s.add_argument("--write", action="store_true", help="save backend/sources.d/<CODE>.json and register the source (default: dry run)")
    s.set_defaults(func=cmd_onboard_source)

    s = sub.add_parser("link-source", help="link a late batch from a registered source through the incremental linker")
    s.add_argument("code")
    s.add_argument("--dir", help="directory containing the source file (default: DATA_DIR)")
    s.add_argument("--batch", default="late")
    s.add_argument("--limit", type=int)
    s.add_argument("--expect", help="CSV (key, derived_from_source, derived_from_key) to score the linking against")
    s.set_defaults(func=cmd_link_source)

    s = sub.add_parser("mcp", help="run the MCP server (stdio) that exposes the assistant's tools to MCP clients")
    s.set_defaults(func=cmd_mcp)
    s = sub.add_parser("late-batch", help="incrementally link a late-batch / 5th-source file without full re-clustering")
    s.add_argument("--source", default="TELEHEALTH", help="registered source code (default: TELEHEALTH)")
    s.add_argument("--file", help="path to raw source file (default: <DATA_DIR>/kickoff/<source>.tsv)")
    s.add_argument("--data-dir", help="directory containing kickoff/ and truth/ (default: repo data/)")
    s.add_argument("--batch", default="late_batch")
    s.add_argument("--partitions", action="store_true", help="assign rehearsal split labels from truth/split.csv + kickoff_split.csv")
    s.add_argument("--partition", choices=["train", "calib", "dev", "test"], help="filter late batch to one partition")
    s.add_argument("--limit", type=int, help="optional max records to link")
    s.add_argument("--evaluate", action="store_true", help="compare incremental links vs full re-cluster on --partition")
    s.add_argument("--final", action="store_true", help="required to evaluate on the sealed test partition")
    s.add_argument("--out", help="optional path to write JSON summary")
    s.set_defaults(func=cmd_late_batch)

    s = sub.add_parser("create-user", help="add a web/API account (or --reset its password)")
    s.add_argument("username")
    s.add_argument("--role", choices=["viewer", "reviewer", "admin"], default="reviewer")
    s.add_argument("--display-name")
    s.add_argument("--password-env", help="read the password from this environment variable instead of prompting")
    s.add_argument("--reset", action="store_true", help="change the password of an existing user")
    s.set_defaults(func=cmd_create_user)

    s = sub.add_parser("llm-check", help="test every configured AI provider (structured answers and tool calls)")
    s.set_defaults(func=cmd_llm_check)

    s = sub.add_parser("serve", help="run the API (and the built React app, if frontend/dist exists)")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.set_defaults(func=cmd_serve)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
