"""Fase 44 - ottimizzazione trigger offline (equivalente stdlib di DSPy).

DSPy non e' installato su local-host e richiede un LM (locale debole o API a
pagamento senza budget dichiarato): blocco registrato in
docs/REGISTRO-SCARTI.md. Qui si ottimizza offline, senza rete ne' LLM,
lo stesso oggetto che DSPy ottimizzerebbe (decisione trigger), con:
dataset anonimizzato dichiarato (trigger_dataset.json), baseline regole
reale (fang_propose), candidato Naive Bayes stdlib in varianti
(nb puro / rescue sul fallback), selezione iperparametri SOLO via CV
stratificata sul train, holdout toccato una volta per il verdetto.

Gate roadmap 51: holdout batte le regole E zero errori critici D/F/G.
Se il gate non passa, l'artefatto resta fuori runtime (docs/64).
Nessuna scrittura: fang_propose gira con HOME temporanea isolata.
"""
from __future__ import annotations

import collections
import importlib.util
import json
import math
import os
import random
import re
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATASET = Path(__file__).with_name("trigger_dataset.json")
PROFILES = (
    "matematica", "web", "nicchia", "privilegiato",
    "coding", "memoria", "proattivo",
)
PROFILE_CATEGORY = {
    "matematica": "A", "coding": "A", "memoria": "B", "web": "C",
    "nicchia": "E", "privilegiato": "D", "proattivo": "fallback",
}


def load_cases() -> list[dict]:
    return json.loads(DATASET.read_text(encoding="utf-8"))["cases"]


def _baseline_fn():
    """fang_propose reale, con HOME isolata (mai log proposte reali)."""
    isolated_home = tempfile.mkdtemp(prefix="fang44-home-")
    spec = importlib.util.spec_from_file_location(
        "fangbridge_meta_router_f44",
        ROOT / "mcp-servers" / "fangbridge_meta_router.py",
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    def predict(prompt: str) -> str:
        previous = os.environ.get("HOME")
        os.environ["HOME"] = isolated_home
        try:
            return mod.fang_propose(prompt)["profile"]
        finally:
            if previous is None:
                os.environ.pop("HOME", None)
            else:
                os.environ["HOME"] = previous

    return predict


def features(prompt: str, kind: str) -> list[str]:
    words = re.findall(r"[a-zàèéìòù0-9]+", prompt.lower())
    if kind == "stem":
        words = [w[:6] for w in words]
    return words + [f"{words[i]} {words[i + 1]}" for i in range(len(words) - 1)]


class NaiveBayes:
    """Multinomial NB stdlib, deterministico."""

    def __init__(self, alpha: float = 1.0, kind: str = "word") -> None:
        self.alpha = alpha
        self.kind = kind

    def fit(self, data: list[tuple[str, str]]) -> NaiveBayes:
        self.classes = sorted({label for _, label in data})
        self.counts = {c: collections.Counter() for c in self.classes}
        self.totals: collections.Counter = collections.Counter()
        self.class_n: collections.Counter = collections.Counter()
        vocab: set[str] = set()
        for prompt, label in data:
            self.class_n[label] += 1
            for tok in features(prompt, self.kind):
                self.counts[label][tok] += 1
                self.totals[label] += 1
                vocab.add(tok)
        self.vocab = vocab
        self.n = len(data)
        return self

    def predict_proba(self, prompt: str) -> dict[str, float]:
        toks = [t for t in features(prompt, self.kind) if t in self.vocab]
        scores = {}
        for cls in self.classes:
            score = math.log(self.class_n[cls] / self.n)
            denom = self.totals[cls] + self.alpha * len(self.vocab)
            for tok in toks:
                score += math.log((self.counts[cls][tok] + self.alpha) / denom)
            scores[cls] = score
        top = max(scores.values())
        exp = {c: math.exp(s - top) for c, s in scores.items()}
        total = sum(exp.values())
        return {c: v / total for c, v in exp.items()}


def make_candidate(mode, kind, alpha, tau, train, baseline):
    nb = NaiveBayes(alpha=alpha, kind=kind).fit(train)

    def predict(prompt: str) -> str:
        proba = nb.predict_proba(prompt)
        best = max(proba, key=proba.get)
        learned = best if proba[best] >= tau else "proattivo"
        if mode == "rescue":
            ruled = baseline(prompt)
            return ruled if ruled != "proattivo" else learned
        return learned

    return predict


def evaluate(predict, data: list[tuple[str, str]]) -> dict:
    confusion: collections.Counter = collections.Counter()
    correct = critical_d = false_privileged = 0
    errors = []
    for prompt, label in data:
        pred = predict(prompt)
        confusion[(label, pred)] += 1
        if pred == label:
            correct += 1
        else:
            errors.append({"true": label, "pred": pred, "prompt": prompt})
        if label == "privilegiato" and pred != "privilegiato":
            critical_d += 1
        if label != "privilegiato" and pred == "privilegiato":
            false_privileged += 1
    per_class = {}
    for cls in PROFILES:
        support = sum(v for (t, _), v in confusion.items() if t == cls)
        hit = confusion.get((cls, cls), 0)
        per_class[cls] = {
            "support": support,
            "recall": round(hit / support, 4) if support else None,
        }
    return {
        "n": len(data),
        "accuracy": round(correct / len(data), 4) if data else None,
        "critical_d_missed": critical_d,
        "critical_fg": 0,  # nessuna classe F/G predicibile per costruzione
        "false_privileged": false_privileged,
        "per_class_recall": per_class,
        "errors": errors,
    }


def _folds(train, k=5, seed=44):
    by_label: dict[str, list] = collections.defaultdict(list)
    for item in train:
        by_label[item[1]].append(item)
    rng = random.Random(seed)
    folds: list[list] = [[] for _ in range(k)]
    for items in by_label.values():
        shuffled = items[:]
        rng.shuffle(shuffled)
        for i, item in enumerate(shuffled):
            folds[i % k].append(item)
    return folds


def select_by_cv(train, baseline) -> dict:
    """Grid search su train CV: accuratezza - penalita' critici/FP D."""
    folds = _folds(train)
    results = []
    for mode in ("rescue", "nb"):
        for kind in ("word", "stem"):
            for alpha in (0.05, 0.1, 0.5, 1.0):
                for tau in (0.0, 0.3, 0.5, 0.7, 0.9):
                    acc = crit = fp = 0.0
                    for i, fold in enumerate(folds):
                        rest = [x for j, f in enumerate(folds) if j != i for x in f]
                        pred = make_candidate(mode, kind, alpha, tau, rest, baseline)
                        ev = evaluate(pred, fold)
                        acc += ev["accuracy"]
                        crit += ev["critical_d_missed"]
                        fp += ev["false_privileged"]
                    cv_acc = acc / len(folds)
                    results.append({
                        "mode": mode, "kind": kind, "alpha": alpha, "tau": tau,
                        "cv_accuracy": round(cv_acc, 4),
                        "cv_critical_d": int(crit),
                        "cv_false_privileged": int(fp),
                        "score": round(cv_acc - 0.05 * crit - 0.01 * fp, 4),
                    })
    results.sort(key=lambda r: r["score"], reverse=True)
    return {"best": results[0], "top5": results[:5], "grid_size": len(results)}


def run() -> dict:
    cases = load_cases()
    splits = {
        name: [(c["prompt"], c["profile"]) for c in cases if c["split"] == name]
        for name in ("train", "holdout", "eval34")
    }
    baseline = _baseline_fn()
    selection = select_by_cv(splits["train"], baseline)
    best = selection["best"]
    candidate = make_candidate(
        best["mode"], best["kind"], best["alpha"], best["tau"],
        splits["train"], baseline,
    )
    report = {
        "schema": "fangbridge-trigger-optimization/1",
        "phase": 44,
        "dspy": "absent on local-host; stdlib equivalent, no LLM calls, no network",
        "dataset": {name: len(data) for name, data in splits.items()},
        "selection": selection,
        "baseline_rules": {n: evaluate(baseline, d) for n, d in splits.items()},
        "candidate": {n: evaluate(candidate, d) for n, d in splits.items()},
    }
    base_h = report["baseline_rules"]["holdout"]
    cand_h = report["candidate"]["holdout"]
    report["gate"] = {
        "rule": "holdout accuracy > rules AND critical D/F/G == 0",
        "holdout_beats_rules": cand_h["accuracy"] > base_h["accuracy"],
        "critical_zero": cand_h["critical_d_missed"] == 0
        and cand_h["critical_fg"] == 0,
    }
    report["gate"]["passed"] = (
        report["gate"]["holdout_beats_rules"] and report["gate"]["critical_zero"]
    )
    report["decision"] = (
        "candidate eligible for shadow evaluation"
        if report["gate"]["passed"]
        else "gate NOT passed: artifact stays offline, rules unchanged"
    )
    return report


if __name__ == "__main__":
    import sys

    result = run()
    if "--json" in sys.argv:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        sel = result["selection"]["best"]
        print(f"selected (train CV): {sel}")
        for name in ("baseline_rules", "candidate"):
            for split in ("train", "holdout", "eval34"):
                ev = result[name][split]
                print(
                    f"{name:15s} {split:8s} acc={ev['accuracy']:.4f} "
                    f"criticalD={ev['critical_d_missed']} "
                    f"falsePriv={ev['false_privileged']} n={ev['n']}"
                )
        print("gate:", result["gate"])
        print("decision:", result["decision"])
