import Std

/-!
A best reply in a repeated game with no fixed horizon.

South picks exactly when the fruit is ripe. North may play any sequence
of actions. A bound for every realized sequence also bounds any mixture.
The proof is about a two-state table, checked separately against LAS.
-/

namespace LAS.Orchard

structure Year where
  north : Rat
  south : Rat
  ready : Bool

abbrev Table := Bool → Bool → Bool → Year

def take (stock : Rat) (pick other : Bool) : Rat :=
  if pick then if other then stock / 2 else stock else 0

def season (ripe n s : Bool) : Year :=
  let stock : Rat := if ripe then 6 else 2
  ⟨take stock n s, take stock s n, !(n || s)⟩

/-- The first action is undiscounted. South always uses the public signal. -/
def earned (f : Table) (d : Rat) (ripe : Bool) : List Bool → Rat
  | [] => 0
  | a :: as =>
    let year := f ripe a ripe
    year.north + d * earned f d year.ready as

/-- The value of two fruit every year. -/
def target (d : Rat) : Nat → Rat
  | 0 => 0
  | k + 1 => 2 + d * target d k

def bonus (ripe : Bool) : Rat := if ripe then 1 else 0

/-- Ripe fruit can increase this year's reward by one. Leaving the field
unpicked for a year gives up two to create at most one unit of bonus. -/
theorem year_bound (d : Rat) (hd : d ≤ 1) (ripe action : Bool) :
    (season ripe action ripe).north + d * bonus (season ripe action ripe).ready ≤
    2 + bonus ripe := by
  cases ripe <;> cases action <;> simp [season, take, bonus] <;> grind

theorem bound (d : Rat) (lo : 0 ≤ d) (hi : d ≤ 1) (ripe : Bool) (moves : List Bool) :
    earned season d ripe moves ≤ target d moves.length + bonus ripe := by
  induction moves generalizing ripe with
  | nil => cases ripe <;> simp [earned, target, bonus] <;> grind
  | cons a rest ih =>
    have h := year_bound d hi ripe a
    have b := Rat.mul_le_mul_of_nonneg_left (ih (season ripe a ripe).ready) lo
    rw [Rat.mul_add] at b
    simp only [earned, List.length_cons, target]
    grind

theorem attained (d : Rat) (years : Nat) :
    earned season d false (List.replicate years true) = target d years := by
  induction years with
  | zero => rfl
  | succ k ih =>
    rw [List.replicate_succ, earned, target]
    change (2 : Rat) + d * earned season d false (List.replicate k true) = _
    rw [ih]

theorem best_reply (f : Table) (model : f = season) (d : Rat)
    (lo : 0 ≤ d) (hi : d ≤ 1) (moves : List Bool) :
    earned f d false moves ≤ earned f d false (List.replicate moves.length true) := by
  rw [model, attained]
  simpa [bonus, Rat.add_zero] using bound d lo hi false moves

/-- Waiting the first year falls strictly short, even with optimal play later. -/
theorem first_year (f : Table) (model : f = season) (d : Rat)
    (lo : 0 ≤ d) (hi : d ≤ 1) (rest : List Bool) :
    earned f d false (false :: rest) + (2 - d) ≤
    earned f d false (List.replicate (rest.length + 1) true) := by
  rw [model, attained, target, earned]
  change (0 : Rat) + d * earned season d true rest + (2 - d) ≤ _
  have h := Rat.mul_le_mul_of_nonneg_left (bound d lo hi true rest) lo
  rw [Rat.mul_add] at h
  simp only [bonus, ite_true] at h
  grind

/-- The sequence when both players wait for ripe fruit, by two-year cycles. -/
def waiting : Nat → List Bool
  | 0 => []
  | n + 1 => false :: true :: waiting n

theorem years (n : Nat) : (waiting n).length = 2 * n := by
  induction n with
  | zero => rfl
  | succ k ih =>
    simp only [waiting, List.length_cons, ih]
    omega

theorem two_years (f : Table) (model : f = season) (n : Nat) :
    earned f 1 false (waiting n) = 3 * (n : Rat) ∧
    earned f 1 false (List.replicate (2 * n) true) = 4 * (n : Rat) := by
  rw [model, attained]
  induction n with
  | zero => simp [waiting, earned, target] <;> grind
  | succ k ih =>
    rw [waiting, show 2 * (k + 1) = 2 * k + 1 + 1 by omega,
        target, target]
    simp only [earned, season, take, Bool.false_or, Bool.not_false, Bool.true_or, Bool.not_true, ite_true, Bool.false_eq_true, ite_false]
    grind

end LAS.Orchard
