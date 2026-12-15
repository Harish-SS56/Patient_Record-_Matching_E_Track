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
    out_dir = config.DOCS_DIR / "evaluation"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"results_{args.partition}.json"
    path.write_text(json.dumps(res, indent=2, default=float), encoding="utf-8")
    (out_dir / f"error_analysis_{args.partition}.md").write_text(report.to_markdown(res), encoding="utf-8")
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

    s = sub.add_parser("block", help="generate candidate pairs (blocking passes B1-B9)")
    s.add_argument("--partition", choices=["train", "calib", "dev", "test"],
                   help="restrict to one rehearsal partition (default: all records)")
    s.set_defaults(func=cmd_block)

    s = sub.add_parser("train", help="train, calibrate and register the pair model (train/calib/dev partitions)")
    s.add_argument("--threads", type=int, default=0, help="LightGBM threads (0 = all cores)")
    s.set_defaults(func=cmd_train)

    s = sub.add_parser("evaluate", help="evaluation report for a partition (E0, E1, model, error analysis)")
    s.add_argument("--partition", default="dev", choices=["calib", "dev", "test"])
    s.add_argument("--final", action="store_true", help="required to score the sealed test partition")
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
