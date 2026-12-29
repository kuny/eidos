sig A {}
assert Exists { some ex: A | ex != ex }
assert Plain { no A }
pred miss { all pv: A | pv != pv }
assert Predicate { miss }
assert Pair { all disj first, second: A | first = second }
assert Nested { some outer: A | all inner: A | inner = outer }
assert SetWitness { all group: set A | group != A }
assert Negative { all number: Int | number != -1 }
check Exists for exactly 2 A
check Plain for exactly 2 A
check Predicate for exactly 2 A
check Pair for exactly 2 A
check Nested for exactly 2 A
check SetWitness for exactly 2 A
check Negative for exactly 2 A
assert EmptySet { all g: set A | some g }
check EmptySet for exactly 2 A
