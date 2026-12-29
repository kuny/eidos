package eidos

import scala.util.control.NonFatal

/** Internal fixed-model execution. No external protocol or default limit. */
object Enumeration:
  enum Search:
    case unknown, sat, unsat
  enum Completion:
    case exhausted, case_limit, error
  enum Failure:
    case Initial(reason: Problem)
    case InvalidLimit, NonIncremental, Solver, Unsupported, Extraction, ContractViolation

  final class Result private[Enumeration] (
      val audit: Option[Audit], val search: Search, val completion: Completion,
      val caseCount: Int, val error: Option[Failure], payload: Option[String]):
    val data = payload.filter(_ => completion == Completion.exhausted)
    val partialData = payload.filter(_ => completion != Completion.exhausted && caseCount > 0)

  // Test seam for recording the exact solution before next(), and injecting failures.
  private[eidos] class Steps:
    def initial(f: Fixture, index: Int): Outcome = Adapter.solve(f,index)
    def incremental(current: Outcome.Sat): Boolean = current.solution.isIncremental
    def next(current: Outcome.Sat): Option[Outcome.Sat] =
      val solution = current.solution.next()
      if solution.satisfiable() then Some(current.copy(solution=solution)) else None
    def extract(current: Outcome.Sat): Either[Rejection,GraphData] = Extract(current)
    def beforeFinish(): Unit = ()

  def run(f: Fixture, index: Int, limit: Int): Result =
    execute(f,index,limit,new Steps)

  private[eidos] def execute(f: Fixture, index: Int, limit: Int, steps: Steps): Result =
    def initialFailure(reason: Failure) =
      new Result(None,Search.unknown,Completion.error,0,Some(reason),None)
    if limit <= 0 then return initialFailure(Failure.InvalidLimit)
    val first =
      try steps.initial(f,index)
      catch case NonFatal(_) => return initialFailure(Failure.Solver)
    first match
      case Outcome.Failed(reason,_) => initialFailure(Failure.Initial(reason))
      case Outcome.Unsat(a) => finish(a,Search.unsat,Vector.empty,Stop.End,steps)
      case s: Outcome.Sat =>
        val (verified,stop) = collect(s,limit,steps)
        finish(s.audit,Search.sat,verified,stop,steps)

  private enum Stop:
    case End, Limit
    case Failed(reason: Failure)

  private def collect(first: Outcome.Sat, limit: Int, steps: Steps)
      : (Vector[GraphData],Stop) =
    var accepted = Vector.empty[GraphData]
    var current = first
    while accepted.size < limit do
      val candidate =
        try steps.extract(current)
        catch case NonFatal(_) => return (accepted,Stop.Failed(Failure.Extraction))
      candidate match
        case Left(Rejection.Unsupported) => return (accepted,Stop.Failed(Failure.Unsupported))
        case Left(Rejection.Internal) => return (accepted,Stop.Failed(Failure.Extraction))
        case Left(Rejection.Invalid) => return (Vector.empty,Stop.Failed(Failure.ContractViolation))
        case Right(graph) =>
          try
            require(current.audit == first.audit)
            graph.validate(first.audit)
          catch case NonFatal(_) => return (Vector.empty,Stop.Failed(Failure.ContractViolation))
          accepted = accepted :+ graph
      if accepted.size == limit then return (accepted,Stop.Limit)
      try
        if !steps.incremental(current) then return (accepted,Stop.Failed(Failure.NonIncremental))
        steps.next(current) match
          case None => return (accepted,Stop.End)
          case Some(s) => current = s
      catch case NonFatal(_) => return (accepted,Stop.Failed(Failure.Solver))
    throw new IllegalStateException("positive limit required")

  private def discarded(a: Audit, search: Search) =
    new Result(Some(a),search,Completion.error,0,Some(Failure.ContractViolation),None)

  private def finish(a: Audit, search: Search, verified: Vector[GraphData],
                     stop: Stop, steps: Steps): Result =
    val (completion,failure) = stop match
      case Stop.End => (Completion.exhausted,None)
      case Stop.Limit => (Completion.case_limit,None)
      case Stop.Failed(Failure.ContractViolation) => return discarded(a,search)
      case Stop.Failed(reason) => (Completion.error,Some(reason))
    try
      steps.beforeFinish()
      val payload = Option.when(verified.nonEmpty || completion == Completion.exhausted)(
        Json02.document(a,verified))
      new Result(Some(a),search,completion,verified.size,failure,payload)
    catch case NonFatal(_) => discarded(a,search)
