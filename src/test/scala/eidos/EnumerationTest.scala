package eidos

import java.nio.file.{Files, Path}
import Enumeration.*
import Fixture.*

object EnumerationTest:
  private val root = Path.of("target/m3a")

  private class Trace(dir: Path) extends Steps:
    var advances = 0
    var attempts = 0
    override def next(current: Outcome.Sat): Option[Outcome.Sat] =
      advances += 1
      super.next(current)
    override def extract(current: Outcome.Sat): Either[Rejection,GraphData] =
      attempts += 1
      val a = current.audit
      val folder = Files.createDirectory(dir.resolve(attempts.toString))
      val stem = s"${a.fixture}-${a.index}"
      current.solution.writeXML(folder.resolve(stem+".xml").toString,java.util.Collections.emptyList())
      val graph = super.extract(current)
      Files.writeString(folder.resolve(stem+".tsv"),List(Extract.snapshot(a.fixture),a.index,a.check,
        a.command,a.depth,a.width,a.overall.getOrElse("-"),a.bounds.filter(_.exact).map(_.sig).mkString(","),
        graph.isRight,if a.fixture == Nested then "$N_y:argument=x,value=y" else "-").mkString("\t"))
      graph

  private def record(name: String, f: Fixture, i: Int, limit: Int,
                     build: Path => Trace = path => new Trace(path)): Result =
    val dir = Files.createDirectory(root.resolve(name))
    val trace = build(dir)
    val r = execute(f,i,limit,trace)
    val status = List(f,i,limit,r.search,r.completion,r.caseCount,r.error.map(_.toString).getOrElse("-"),
      trace.attempts,trace.advances)
    println(s"$name ${status.mkString(" ")}")
    Files.writeString(dir.resolve("trace.tsv"),status.mkString("\t"))
    r.data.foreach(d => Files.writeString(dir.resolve("data.json"),d))
    r.partialData.foreach(d => Files.writeString(dir.resolve("partialData.json"),d))
    r

  def main(args: Array[String]): Unit =
    require(args.isEmpty)
    Files.createDirectory(root)
    val full = record("tree",Tree,0,64)
    require(full.completion == Completion.exhausted && full.caseCount > 1)
    record("equal",Tree,0,full.caseCount)
    record("short",Tree,0,full.caseCount-1)
    record("above",Tree,0,full.caseCount+1)
    record("counter",Tree,1,64)
    record("integers",Items,0,6)
    record("first",Tree,1,1)
    record("noRun",Unsat,0,1)
    record("noCheck",Valid,0,1)
    record("unsupported",Empty,0,2)
    record("parse",Broken,0,2)
    record("negative",Tree,0,-1)
    record("zero",Tree,0,0)
    record("noIncrement",Tree,0,2,path => new Trace(path):
      override def incremental(s: Outcome.Sat) = false
    )
    record("firstException",Tree,0,3,path => new Trace(path):
      override def initial(f: Fixture,i: Int) = throw new IllegalStateException()
    )
    record("nextException",Tree,1,4,path => new Trace(path):
      override def next(s: Outcome.Sat) =
        if attempts == 2 then
          advances += 1
          throw new IllegalStateException()
        super.next(s)
    )
    for n <- List(1,3) do
      record("extract"+n,Tree,0,4,path => new Trace(path):
        override def extract(s: Outcome.Sat) =
          val candidate = super.extract(s)
          if attempts == n then throw new IllegalStateException()
          candidate
      )
    record("laterUnsupported",Tree,1,4,path => new Trace(path):
      override def extract(s: Outcome.Sat) =
        val candidate = super.extract(s)
        if attempts == 2 then Left(Rejection.Unsupported) else candidate
    )
    record("badReference",Tree,0,4,path => new Trace(path):
      override def extract(s: Outcome.Sat) =
        super.extract(s).map { g =>
          if attempts != 2 then g
          else g.copy(fields=g.fields.map(_.copy(rows=Vector(Vector("unknown","unknown")))))
        }
    )
    for f <- List(Tree,Unsat) do
      record("contract"+f,f,0,64,path => new Trace(path):
        override def beforeFinish() = throw new IllegalArgumentException()
      )
    for f <- List(Graph,Numbers,WitnessInt,Multi,Nested,Plain,Isolated,Mixed) do
      record("other"+f,f,if f == Mixed then 1 else 0,4)
    // Preserve duplicate cases and permit reused atom labels with different targets.
    val base = Adapter.solve(Tree,0).asInstanceOf[Outcome.Sat]
    val replay = execute(Tree,0,2,new Steps:
      override def initial(f: Fixture,i: Int) = base
      override def next(s: Outcome.Sat) = Some(s)
    )
    require(replay.caseCount == 2 && replay.completion == Completion.case_limit)
    val replayed = com.google.gson.JsonParser.parseString(replay.partialData.get)
      .getAsJsonObject.getAsJsonArray("cases")
    val one = replayed.get(0).getAsJsonObject
    val two = replayed.get(1).getAsJsonObject
    require(one.remove("id") != two.remove("id") && one == two)
    require(run(Tree,0,1).completion == Completion.case_limit)
