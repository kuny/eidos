package eidos

import java.nio.file.{Files,Path}
import java.util.Base64
import java.nio.charset.StandardCharsets.UTF_8
import scala.jdk.CollectionConverters.*

/** Internal fixed trials. No model, path, output destination or solver parameters. */
object LinuxWorker:
  private def b64(bytes: Array[Byte]) = Base64.getEncoder.encodeToString(bytes)
  private def text(s: String) = b64(s.getBytes(UTF_8))

  private def regression(): Unit =
    Files.createDirectory(Path.of("target"))
    Smoke.main(Array.empty)
    AdapterTest.main(Array.empty)
    ConversionTest.main(Array.empty)
    EnumerationTest.main(Array.empty)
    val tree = Files.walk(Path.of("target"))
    try
      for p <- tree.iterator.asScala if Files.isRegularFile(p) do
        println(s"FILE\t$p\t${b64(Files.readAllBytes(p))}")
    finally tree.close()
    println("REGRESSION-END")

  def main(args: Array[String]): Unit =
    require(args.length == 1 && sys.props("os.name") == "Linux" && Runtime.version.feature == 17)
    if args(0) == "regression" then
      regression()
      return
    val Array(mode, token) = args(0).split(":",-1): @unchecked
    require(token.matches("[0-9a-f]{32}"))
    val (fixture,index,limit) = mode match
      case "run" => (Fixture.Tree,0,64)
      case "check" => (Fixture.Tree,1,64)
      case "unsat" | "afterUnsat" => (Fixture.Unsat,0,1)
      case "valid" => (Fixture.Valid,0,1)
      case "limited" => (Fixture.Tree,0,2)
      case "busy" => (Fixture.Items,0,10000)
      case "reject" | "halt" | "stall" | "broken" | "invalid" | "oom" | "over" | "secret" => (Fixture.Tree,0,4)
      case _ => throw new IllegalArgumentException()
    val hash = Extract.snapshot(fixture)
    def frame(s: String): Unit =
      println(s"$token\t$mode\t$hash\t$index\t$s")
      System.out.flush()
      if System.out.checkError() then Runtime.getRuntime.halt(74)
    val steps = new Enumeration.Steps:
      private var count = 0
      override def initial(f: Fixture,i: Int): Outcome =
        val first = super.initial(f,i)
        first match
          case s: Outcome.Sat => frame(s"sat\t${text(s.audit.command)}\t${s.audit.depth}\t${s.audit.width}")
          case Outcome.Unsat(a) => frame(s"unsat\t${text(a.command)}\t${a.depth}\t${a.width}")
          case _ => ()
        first
      override def beforeFinish(): Unit =
        if mode == "afterUnsat" then Runtime.getRuntime.halt(76)
        if mode == "reject" then throw new IllegalArgumentException()
      override def extract(s: Outcome.Sat): Either[Rejection, GraphData] =
        val result = super.extract(s)
        result.foreach { graph =>
          count += 1
          val file = Path.of("case.xml")
          s.solution.writeXML(file.toString,java.util.Collections.emptyList())
          val xml = b64(Files.readAllBytes(file))
          Files.delete(file)
          val json = Json02.encode(s.audit,graph)
          val payload = if mode == "invalid" && count == 2 then json.replace("instance","counterexample") else json
          frame(s"case\t$count\t$xml\t${text(payload)}")
          if count == 1 then mode match
            case "halt" => Runtime.getRuntime.halt(73)
            case "stall" => Thread.sleep(15000)
            case "broken" =>
              System.out.print("incomplete")
              System.out.flush()
              Runtime.getRuntime.halt(0)
            case "oom" =>
              val blocks = Array.fill(160)(java.nio.ByteBuffer.allocateDirect(1<<20))
              require(blocks.length == 160)
            case "over" => System.out.write(new Array[Byte](131072))
            case "secret" =>
              require(sys.env.get("EIDOS_CANARY").isEmpty)
              System.err.println("PRIVATE_DIAGNOSTIC_SENTINEL")
              Runtime.getRuntime.halt(75)
            case _ => ()
        }
        result

    val result = Enumeration.execute(fixture,index,limit,steps)
    if result.error.contains(Enumeration.Failure.ContractViolation) then
      frame("discard")
      Runtime.getRuntime.halt(77)
    require(result.error.isEmpty)
    frame(s"end\t${result.search}\t${result.completion}\t${result.caseCount}")
