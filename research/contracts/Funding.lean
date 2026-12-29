import Std

/-!
An account projection of a fixed sequence of LAS transfers. Take first,
then give, including for a self-payment. Signed net debit is positive on
spending. Each gate has nonnegative input and output. Theorems are about
these projections, with no claims about which histories a program generates.
-/

namespace LAS

structure Gate where
  take : Nat
  give : Nat

structure Demand where
  peak : Int
  debit : Int

def Demand.required (d : Demand) (reserve : Int) := max d.peak (d.debit + reserve)

def Demand.seq (a b : Demand) : Demand :=
  ⟨a.required b.peak, a.debit + b.debit⟩

def Demand.join (a b : Demand) : Demand :=
  ⟨max a.peak b.peak, max a.debit b.debit⟩

def summary : List Gate → Demand
  | [] => ⟨0, 0⟩
  | g :: gs => Demand.seq ⟨g.take, (g.take : Int) - g.give⟩ (summary gs)

def run : List Gate → Int → Option Int
  | [], b => some b
  | g :: gs, b => if g.take ≤ b then run gs (b - g.take + g.give) else none

theorem seq_required (a b : Demand) (r : Int) :
    (a.seq b).required r = a.required (b.required r) := by
  unfold Demand.seq Demand.required
  dsimp
  omega

theorem join_required (a b : Demand) (r : Int) :
    (a.join b).required r = max (a.required r) (b.required r) := by
  unfold Demand.join Demand.required
  dsimp
  omega

theorem append (xs ys : List Gate) :
    summary (xs ++ ys) = (summary xs).seq (summary ys) := by
  have nonneg : ∀ zs, 0 ≤ (summary zs).peak := by
    intro zs
    cases zs with
    | nil => exact Int.le_refl _
    | cons g gs => simp [summary, Demand.seq, Demand.required]; omega
  induction xs with
  | nil =>
    have h := nonneg ys
    have eq : max 0 (summary ys).peak = (summary ys).peak := by omega
    simp [summary, Demand.seq, Demand.required, eq]
  | cons g gs ih =>
    simp only [List.cons_append, summary, ih]
    simp [Demand.seq, Demand.required]
    omega

/-- Exactly the minimum starting balance that can leave r in this account. -/
theorem replay (gs : List Gate) (r : Int) (hr : 0 ≤ r) (budget : Int) :
    (summary gs).required r ≤ budget ↔
      ∃ left, run gs budget = some left ∧ r ≤ left := by
  induction gs generalizing budget with
  | nil => simp [summary, Demand.required, run]; omega
  | cons g gs ih =>
    rw [summary, seq_required, run]
    split
    · rw [← ih]
      unfold Demand.required
      dsimp
      omega
    · simp [Demand.required]
      omega

/-- Lower peak and lower net debit are necessary and sufficient for every
nonnegative reserve. One distinguishing reserve suffices when this fails. -/
theorem all_reserves (old new : Demand) (ok : old.debit ≤ old.peak) :
    (∀ r : Int, 0 ≤ r → new.required r ≤ old.required r) ↔
      new.peak ≤ old.peak ∧ new.debit ≤ old.debit := by
  unfold Demand.required
  constructor
  · intro h
    specialize h (old.peak - old.debit) (by omega)
    omega
  · intro h r _
    omega

end LAS
