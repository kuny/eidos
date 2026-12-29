module binarytree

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
