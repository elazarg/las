import Std

/-!
The two layouts in examples/bridge/lead.las. A play records its trick
winners. A legal prefix may end at any trick. The proof quantifies over
every legal choice of the four cards, including the declarer's two plays.
-/

namespace LAS.Bridge

inductive Seat | north | east | south | west
  deriving DecidableEq

inductive Suit | clubs | diamonds | hearts | spades
  deriving DecidableEq

open Seat Suit

structure Card where
  suit : Suit
  rank : Nat  -- 0 for a two through 12 for an ace

abbrev Deal := Seat → Card → Prop
abbrev Trick := Seat → Card

structure Legal (h : Deal) (leader : Seat) (t : Trick) (winner : Seat) : Prop where
  held : ∀ p, h p (t p)
  follows : ∀ p, (∃ c, h p c ∧ c.suit = (t leader).suit) → (t p).suit = (t leader).suit
  eligible : (t winner).suit = (t leader).suit
  greatest : ∀ p, (t p).suit = (t leader).suit → (t p).rank ≤ (t winner).rank

def remove (h : Deal) (t : Trick) : Deal :=
  fun p c => h p c ∧ c ≠ t p

inductive Play : Deal → Seat → List Seat → Prop where
  | stop {h leader} : Play h leader []
  | next {h leader t w ws} :
    Legal h leader t w → Play (remove h t) w ws → Play h leader (w :: ws)

/-- Every card in p's hand outranks every rival card of the same suit. -/
def Tops (h : Deal) (p : Seat) : Prop :=
  ∀ q c d, h p c → h q d → q ≠ p → c.suit = d.suit → d.rank < c.rank

variable {h : Deal} {p leader w : Seat} {t : Trick} {ws : List Seat}

theorem preserved (high : Tops h p) : Tops (remove h t) p :=
  fun q c d hc hd => high q c d hc.1 hd.1

theorem wins (trick : Legal h leader t w) (high : Tops h p)
    (inSuit : (t p).suit = (t leader).suit) : w = p := by
  apply Classical.byContradiction
  intro other
  have gt := high w (t p) (t w) (trick.held p) (trick.held w) other
    (inSuit.trans trick.eligible.symm)
  exact Nat.not_lt.mpr (trick.greatest p inSuit) gt

theorem runs (play : Play h leader ws) (high : Tops h leader) :
    ∀ q ∈ ws, q = leader := by
  induction play with
  | stop => simp
  | next trick _ ih =>
    have eq := wins trick high rfl
    subst_vars
    simp only [List.mem_cons]
    intro q hq
    exact hq.elim id (ih (preserved high) q)

theorem sweep (trick : Legal h leader t w) (tail : Play (remove h t) w ws)
    (high : Tops h p) (canFollow : ∃ c, h p c ∧ c.suit = (t leader).suit) :
    ∀ q ∈ w :: ws, q = p := by
  have eq := wins trick high (trick.follows p canFollow)
  subst w
  simp only [List.mem_cons]
  intro q hq
  exact hq.elim id (runs tail (preserved high) q)

def low (s : Suit) (n : Nat) (c : Card) := c.suit = s ∧ c.rank < n

def high (s : Suit) (n : Nat) (c : Card) :=
  c.suit = s ∧ 13 ≤ c.rank + n ∧ c.rank < 13

/-- True means West has the clubs. South has the other high hand. -/
def layout (a b : Nat) (world : Bool) : Deal :=
  let x := fun c => high clubs b c ∨ high spades a c
  let y := fun c => high diamonds a c ∨ high hearts b c
  fun seat c =>
    match seat with
    | north => low hearts a c ∨ low spades b c
    | east => low clubs a c ∨ low diamonds b c
    | south => if world then y c else x c
    | west => if world then x c else y c

def owner (world leadClub : Bool) : Seat :=
  if world = leadClub then west else south

theorem top_hands (a b : Nat) (fits : a + b ≤ 13) (world leadClub : Bool) :
    Tops (layout a b world) (owner world leadClub) := by
  intro q c d hc hd other same
  cases world <;> cases leadClub <;> cases q <;>
    simp [layout, owner, low, high] at * <;> grind

theorem opening (a b : Nat) (ha : 0 < a) (hb : 0 < b) (fits : a + b ≤ 13)
    (world leadClub : Bool) (trick : Legal (layout a b world) east t w)
    (suit : (t east).suit = if leadClub then clubs else diamonds)
    (tail : Play (remove (layout a b world) t) w ws) :
    ∀ q ∈ w :: ws, q = owner world leadClub := by
  apply sweep trick tail (top_hands a b fits world leadClub)
  refine ⟨⟨(t east).suit, 12⟩, ?_, rfl⟩
  cases world <;> cases leadClub <;> simp [owner, layout, high, suit] <;> omega

def defended : List Seat → Nat
  | [] => 0
  | q :: qs => if q = east ∨ q = west then defended qs + 1 else defended qs

theorem total {world leadClub : Bool} (all : ∀ q ∈ ws, q = owner world leadClub) :
    defended ws = if world = leadClub then ws.length else 0 := by
  induction ws with
  | nil => simp [defended]
  | cons q qs ih =>
    have head := all q (by simp)
    have tail := ih (fun r hr => all r (by simp [hr]))
    rw [head]
    by_cases eq : world = leadClub <;> simp [defended, owner, eq, tail]

/-- No third lead is available. The first suit determines the entire score. -/
theorem outcome (a b : Nat) (ha : 0 < a) (hb : 0 < b) (fits : a + b ≤ 13)
    (world : Bool) (trick : Legal (layout a b world) east t w)
    (tail : Play (remove (layout a b world) t) w ws) :
    ∃ leadClub : Bool, (t east).suit = (if leadClub then clubs else diamonds) ∧
      defended (w :: ws) = (if world = leadClub then (w :: ws).length else 0) := by
  have suits : (t east).suit = clubs ∨ (t east).suit = diamonds :=
    (trick.held east).imp And.left And.left
  obtain ⟨leadClub, suit⟩ : ∃ c : Bool, (t east).suit = (if c then clubs else diamonds) :=
    suits.elim (fun h => ⟨true, h⟩) (fun h => ⟨false, h⟩)
  exact ⟨leadClub, suit, total (opening a b ha hb fits world leadClub trick suit tail)⟩

/-- Chance chooses the two worlds equally. p and q give the probability
of leading any club when West has the clubs and the diamonds respectively. -/
def mean (n p q : Rat) : Rat := (p * n + (1 - q) * n) / 2

theorem hidden (n p : Rat) : mean n p p = n / 2 := by
  unfold mean
  rw [← Rat.add_mul]
  grind

theorem visible (n : Rat) : mean n 1 0 = n := by
  unfold mean
  grind

theorem best (n p q : Rat) (hn : 0 ≤ n) (hp : p ≤ 1) (hq : 0 ≤ q) :
    mean n p q ≤ n := by
  have x := Rat.mul_le_mul_of_nonneg_right hp hn
  have y := Rat.mul_le_mul_of_nonneg_right (show 1 - q ≤ 1 by grind) hn
  unfold mean
  grind

end LAS.Bridge
