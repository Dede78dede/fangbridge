/-!
Fase 39 — progetto Lean minimo FangBridge (nessuna dipendenza, no Mathlib).

Lemma di prova per il gate di promozione (docs/59): quando la toolchain
sara' presente, `lean_diagnostics` su questo file deve dare zero errori
e zero warning `sorry`, e `#print axioms` non deve elencare `sorryAx`.
Finche' il backend e' assente su local-host, questo file e' solo baseline
dichiarata, non una verifica eseguita.
-/

/-- Passo di Kaprekar a 4 cifre in aritmetica pura (definizione, non prova). -/
def kaprekarStep (n : Nat) : Nat :=
  let d := [n / 1000 % 10, n / 100 % 10, n / 10 % 10, n % 10]
  let asc := d.mergeSort (· ≤ ·)
  let desc := asc.reverse
  let toNat : List Nat → Nat := fun ds => ds.foldl (fun acc x => acc * 10 + x) 0
  toNat desc - toNat asc

/-- 6174 e' punto fisso: prova per calcolo (`decide`), niente `sorry`. -/
theorem kaprekar_fixed_6174 : kaprekarStep 6174 = 6174 := by decide

/-- Lemma elementare di controllo assiomi. -/
theorem add_zero_example (n : Nat) : n + 0 = n := Nat.add_zero n

-- Verifica manuale a backend presente (non eseguire senza gate build/run):
-- #print axioms kaprekar_fixed_6174
-- #print axioms add_zero_example
