sig A {}
fact Required { some fv: A | fv in A }
assert Plain { no A }
assert Mixed { all av: A | av != av }
check Plain for exactly 2 A
check Mixed for exactly 2 A
assert EmptySet { all g: set A | some g }
check EmptySet for exactly 2 A
