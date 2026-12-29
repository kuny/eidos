package eidos

import edu.mit.csail.sdg.alloy4.A4Reporter
import edu.mit.csail.sdg.parser.CompUtil
import edu.mit.csail.sdg.translator.{A4Options, TranslateAlloyToKodkod}

object Smoke:
  def main(args: Array[String]): Unit =
    require(args.isEmpty && Runtime.version.feature == 17 && sys.props("os.name") == "Mac OS X")
    val world = CompUtil.parseEverything_fromString(A4Reporter.NOP, "sig A {} run { some A } for 1")
    val opts = new A4Options
    require(opts.solver.id() == "sat4j")
    val solution = TranslateAlloyToKodkod.execute_command(
      A4Reporter.NOP, world.getAllReachableSigs, world.getAllCommands.get(0), opts)
    require(solution.satisfiable())
    println(s"PASS JDK ${Runtime.version} ${opts.solver.id()} SAT")
