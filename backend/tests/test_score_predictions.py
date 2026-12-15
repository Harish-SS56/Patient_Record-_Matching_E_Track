"""The standalone scorer for a predictions file (backend/experiments/score_predictions.py). No database needed."""
from __future__ import annotations

import csv
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "experiments" / "score_predictions.py"
spec = importlib.util.spec_from_file_location("score_predictions", SCRIPT)
sp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sp)


def write(path: Path, header: list[str], rows: list[list[str]]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    return path


def truth_dir(tmp_path: Path, entities: dict[str, str], splits: dict[str, str]) -> Path:
    d = tmp_path / "truth"
    d.mkdir()
    write(d / "entity_truth.csv", ["source", "source_record_key", "entity_id"], [["S", k, e] for k, e in entities.items()])
    write(d / "split.csv", ["source", "source_record_key", "split"], [["S", k, s] for k, s in splits.items()])
    return d


def preds(tmp_path: Path, mapping: dict[str, str]) -> Path:
    return write(tmp_path / "p.csv", ["source", "source_record_key", "entity_id"], [["S", k, e] for k, e in mapping.items()])


def test_perfect_prediction_scores_one(tmp_path):
    truth = {"a": "E1", "b": "E1", "c": "E2", "d": "E2", "e": "E3"}
    d = truth_dir(tmp_path, truth, dict.fromkeys(truth, "dev"))
    r = sp.score(sp.read_predictions(preds(tmp_path, {"a": "x", "b": "x", "c": "y", "d": "y", "e": "z"})), sp.read_partition(d, "dev"))
    assert (r["precision"], r["recall"], r["f1"]) == (1.0, 1.0, 1.0)
    assert r["true_pairs"] == 2 and r["predicted_entities"] == 3


def test_pairwise_counts_for_a_merge_and_a_split(tmp_path):
    # true: {a,b,c} and {d,e}; predicted: {a,b}, {c,d,e}  -> true pairs 3+1=4, predicted pairs 1+3=4, correct pairs 1 (ab) + 1 (de) = 2
    truth = {"a": "E1", "b": "E1", "c": "E1", "d": "E2", "e": "E2"}
    d = truth_dir(tmp_path, truth, dict.fromkeys(truth, "dev"))
    r = sp.score(sp.read_predictions(preds(tmp_path, {"a": "x", "b": "x", "c": "y", "d": "y", "e": "y"})), sp.read_partition(d, "dev"))
    assert (r["true_pairs"], r["predicted_pairs"], r["correct_pairs"]) == (4, 4, 2)
    assert r["precision"] == 0.5 and r["recall"] == 0.5 and r["f1"] == 0.5


def test_only_the_chosen_partition_is_scored(tmp_path):
    truth = {"a": "E1", "b": "E1", "c": "E2", "d": "E2"}
    d = truth_dir(tmp_path, truth, {"a": "test", "b": "test", "c": "dev", "d": "dev"})
    assert set(sp.read_partition(d, "test")) == {("S", "a"), ("S", "b")}


def test_the_file_must_hold_exactly_the_partition(tmp_path):
    truth = {"a": "E1", "b": "E1"}
    d = truth_dir(tmp_path, truth, dict.fromkeys(truth, "dev"))
    with pytest.raises(SystemExit, match="1 missing"):
        sp.score(sp.read_predictions(preds(tmp_path, {"a": "x"})), sp.read_partition(d, "dev"))
    with pytest.raises(SystemExit, match="1 extra"):
        sp.score(sp.read_predictions(preds(tmp_path, {"a": "x", "b": "x", "z": "x"})), sp.read_partition(d, "dev"))


def test_bad_files_are_refused(tmp_path):
    with pytest.raises(SystemExit, match="twice"):
        sp.read_predictions(write(tmp_path / "dup.csv", ["source", "source_record_key", "entity_id"], [["S", "a", "x"], ["S", "a", "y"]]))
    with pytest.raises(SystemExit, match="no entity id"):
        sp.read_predictions(write(tmp_path / "blank.csv", ["source", "source_record_key", "entity_id"], [["S", "a", " "]]))
    with pytest.raises(SystemExit, match="columns"):
        sp.read_predictions(write(tmp_path / "cols.csv", ["record", "entity"], [["a", "x"]]))


def test_the_sealed_partition_needs_final(tmp_path, capsys):
    assert sp.main([str(tmp_path / "none.csv"), "--partition", "test"]) == 2
    assert "sealed" in capsys.readouterr().err
