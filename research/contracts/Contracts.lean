import Std

/-!
Finite game contracts.

A row names one observable result of a fixed game. We group the private
histories from each build by row. A move identifies the actor, pre-decision
view, prompt, menu and chosen alternative. Each occurrence contributes a
factor from the behavioral profile. A complete transcript recovers those
occurrences, though the serialization of a simultaneous round may differ.

The Python exporter supplies the grouping, the identifiers and the chance
weights. These proofs start at the finite tables, after menu agreement.
-/

namespace LAS

variable {M R : Type}

structure Path (M : Type) where
  chance : Rat
  moves : List M

structure Row (M R : Type) where
  result : R
  observed : List M
  original : List (Path M)
  candidate : List (Path M)

def factors (σ : M → Rat) : List M → Rat
  | [] => 1
  | m :: ms => σ m * factors σ ms

theorem factors_perm {xs ys : List M} (h : xs.Perm ys) (σ : M → Rat) :
    factors σ xs = factors σ ys := by
  induction h with
  | nil => rfl
  | cons _ _ ih => simp only [factors, ih]
  | swap x y xs =>
    simp only [factors, ← Rat.mul_assoc]
    rw [Rat.mul_comm (σ y) (σ x)]
  | trans _ _ ih jk => exact ih.trans jk

def chance : List (Path M) → Rat
  | [] => 0
  | p :: ps => p.chance + chance ps

def mass (σ : M → Rat) : List (Path M) → Rat
  | [] => 0
  | p :: ps => p.chance * factors σ p.moves + mass σ ps

def Recovers (moves : List M) (ps : List (Path M)) : Prop :=
  ∀ p ∈ ps, p.moves.Perm moves

instance [DecidableEq M] (ms : List M) (ps : List (Path M)) :
    Decidable (Recovers ms ps) := by unfold Recovers; infer_instance

theorem factor {ps : List (Path M)} {ms : List M}
    (complete : Recovers ms ps) (σ : M → Rat) :
    mass σ ps = chance ps * factors σ ms := by
  induction ps with
  | nil => simp [mass, chance, Rat.zero_mul]
  | cons p ps ih =>
    have head := complete p (by simp)
    have tail : Recovers ms ps := fun q h => complete q (List.mem_cons_of_mem _ h)
    rw [mass, ih tail, factors_perm head, chance, Rat.add_mul]

def Row.Valid (r : Row M R) : Prop :=
  Recovers r.observed r.original ∧ Recovers r.observed r.candidate ∧
    chance r.original = chance r.candidate

instance [DecidableEq M] (r : Row M R) : Decidable r.Valid := by
  unfold Row.Valid
  infer_instance

/-- No normalization or full-support hypothesis is needed in this direction.
In particular, the equality survives off-path deviations. -/
theorem Row.preserves {r : Row M R} (h : r.Valid) (σ : M → Rat) :
    mass σ r.original = mass σ r.candidate := by
  rw [factor h.1, factor h.2.1, h.2.2]

/-- One full-support profile suffices if the comparison retains the whole
row. Comparing expected scores or individual signals would lose this fact. -/
theorem Row.of_full_support {r : Row M R}
    (old : Recovers r.observed r.original) (new : Recovers r.observed r.candidate)
    (σ : M → Rat) (pos : factors σ r.observed ≠ 0)
    (equal : mass σ r.original = mass σ r.candidate) : r.Valid := by
  refine ⟨old, new, ?_⟩
  rw [factor old, factor new] at equal
  have h := congrArg (fun x => x / factors σ r.observed) equal
  simpa only [Rat.mul_div_cancel pos] using h

def total (rows : List (Row M R)) (select : Row M R → List (Path M))
    (σ : M → Rat) (k : R → Rat) : Rat :=
  (rows.map fun r => mass σ (select r) * k r.result).sum

/-- The continuation may assign an arbitrary value to each returned result.
For example it can compute the conditional law of a later game event. -/
theorem continuation {rows : List (Row M R)} (ok : ∀ r ∈ rows, Row.Valid r)
    (σ : M → Rat) (k : R → Rat) :
    total rows Row.original σ k = total rows Row.candidate σ k := by
  unfold total
  apply congrArg List.sum
  apply List.map_congr_left
  intro r hr
  rw [Row.preserves (ok r hr)]

/-- A change in one player's whole policy is a special case of σ → τ. -/
theorem gain {rows : List (Row M R)} (ok : ∀ r ∈ rows, Row.Valid r)
    (σ τ : M → Rat) (k : R → Rat) :
    total rows Row.original τ k - total rows Row.original σ k =
    total rows Row.candidate τ k - total rows Row.candidate σ k := by
  rw [continuation ok τ k, continuation ok σ k]

end LAS
