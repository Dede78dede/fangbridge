"""Ottimizzazione discreta binaria con gap/timeout dichiarati (Fase 42).

Schema tipizzato unico e ristretto (niente modelli/codice arbitrari):
selezione binaria (knapsack) ``items=[{name, weight, value}]`` con
``capacity`` intera, massimizza il valore totale con peso <= capacity.
Copre il caso reale FangBridge "quali server/feature sotto un budget
RAM/token" e ogni selezione sotto vincolo singolo.

Backend:
- ``stdlib``: branch-and-bound esatto (bound frazionario LP-relax),
  sempre disponibile, zero dipendenze. Adatto a n piccoli/medi.
- ``cpsat``: OR-Tools CP-SAT **opt-in**, usato solo se ``ortools`` e'
  importabile (extra ``ortools`` in pyproject, non installato su local-host
  in Fase 42: wheel cp314 ~29,8 MB + pandas/numpy/protobuf su RAM
  3,4 GiB). Se assente: ``backend_unavailable`` tipizzato, mai un
  falso ottimo. ``num_search_workers=1`` per la RAM bassa.
- ``auto`` (default): CP-SAT se presente, altrimenti stdlib; il campo
  ``backend`` dichiara sempre quale ha risolto davvero.

Contratto epistemico: ``status`` e' ``optimal`` solo con prova
(bound == obiettivo, gap 0). Con timeout/limite nodi lo status e'
``feasible_timeout``/``feasible_node_limit`` (o ``no_solution_*`` se
nemmeno una soluzione ammissibile e' stata trovata) e ``bound``,
``gap_abs``, ``gap_rel`` sono dichiarati: mai spacciare per ottimo
un risultato parziale.
"""
from __future__ import annotations
from typing import Any

import importlib.util
import time
from fractions import Fraction

SCHEMA = "fangbridge.discrete-opt/1"
MAX_ITEMS_STDLIB = 64
MAX_ITEMS_CPSAT = 500
MAX_TIMEOUT_S = 30.0
MAX_VALUE = 10**12


def ortools_available() -> bool:
    """True se il backend CP-SAT opt-in e' importabile (niente import)."""
    return importlib.util.find_spec("ortools") is not None


def _validate(items, capacity, timeout_s):
    if not isinstance(items, list) or not items:
        raise ValueError("items: lista non vuota richiesta")
    if isinstance(capacity, bool) or not isinstance(capacity, int) \
            or capacity < 0:
        raise ValueError("capacity: intero >= 0 richiesto")
    if isinstance(timeout_s, bool) \
            or not isinstance(timeout_s, (int, float)) \
            or not (0 < float(timeout_s) <= MAX_TIMEOUT_S):
        raise ValueError(f"timeout_s: (0, {MAX_TIMEOUT_S}] richiesto")
    seen = set()
    clean = []
    for it in items:
        if not isinstance(it, dict):
            raise ValueError("items[]: oggetto {name, weight, value}")
        name, weight, value = it.get("name"), it.get("weight"), it.get("value")
        if not isinstance(name, str) or not name or len(name) > 80:
            raise ValueError("items[].name: stringa 1-80 caratteri")
        if name in seen:
            raise ValueError(f"items[].name duplicato: {name}")
        seen.add(name)
        for label, v in (("weight", weight), ("value", value)):
            if isinstance(v, bool) or not isinstance(v, int) \
                    or not (0 <= v <= MAX_VALUE):
                raise ValueError(f"items[].{label}: intero 0..{MAX_VALUE}")
        clean.append({"name": name, "weight": weight, "value": value})
    return clean


def _result(backend, status, selected, objective, bound, weight,
            capacity, elapsed, nodes, timeout_s):
    gap_abs = None if bound is None else max(0.0, float(bound) - objective)
    gap_rel = None
    if gap_abs is not None:
        gap_rel = 0.0 if bound == 0 else gap_abs / float(bound)
    return {
        "schema": SCHEMA,
        "backend": backend,
        "status": status,
        "optimal": status == "optimal",
        "selected": selected,
        "objective": objective,
        "bound": None if bound is None else float(bound),
        "gap_abs": gap_abs,
        "gap_rel": gap_rel,
        "total_weight": weight,
        "capacity": capacity,
        "elapsed_s": round(elapsed, 6),
        "timeout_s": float(timeout_s),
        "nodes": nodes,
        "epistemic_status": (
            "proven_optimal" if status == "optimal"
            else "feasible_with_declared_gap" if gap_abs is not None
            else "unproven_no_bound"),
    }


def _greedy(order, capacity):
    """Soluzione ammissibile immediata per densita' (lower bound)."""
    weight = value = 0
    sel = []
    for it in order:
        if weight + it["weight"] <= capacity:
            weight += it["weight"]
            value += it["value"]
            sel.append(it["name"])
    return value, sel, weight


def _fractional_bound(order, capacity, idx, value, weight):
    """Bound LP frazionario in razionali esatti (mai float)."""
    bound = Fraction(value)
    room = capacity - weight
    for j in range(idx, len(order)):
        w, v = order[j]["weight"], order[j]["value"]
        if w == 0:
            bound += v
        elif w <= room:
            room -= w
            bound += v
        else:
            bound += Fraction(v * room, w)
            break
    return bound


def _solve_stdlib(items, capacity, timeout_s, max_nodes):
    """Branch-and-bound esatto; bound frazionario (razionale esatto)."""
    start = time.monotonic()
    deadline = start + float(timeout_s)
    # Ordine per densita' decrescente: bound frazionario piu' stretto.
    order = sorted(
        items,
        key=lambda it: Fraction(it["value"], it["weight"])
        if it["weight"] else Fraction(10**18),
        reverse=True)
    n = len(order)
    best_value, best_sel, best_weight = _greedy(order, capacity)
    root_bound = _fractional_bound(order, capacity, 0, 0, 0)
    nodes = 0
    exhausted = True
    # Stack DFS: (idx, value, weight, selected_tuple)
    stack: list[tuple[int, Any, Any, tuple[Any, ...]]] = [(0, 0, 0, ())]
    while stack:
        if max_nodes is not None and nodes >= max_nodes:
            exhausted = False
            break
        if nodes % 512 == 0 and time.monotonic() > deadline:
            exhausted = False
            break
        idx, value, weight, sel = stack.pop()
        nodes += 1
        if value > best_value:
            best_value, best_sel, best_weight = value, list(sel), weight
        if idx >= n:
            continue
        if _fractional_bound(order, capacity, idx, value, weight) <= best_value:
            continue
        it = order[idx]
        # Ramo "escludi" prima, "includi" in cima allo stack.
        stack.append((idx + 1, value, weight, sel))
        if weight + it["weight"] <= capacity:
            stack.append((idx + 1, value + it["value"],
                          weight + it["weight"], sel + (it["name"],)))
    elapsed = time.monotonic() - start
    if exhausted:
        return _result("stdlib", "optimal", sorted(best_sel), best_value,
                       best_value, best_weight, capacity, elapsed,
                       nodes, timeout_s)
    status = ("feasible_timeout" if time.monotonic() > deadline
              else "feasible_node_limit")
    return _result("stdlib", status, sorted(best_sel), best_value,
                   root_bound, best_weight, capacity, elapsed,
                   nodes, timeout_s)


def _solve_cpsat(items, capacity, timeout_s):
    """CP-SAT opt-in; chiamato solo se ortools e' importabile."""
    from ortools.sat.python import cp_model

    start = time.monotonic()
    model = cp_model.CpModel()
    vars_ = [model.NewBoolVar(f"x_{i}") for i in range(len(items))]
    model.Add(sum(v * it["weight"] for v, it in zip(vars_, items, strict=True))
              <= capacity)
    model.Maximize(sum(v * it["value"] for v, it in zip(vars_, items, strict=True)))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(timeout_s)
    solver.parameters.num_search_workers = 1  # RAM bassa su local-host
    status = solver.Solve(model)
    elapsed = time.monotonic() - start
    names = {cp_model.OPTIMAL: "optimal", cp_model.FEASIBLE: "feasible_timeout",
             cp_model.INFEASIBLE: "infeasible",
             cp_model.MODEL_INVALID: "model_invalid"}
    label = names.get(status, "no_solution_timeout")
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        sel = sorted(it["name"] for v, it in zip(vars_, items, strict=True)
                     if solver.Value(v))
        weight = sum(it["weight"] for v, it in zip(vars_, items, strict=True)
                     if solver.Value(v))
        return _result("cpsat", label, sel, int(solver.ObjectiveValue()),
                       solver.BestObjectiveBound(), weight, capacity,
                       elapsed, None, timeout_s)
    return _result("cpsat", label, [], 0,
                   solver.BestObjectiveBound()
                   if status != cp_model.INFEASIBLE else 0,
                   0, capacity, elapsed, None, timeout_s)


def optimize(items, capacity, timeout_s=5.0, solver="auto",
             max_nodes=None):
    """Risolve la selezione binaria dichiarando backend/gap/timeout.

    ``solver``: ``auto`` | ``stdlib`` | ``cpsat``. Con ``cpsat`` e
    backend assente restituisce dict ``backend_unavailable`` (non
    solleva, non finge). Input invalido solleva ``ValueError``.
    """
    if solver not in ("auto", "stdlib", "cpsat"):
        raise ValueError("solver: auto|stdlib|cpsat")
    clean = _validate(items, capacity, timeout_s)
    if solver == "cpsat" and not ortools_available():
        return {
            "schema": SCHEMA,
            "error": "backend_unavailable",
            "backend": "cpsat",
            "detail": ("OR-Tools non installato (Fase 42: extra opt-in "
                       "'ortools' in pyproject, wheel cp314 ~29,8 MB + "
                       "pandas/numpy/protobuf rinviati su RAM 3,4 GiB; "
                       "vedi docs/62-fase42-marimo-ortools.md). "
                       "Usare solver=auto/stdlib per il B&B esatto."),
            "epistemic_status": "unverified_backend_absent",
        }
    use_cpsat = solver == "cpsat" or (solver == "auto"
                                      and ortools_available())
    if use_cpsat:
        if len(clean) > MAX_ITEMS_CPSAT:
            raise ValueError(f"cpsat: max {MAX_ITEMS_CPSAT} items")
        return _solve_cpsat(clean, capacity, timeout_s)
    if len(clean) > MAX_ITEMS_STDLIB:
        raise ValueError(
            f"stdlib: max {MAX_ITEMS_STDLIB} items (oltre serve CP-SAT "
            "opt-in o riduzione del problema)")
    return _solve_stdlib(clean, capacity, timeout_s, max_nodes)


def status() -> dict:
    """Stato backend senza import pesanti ne' rete."""
    return {
        "schema": SCHEMA,
        "stdlib_backend": "available",
        "cpsat_backend": ("available" if ortools_available()
                          else "absent_opt_in"),
        "max_items_stdlib": MAX_ITEMS_STDLIB,
        "max_items_cpsat": MAX_ITEMS_CPSAT,
        "max_timeout_s": MAX_TIMEOUT_S,
        "model": "binary selection (knapsack), schema tipizzato, "
                 "niente codice/modelli arbitrari",
    }
