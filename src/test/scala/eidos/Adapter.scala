package eidos

import edu.mit.csail.sdg.alloy4.{A4Reporter, ErrorSyntax}
import edu.mit.csail.sdg.ast.Sig
import edu.mit.csail.sdg.parser.CompUtil
import edu.mit.csail.sdg.translator.{A4Options, A4Solution, TranslateAlloyToKodkod}
import scala.jdk.CollectionConverters.*
import scala.util.control.NonFatal

enum Problem:
  case Parse, Selection, Unsupported, Scope, Solver

case class Bound(sig: String, upper: Int, exact: Boolean)
case class Audit(fixture: Fixture, index: Int, command: String, check: Boolean,
                 overall: Option[Int], bounds: Vector[Bound], depth: Int, width: Int)
enum Outcome:
  case Sat(audit: Audit, sigs: Vector[Sig], solution: A4Solution)
  case Unsat(audit: Audit)
  case Failed(reason: Problem, detail: String)

object Adapter:
  import Outcome.*
  def solve(fixture: Fixture, index: Int): Outcome =
    if sys.props("os.name") != "Mac OS X" || Runtime.version.feature != 17 then
      return Failed(Problem.Unsupported, "requires macOS/JDK17")
    val world =
      try CompUtil.parseEverything_fromString(A4Reporter.NOP, fixture.source)
      catch case NonFatal(e) => return Failed(Problem.Parse, e.toString)
    val commands = world.getAllCommands
    if index < 0 || index >= commands.size then return Failed(Problem.Selection, "invalid index")
    val cmd = commands.get(index)
    val reachable = world.getAllReachableSigs
    val sigs = reachable.asScala.filterNot(_.builtin).toVector
    if sigs.exists(s => !s.isTopLevel || s.isSubset != null || s.isVariable != null) then
      return Failed(Problem.Unsupported, "inheritance, subset or mutable sig")
    try
      val options = new A4Options
      options.skolemDepth = 1
      require(options.solver.id() == "sat4j")
      val solution = TranslateAlloyToKodkod.execute_command(A4Reporter.NOP, reachable, cmd, options)
      val bounds = cmd.scope.asScala.map(b =>
        Bound(b.sig.label.stripPrefix("this/"), b.startingScope, b.isExact)).toVector
      val audit = Audit(fixture,index,cmd.toString,cmd.check,Option.when(cmd.overall >= 0)(cmd.overall),
        bounds,options.skolemDepth,solution.getBitwidth)
      if solution.satisfiable() then Sat(audit,sigs,solution) else Unsat(audit)
    catch
      case e: ErrorSyntax if e.toString.contains("You must specify a scope for sig") =>
        Failed(Problem.Scope, e.toString)
      case NonFatal(e) => Failed(Problem.Solver, e.toString)
