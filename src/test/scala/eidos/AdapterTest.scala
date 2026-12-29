package eidos

object AdapterTest:
  import Fixture.*
  import Outcome.*
  def main(args: Array[String]): Unit =
    require(args.isEmpty)
    for (f,i,p) <- List((Broken,0,Problem.Parse),(Tree,-1,Problem.Selection),(Tree,2,Problem.Selection),
        (MissingScope,0,Problem.Scope),(Child,0,Problem.Unsupported),(Subset,0,Problem.Unsupported),
        (Temporal,0,Problem.Unsupported),(Implicit,0,Problem.Selection),
        (Steps,0,Problem.Scope),(IllTyped,0,Problem.Model)) ++
        List(MutableField,Always,After,Unused,Ordering,Range,Increment,EqualRange,Colors)
          .map(f => (f,0,Problem.Unsupported)) do
      Adapter.solve(f,i) match
        case Failed(reason,_) if reason == p => ()
        case other => sys.error(s"$f expected $p, received $other")
    for f <- List(Fixture.Unsat, Valid) do
      Adapter.solve(f,0) match
        case Outcome.Unsat(a) => require(a.check == (f == Valid))
        case other => sys.error(s"$f $other")
    for f <- List(Tree,Items,Graph,Numbers,WitnessInt,Multi,Nested,Empty,Mixed,Predicate,Plain)
        i <- 0 to (if f == Tree || f == Mixed then 1 else 0) do
      Adapter.solve(f,i) match
        case Sat(a,_,s) =>
          require(a.index == i && a.depth == 1 && a.width == 4 && s.satisfiable())
          if f == Tree then require(a.check == (i == 1) && a.bounds == Vector(Bound("Node",3,false)))
          if f == Graph then require(a.bounds == Vector(Bound("V",4,true)))
          if f == Numbers then require(a.overall == Some(3) && a.bounds.isEmpty)
        case other => sys.error(s"$f $other")
    require(Adapter.failure(new IllegalStateException("model-like text"),true).reason == Problem.Solver)
    println("PASS 13 SAT / 2 UNSAT / 19 rejected / injected failure")
