"""Notebook reattivo marimo (.py) — routine di Kaprekar (Fase 42).

Uso reale: esplorare orbita/attrattore e classificazione esaustiva
per larghezze piccole, con stato epistemico esplicito (risultati
esaustivi dimostrati per la larghezza dichiarata; nessuna estrapolazione).

Con marimo installato (extra opt-in ``notebook`` in pyproject, NON
installato su local-host in Fase 42: wheel 0.26.1 ~38,6 MB + ~17
dipendenze su RAM 3,4 GiB)::

    marimo edit notebooks/kaprekar_marimo.py   # bind localhost, AI off

Senza marimo lo stesso file gira come script stdlib (stub minimo che
esegue le celle in ordine di definizione: NON e' reattivita', e' solo
il fallback verificabile)::

    python3 notebooks/kaprekar_marimo.py [width] [start]

Modificare ``width``/``start`` nella cella parametri: in marimo le
celle a valle si ricalcolano; nello script si riesegue tutto.
Rollback: cancellare il file (notebook .py rimovibile, report 51).
"""

try:
    import marimo as mo

    MARIMO_AVAILABLE = True
except ImportError:  # fallback stdlib dichiarato, mai silenzioso
    MARIMO_AVAILABLE = False

    class _StubApp:
        """Esegue le celle in ordine passando i ritorni per nome."""

        def __init__(self, **_kwargs):
            self._cells = []

        def cell(self, fn):
            self._cells.append(fn)
            return fn

        def run(self):
            import inspect

            namespace = {}
            for fn in self._cells:
                params = [p for p in inspect.signature(fn).parameters
                          if p in namespace]
                returned = fn(**{p: namespace[p] for p in params})
                if isinstance(returned, tuple):
                    names = [n.strip() for n in
                             (fn.__doc__ or "").split("returns:")[-1]
                             .split(",") if n.strip()]
                    namespace.update(zip(names, returned, strict=False))
            return namespace

    class _StubMo:
        App = _StubApp

        @staticmethod
        def md(text):
            print(text)
            return text

    mo = _StubMo()

app = mo.App(width="medium")


@app.cell
def _params():
    """returns: width, start"""
    import os
    import sys

    width = int(os.environ.get("KAPREKAR_WIDTH",
                               sys.argv[1] if len(sys.argv) > 1 else 4))
    start = int(os.environ.get("KAPREKAR_START",
                               sys.argv[2] if len(sys.argv) > 2 else 3524))
    assert 2 <= width <= 6, "classificazione esaustiva solo width 2..6"
    assert 0 <= start < 10 ** width
    return width, start


@app.cell
def _core():
    """returns: kaprekar_step, orbit, classify"""

    def kaprekar_step(value, width):
        digits = sorted(f"{value:0{width}d}")
        ascending = int("".join(digits))
        descending = int("".join(reversed(digits)))
        return descending - ascending

    def orbit(start, width):
        seen, path, value = {}, [], start
        while value not in seen:
            seen[value] = len(path)
            path.append(value)
            value = kaprekar_step(value, width)
        return path, path[seen[value]:]  # orbita, attrattore (ciclo)

    def classify(width):
        """Esaustivo su tutti gli start: attrattori e passi massimi."""
        attractors, max_steps, worst = {}, 0, []
        for start in range(10 ** width):
            path, cycle = orbit(start, width)
            key = tuple(sorted(cycle))
            attractors[key] = attractors.get(key, 0) + 1
            steps = len(path) - len(cycle)
            if steps > max_steps:
                max_steps, worst = steps, [start]
            elif steps == max_steps:
                worst.append(start)
        return attractors, max_steps, worst

    return kaprekar_step, orbit, classify


@app.cell
def _orbit_cell(width, start, orbit):
    """returns: path, cycle"""
    path, cycle = orbit(start, width)
    print(f"width={width} start={start:0{width}d} "
          f"orbita={[f'{v:0{width}d}' for v in path]} "
          f"attrattore={[f'{v:0{width}d}' for v in cycle]}")
    return path, cycle


@app.cell
def _classify_cell(width, classify):
    """returns: attractors, max_steps, worst"""
    attractors, max_steps, worst = classify(width)
    for cycle, count in sorted(attractors.items()):
        label = ",".join(f"{v:0{width}d}" for v in cycle)
        print(f"attrattore [{label}]: bacino {count}/{10 ** width}")
    print(f"passi massimi all'attrattore: {max_steps} "
          f"(es. start {worst[0]:0{width}d}, {len(worst)} start)")
    print("stato epistemico: esaustivo dimostrato per questa width; "
          "nessuna affermazione su altre width o su 6174/phi")
    return attractors, max_steps, worst


if __name__ == "__main__":
    if not MARIMO_AVAILABLE:
        print("marimo assente: fallback stdlib, celle in ordine "
              "(extra opt-in 'notebook', Fase 42)")
    app.run()
