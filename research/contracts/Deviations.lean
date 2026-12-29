import Std

/-!
What must be preserved to carry an equilibrium through a translation?

The first argument works directly on profile spaces, with no assumption
that the sets of strategies or plays can be enumerated. The second is a
four-outcome model of examples/games/odds.las over exact rational biases.
-/

namespace LAS.Deviations

/-- The switch relation fixes the other players' strategies. -/
structure Game (P S : Type) where
  payoff : S → P → Rat
  switch : P → S → S → Prop

variable {P S T : Type}

def Nash (g : Game P S) (s : S) : Prop :=
  ∀ p s', g.switch p s s' → g.payoff s' p ≤ g.payoff s p

def Covers (g : Game P S) (h : Game P T) (s : S) (t : T) : Prop :=
  ∀ p t', h.switch p t t' →
    ∃ s', g.switch p s s' ∧ h.payoff t' p ≤ g.payoff s' p

/-- The source reply may depend on both the deviator and their target policy. -/
theorem transfer (g : Game P S) (h : Game P T) (translate : S → T) (s : S)
    (baseline : ∀ p, h.payoff (translate s) p = g.payoff s p)
    (cover : Covers g h s (translate s)) (eq : Nash g s) :
    Nash h (translate s) := by
  intro p t' change
  obtain ⟨s', own, bound⟩ := cover p t' change
  rw [baseline p]
  exact Rat.le_trans bound (eq p s' own)

/-- At a source equilibrium the original profile itself covers every
target switch if the translated profile is also an equilibrium. -/
theorem transfer_iff (g : Game P S) (h : Game P T) (translate : S → T) (s : S)
    (stay : ∀ p, g.switch p s s)
    (baseline : ∀ p, h.payoff (translate s) p = g.payoff s p)
    (eq : Nash g s) :
    Nash h (translate s) ↔ Covers g h s (translate s) := by
  constructor
  · intro target p t' change
    exact ⟨s, stay p, baseline p ▸ target p t' change⟩
  · exact fun cover => transfer g h translate s baseline cover eq

namespace Odds

inductive Player where
  | even
  | odd

open Player

abbrev Bias := {p : Rat // 0 ≤ p ∧ p ≤ 1}

def bit (p : Bias) (x : Bool) : Rat := if x then p.val else 1 - p.val

theorem bit_nonneg (p : Bias) (x : Bool) : 0 ≤ bit p x := by
  obtain ⟨_, _, _⟩ := p
  cases x <;> simp [bit] <;> grind

theorem bit_total (p : Bias) : bit p false + bit p true = 1 := by
  simp [bit]
  grind

abbrev Joint := Bias × Bias
abbrev Posted := Bias × (Bool → Bias)
abbrev Law := Bool → Bool → Rat

def simultaneous (s : Joint) : Law := fun e o => bit s.1 e * bit s.2 o

def posted (t : Posted) : Law := fun e o => bit t.1 e * bit (t.2 e) o

theorem posted_probability (t : Posted) :
    (∀ e o, 0 ≤ posted t e o) ∧
    (posted t false false + posted t false true) +
      (posted t true false + posted t true true) = 1 := by
  constructor
  · exact fun e o => Rat.mul_nonneg (bit_nonneg _ _) (bit_nonneg _ _)
  · simp only [posted, ← Rat.mul_add, bit_total, Rat.mul_one]

/-- The translated second player ignores the observation. -/
def translate (s : Joint) : Posted := (s.1, fun _ => s.2)

/-- Equality of all four answer probabilities for every original profile. -/
theorem same_law (s : Joint) : posted (translate s) = simultaneous s := rfl

def award (p : Player) (e o : Bool) : Rat :=
  match p with
  | even => if e == o then 126 else 74
  | odd => if e == o then 74 else 126

abbrev Prizes := Player → Bool → Bool → Rat

def meanWith (award : Prizes) (m : Law) (p : Player) : Rat :=
  m false false * award p false false + m false true * award p false true +
  m true false * award p true false + m true true * award p true true

def mean := meanWith award

def withPrizes {O : Type} (law : Bias × O → Law) (prizes : Prizes) : Game Player (Bias × O) where
  payoff s := meanWith prizes (law s)
  switch p s t :=
    match p with
    | even => t.2 = s.2
    | odd => t.1 = s.1

def game {O : Type} (law : Bias × O → Law) := withPrizes law award

/-- The finite data checked by the Python-to-Lean replay. -/
structure Leaf where
  rounds : Nat
  signal : Option Bool
  evenPrize : Rat
  oddPrize : Rat

abbrev Table := Bool → Bool → Leaf

def prizes (t : Table) : Prizes
  | even, e, o => (t e o).evenPrize
  | odd, e, o => (t e o).oddPrize

def conditionOn (t : Table) (p : Bias) (q : Option Bool → Bias) : Law :=
  fun e o => bit p e * bit (q (t e o).signal) o

def allowsReaction (t : Table) (s : Posted) : Law :=
  conditionOn t s.1 (fun observed => s.2 (observed.getD false))

theorem joint_table (t : Table) (pay : prizes t = award)
    (hidden : ∀ e o, (t e o).signal = none) :
    withPrizes simultaneous (prizes t) = game simultaneous ∧
    ∀ p q, conditionOn t p q = simultaneous (p, q none) := by
  constructor
  · rw [pay]
    rfl
  · intro p q
    funext e o
    simp [conditionOn, hidden, simultaneous]

theorem posted_table (t : Table) (pay : prizes t = award)
    (visible : ∀ e o, (t e o).signal = some e) :
    withPrizes (allowsReaction t) (prizes t) = game posted := by
  have law : allowsReaction t = posted := by
    funext s e o
    simp [allowsReaction, conditionOn, visible, posted]
  rw [pay, law]
  rfl

def fair : Bias := ⟨1 / 2, by grind⟩
def zero : Bias := ⟨0, by decide⟩
def one : Bias := ⟨1, by decide⟩
def bothFair : Joint := (fair, fair)
def react : Posted := (fair, fun e => if e then zero else one)

theorem even_indifferent (q : Bias) : mean (simultaneous (q, fair)) even = 100 := by
  simp [mean, meanWith, simultaneous, bit, fair, award]
  grind

theorem odd_indifferent (q : Bias) : mean (simultaneous (fair, q)) odd = 100 := by
  simp [mean, meanWith, simultaneous, bit, fair, award]
  grind

theorem joint_nash : Nash (game simultaneous) bothFair := by
  intro p s change
  obtain ⟨e, o⟩ := s
  cases p with
  | even =>
    change o = fair at change
    subst o
    change mean (simultaneous (e, fair)) even ≤ mean (simultaneous (fair, fair)) even
    rw [even_indifferent, even_indifferent]
    exact Rat.le_refl
  | odd =>
    change e = fair at change
    subst e
    change mean (simultaneous (fair, o)) odd ≤ mean (simultaneous (fair, fair)) odd
    rw [odd_indifferent, odd_indifferent]
    exact Rat.le_refl

theorem reacts_alone : (game posted).switch odd (translate bothFair) react := rfl

theorem gain :
    (game posted).payoff react odd - (game posted).payoff (translate bothFair) odd = 26 := by
  change mean (posted react) odd - mean (posted (translate bothFair)) odd = 26
  simp [mean, meanWith, posted, bit, translate, bothFair, react, fair, zero, one, award]
  grind

theorem best_reaction (s : Posted) (change : (game posted).switch odd (translate bothFair) s) :
    (game posted).payoff s odd ≤ (game posted).payoff react odd := by
  change s.1 = fair at change
  change mean (posted s) odd ≤ mean (posted react) odd
  have _lo := (s.2 true).property.left
  have _hi := (s.2 false).property.right
  simp [mean, meanWith, posted, change, bit, react, fair, zero, one, award]
  grind

theorem posted_not_nash : ¬ Nash (game posted) (translate bothFair) := by
  intro eq
  have bound := eq odd react reacts_alone
  have amount := gain
  grind

theorem uncovered : ¬ Covers (game simultaneous) (game posted) bothFair (translate bothFair) := by
  intro cover
  exact posted_not_nash (transfer _ _ translate bothFair (fun _ => rfl) cover joint_nash)

end Odds
end LAS.Deviations
