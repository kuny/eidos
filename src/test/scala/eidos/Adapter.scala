package eidos

import edu.mit.csail.sdg.alloy4.{A4Reporter, ErrorSyntax, ErrorType, Pos}
import edu.mit.csail.sdg.ast.Sig
import edu.mit.csail.sdg.parser.CompUtil
import edu.mit.csail.sdg.translator.{A4Options, A4Solution, TranslateAlloyToKodkod}
import scala.jdk.CollectionConverters.*
import scala.util.control.NonFatal

enum Problem:
  case Parse, Selection, Unsupported, Scope, Model, Solver, Internal

case class Bound(sig: String, upper: Int, exact: Boolean)
case class Audit(fixture: Fixture, index: Int, command: String, check: Boolean,
                 overall: Option[Int], bounds: Vector[Bound], depth: Int, width: Int)
enum Outcome:
  case Sat(audit: Audit, sigs: Vector[Sig], solution: A4Solution)
  case Unsat(audit: Audit)
  case Failed(reason: Problem, detail: String)

object Adapter:
  import Outcome.*
  // Reject explicit imports before CompUtil can resolve a path.
  private val comments = """(?s)/\*.*?\*/|(?m)(?:--|//)[^\r\n]*""".r
  private val temporal = """\b(always|after|eventually|until|releases|historically|once|before|since|triggered)\b|'|;""".r

  private[eidos] def failure(e: Throwable, solving: Boolean): Failed =
    val kind = e match
      case _: ErrorSyntax if solving => Problem.Scope
      case _: ErrorSyntax => Problem.Parse
      case _: ErrorType => Problem.Model
      case _ if solving => Problem.Solver
      case _ => Problem.Internal
    Failed(kind, e.getClass.getSimpleName)

  def solve(fixture: Fixture, index: Int): Outcome =
    if sys.props("os.name") != "Mac OS X" || Runtime.version.feature != 17 then
      return Failed(Problem.Unsupported, "requires macOS/JDK17")
    val code = comments.replaceAllIn(fixture.source, " ")
    if """\b(seq|String)\b""".r.findFirstIn(code).nonEmpty || code.contains(34.toChar) then
      return Failed(Problem.Unsupported, "seq or String")
    if """\bopen\b""".r.findFirstIn(code).nonEmpty then
      return Failed(Problem.Unsupported, "explicit module import")
    val world =
      try CompUtil.parseEverything_fromString(A4Reporter.NOP, fixture.source)
      catch case NonFatal(e) => return failure(e,false)
    val commands = world.getAllCommands
    if index < 0 || index >= commands.size then return Failed(Problem.Selection, "invalid index")
    val cmd = commands.get(index)
    if cmd.pos == Pos.UNKNOWN || cmd.pos.filename.isEmpty then
      return Failed(Problem.Selection, "implicit command")
    if temporal.findFirstIn(code).nonEmpty || commands.asScala.exists(_.formula.hasTemporal()) then
      return Failed(Problem.Unsupported, "temporal expression")
    if cmd.minprefix >= 0 || cmd.maxprefix >= 0 then
      return Failed(Problem.Scope, "steps in static model")
    if code.contains("..") || cmd.scope.asScala.exists(b =>
        b.startingScope != b.endingScope || b.increment != 1) then
      return Failed(Problem.Unsupported, "range or increment")
    val reachable = world.getAllReachableSigs
    val sigs = reachable.asScala.filterNot(_.builtin).toVector
    if sigs.exists(s => !s.isTopLevel || s.isSubset != null || s.isVariable != null ||
        s.getFields.asScala.exists(_.isVariable != null)) then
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
      case NonFatal(e) => failure(e,true)
