"""Ground truth is for training and evaluation only. Only these modules may read data/truth or truth.py."""
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "linkage"
MAY_USE_TRUTH = {"truth.py", "training.py", "report.py", "evaluate.py", "experiments.py", "adjudication.py", "cli.py"}


def test_serving_and_matching_code_never_touches_labels():
    offenders = []
    for path in SRC.rglob("*.py"):
        if path.name in MAY_USE_TRUTH:
            continue
        text = path.read_text(encoding="utf-8")
        if "data/truth" in text or "entity_truth" in text or "import truth" in text or "truth import" in text \
                or "truth." in text.replace("ground truth.", ""):
            offenders.append(str(path.relative_to(SRC)))
    assert not offenders, f"these modules reference ground truth: {offenders}"


def test_only_truth_module_reads_the_truth_files():
    readers = [p.name for p in SRC.rglob("*.py") if "entity_truth" in p.read_text(encoding="utf-8")]
    assert readers == ["truth.py"]
