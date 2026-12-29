package eidos

// Closed catalog. No path resolution, model arguments, imports or trust flags.
enum Fixture(val source: String):
  case Tree extends Fixture("""module binarytree

-- Eidos loop subject #1: a binary tree.
-- Node with lone left/right children, constrained to be a proper tree:
-- acyclic, at most one parent, exactly one root, everything reachable.

sig Node {
  left: lone Node,
  right: lone Node
}

fact IsTree {
  -- acyclic: no node is its own descendant
  all n: Node | n not in n.^(left + right)
  -- at most one parent
  all n: Node | lone { p: Node | n in p.(left + right) }
  -- exactly one root (a node with no parent), and every node
  -- is reachable from that root
  one r: Node |
    (no { p: Node | r in p.(left + right) }) and
    (Node in r.*(left + right))
}

pred Show {
  #Node = 3
}

-- Deliberately false for trees: leaves have no left child.
-- A check therefore produces a counterexample (a valid tree
-- that breaks the assertion) for kind = "counterexample".
assert EveryNodeHasLeft {
  all n: Node | some n.left
}

run Show for 3 Node
check EveryNodeHasLeft for 3 Node
""")
  case Items extends Fixture("""module intmodel

-- Micro-subject for schema decision 2 (how Int atoms are represented):
-- one Int-valued field, a run that forces a positive value into view.

sig Item {
  v: one Int
}

pred Show {
  some i: Item | i.v > 2
}

run Show for 3 Item
""")
  case Unsat extends Fixture("sig A {} fact { no A } run { some A } for 2")
  case Valid extends Fixture("sig A {} assert Id { A = A } check Id for 2")
  case Broken extends Fixture("sig A {")
  case MissingScope extends Fixture("sig A, B {} run { some B } for 2 A")
  case Child extends Fixture("sig A {} sig B extends A {} run {} for 2")
  case Subset extends Fixture("sig A {} sig B in A {} run {} for 2")
  case Temporal extends Fixture("var sig A {} run { always some A } for 2")
  case Graph extends Fixture("""sig V { edge: set V, tri: V -> V, blank: set V }
run { some disj a,b,c,d: V | edge = a->b + b->a + c->b and tri = a->b->c + a->c->b and no blank } for exactly 4 V""")
  case Numbers extends Fixture("""one sig Box { ns: set Int }
run { Box.ns = -8 + 0 + 7 } for 3 but 4 Int""")
  case WitnessInt extends Fixture("assert Negative { all i: Int | i != -1 } check Negative for 3 but 4 Int")
  case Multi extends Fixture("sig A {} assert G { all g: set A | g != A } check G for exactly 2 A")
  case Nested extends Fixture("sig A {} assert N { some x:A | all y:A | y = x } check N for exactly 2 A")
  case Empty extends Fixture("sig A {} assert EmptySet { all g: set A | some g } check EmptySet for exactly 2 A")
  case Mixed extends Fixture("""sig A {}
fact { some fv:A | fv in A }
assert Mixed { all av:A | av != av }
check Mixed for exactly 2 A
run { some A } for exactly 2 A""")
  case Predicate extends Fixture("sig A {} pred p { all x:A | x != x } assert Bad { p } check Bad for exactly 2 A")
  case Plain extends Fixture("sig A {} assert None { no A } check None for 2")
