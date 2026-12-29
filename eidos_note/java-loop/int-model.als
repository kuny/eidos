module intmodel

-- Micro-subject for schema decision 2 (how Int atoms are represented):
-- one Int-valued field, a run that forces a positive value into view.

sig Item {
  v: one Int
}

pred Show {
  some i: Item | i.v > 2
}

run Show for 3 Item
