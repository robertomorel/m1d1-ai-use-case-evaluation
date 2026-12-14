import csv

import pytest

from support_assistant.classifier import IntentClassifier
from support_assistant.config import CLASSIFIER_MIN_CONF, DATA_DIR


@pytest.fixture(scope="module")
def clf():
    return IntentClassifier.load_default()


def _rows():
    with open(DATA_DIR / "intents.csv", newline="", encoding="utf-8") as f:
        return [(r["text"], r["intent"]) for r in csv.DictReader(f)]


def test_dataset_has_at_least_40_rows_per_intent():
    counts = {}
    for _, intent in _rows():
        counts[intent] = counts.get(intent, 0) + 1
    assert set(counts) == {"delivery", "exchange", "refund", "payment", "cancellation", "other"}
    assert min(counts.values()) >= 40


@pytest.mark.parametrize(
    "msg, intent",
    [
        ("I still haven't got my package", "delivery"),
        ("I want to cancel my purchase", "cancellation"),
        ("this shirt is too small, can I swap it for a large?", "exchange"),
        ("when will I get my money back?", "refund"),
        ("my card was charged twice", "payment"),
    ],
)
def test_predicts_intent_with_confidence(clf, msg, intent):
    label, conf = clf.predict(msg)
    assert label == intent
    assert conf >= CLASSIFIER_MIN_CONF


def test_handles_typos(clf):
    label, _ = clf.predict("didnt recieve my pakage yet")
    assert label == "delivery"


def test_off_topic_is_other_or_low_confidence(clf):
    label, conf = clf.predict("what is the capital of France")
    assert label == "other" or conf < CLASSIFIER_MIN_CONF


def test_held_out_accuracy_at_least_85_percent():
    """Mean accuracy over stratified 5-fold CV: every fold holds out 20% of the data."""
    from sklearn.model_selection import StratifiedKFold

    rows = _rows()
    texts = [t for t, _ in rows]
    labels = [i for _, i in rows]
    accs = []
    for train_idx, test_idx in StratifiedKFold(5, shuffle=True, random_state=42).split(texts, labels):
        model = IntentClassifier().fit([texts[i] for i in train_idx], [labels[i] for i in train_idx])
        accs.append(sum(model.predict(texts[i])[0] == labels[i] for i in test_idx) / len(test_idx))
    assert sum(accs) / len(accs) >= 0.85


def test_predict_returns_plain_python_types(clf):
    label, conf = clf.predict("where is my order")
    assert type(label) is str and type(conf) is float


def test_eval_cases_do_not_appear_in_training_data():
    import json

    from support_assistant.config import ROOT
    from support_assistant.types import normalize

    train = {normalize(t) for t, _ in _rows()}
    cases = [json.loads(l)["message"] for l in (ROOT / "eval" / "cases.jsonl").read_text().splitlines()]
    overlap = [c for c in cases if normalize(c) in train]
    assert overlap == []
