import V.Proof
open V V.Store V.Named

namespace Duet
def turn := vproc "stepPair" from include_str "combined.vlib"

set_option maxHeartbeats 4000000 in
theorem cases : ∀ (a b : Buffer) (free : Nat) (post : turn.api.Output → Prop),
    turn.casesOf ((a,b), ()) free post =
    (peekLast a).elim (fun x =>
      (peekLast b).elim (fun y =>
        post (.inl ((Saved.mk x.1, Saved.mk y.1), (trim x.2, trim y.2)), ()))
      (fun empty => post (.inr (.inr ((push (trim x.2) x.1).1,empty)), ())))
    (fun empty => post (.inr (.inl (empty,b)), ())) := by
  kernel_rfl

abbrev Result := Sum ((Saved × Saved) × Buffer × Buffer)
                     (Sum (Buffer × Buffer) (Buffer × Buffer))

def paired (a b : Buffer) : Result → Prop
  | .inl ((x,y),u,v) => a.data = u.data ++ [x.value] ∧ b.data = v.data ++ [y.value]
  | .inr (.inl (u,v)) => a.data = [] ∧ u.data = a.data ∧ v.data = b.data
  | .inr (.inr (u,v)) => b.data = [] ∧ u.data = a.data ∧ v.data = b.data

def law : turn.api.Law := fun ((a,b),_) _ (r,_) => paired a b r

private theorem pushed (a : Buffer) (x : Word) :
    (push a x).1.data = a.data ++ [x] := by
  unfold push
  split <;> rfl

set_option maxRecDepth 4096 in
set_option maxHeartbeats 3000000 in
theorem certified : turn.api.certifies law turn.provider := by
  apply turn.certify
  rintro ⟨⟨(a : Buffer), (b : Buffer)⟩, ⟨⟩⟩ s
  rw [cases a b s]
  unfold peekLast
  cases ha : a.data.getLast? with
  | none => exact ⟨List.getLast?_eq_none_iff.mp ha, rfl, rfl⟩
  | some x =>
    obtain ⟨xs, hx⟩ := List.getLast?_eq_some_iff.mp ha
    cases hb : b.data.getLast? with
    | none =>
      refine ⟨List.getLast?_eq_none_iff.mp hb, ?_, rfl⟩
      change (push (trim a) x).1.data = a.data
      simp [pushed, trim, hx]
    | some y =>
      obtain ⟨ys, hy⟩ := List.getLast?_eq_some_iff.mp hb
      change a.data = (trim a).data ++ [x] ∧ b.data = (trim b).data ++ [y]
      simp [trim, hx, hy]

theorem primed (a b : Buffer) (x y : Word) (s : Nat) :
    ∃ u v : Buffer, u.data = a.data ∧ v.data = b.data ∧
      turn.output (((push a x).1, (push b y).1), ()) s =
        (.inl ((Saved.mk x, Saved.mk y), u, v), ()) := by
  generalize e : turn.output (((push a x).1, (push b y).1), ()) s = r
  have h := turn.satisfies_of_eq certified e
  rcases r with ⟨(⟨⟨⟨x'⟩, ⟨y'⟩⟩,u,v⟩ | (⟨u,v⟩ | ⟨u,v⟩)), ⟨⟩⟩ <;>
    simp [law, paired, pushed] at h
  rcases h with ⟨⟨ha,rfl⟩,⟨hb,rfl⟩⟩
  exact ⟨u,v,ha.symm,hb.symm,rfl⟩

#print axioms certified
#print axioms primed
end Duet
