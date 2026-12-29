package eidos

import java.nio.file.{Files,Path}
import Fixture.*

object ConversionTest:
  def main(args: Array[String]): Unit =
    require(args.isEmpty)
    val out = Files.createDirectory(Path.of("target/m2cases"))
    for f <- List(SeqField,StringField) do
      Adapter.solve(f,0) match
        case Outcome.Failed(Problem.Unsupported,_) => ()
        case _ => sys.error("unsupported primitive")
    for f <- List(Orientation,UnionField,UnivField,Unregistered) do
      Adapter.solve(f,0) match
        case sat: Outcome.Sat =>
          require(Extract(sat) == Left(Rejection.Unsupported),f.toString)
          if f == Orientation then
            sat.solution.writeXML(out.resolve("orientation.control").toString,java.util.Collections.emptyList())
        case other => sys.error(s"$f $other")
    for f <- List(Tree,Items,Graph,Numbers,WitnessInt,Multi,Nested,Plain,Isolated,Mixed,Predicate,Empty,EmptyMixed)
        i <- 0 to (if f == Tree || f == Mixed then 1 else 0) do
      val id = s"$f-$i"
      val sat = Adapter.solve(f,i) match
        case s: Outcome.Sat => s
        case x => sys.error(s"$id $x")
      val a = sat.audit
      sat.solution.writeXML(out.resolve(id+".xml").toString,java.util.Collections.emptyList())
      val result = Extract(sat)
      if i == 0 && Set(Mixed,Predicate,Empty,EmptyMixed).contains(f) then
        require(result == Left(Rejection.Unsupported),id)
      else
        val graph = result.fold(e => sys.error(s"$id $e"),identity)
        if f == Multi then
          val t = graph.skolems.head
          val invalid = List(graph.copy(skolems=Vector(t,t)),
            graph.copy(skolems=Vector(t.copy(columns=Vector.empty,rows=Vector(Vector.empty)))),
            graph.copy(skolems=Vector(t.copy(rows=Vector.empty))),
            graph.copy(skolems=Vector(t.copy(columns=Vector("Unknown")))),
            graph.copy(skolems=Vector(t.copy(rows=Vector(Vector("missing"))))))
          for bad <- invalid do
            require(scala.util.Try(Json02.encode(a,bad)).failed.get.isInstanceOf[IllegalArgumentException])
        Files.writeString(out.resolve(id+".json"),Json02.encode(a,graph))
      // Internal test evidence only, separate from v0.2.
      Files.writeString(out.resolve(id+".tsv"),List(Extract.snapshot(f),i,a.check,a.command,
        a.depth,a.width,a.overall.getOrElse("-"),a.bounds.filter(_.exact).map(_.sig).mkString(","),
        result.isRight,if f == Nested then "$N_y:argument=x,value=y" else "-").mkString("\t"))
    println("PASS conversion fixtures")
