package eidos

import edu.mit.csail.sdg.ast.{Sig, Type}
import edu.mit.csail.sdg.translator.A4TupleSet
import scala.jdk.CollectionConverters.*
import scala.collection.mutable
import scala.util.control.NonFatal

enum Rejection:
  case Unsupported, Invalid, Internal

object Extract:
  // Reviewed, fixed check bodies only. Any source change invalidates the evidence.
  private val reviewed = Map(
    (Fixture.Tree,1) -> ("3816274f3c9956cf5e107f6fbd22021de0e6ac9dba9fdfe5200543809d85db62",Set("$EveryNodeHasLeft_n")),
    (Fixture.WitnessInt,0) -> ("bcc2d3da87bc7d80011566ea845ec6623b090e4e347bc6e1df5331b17e389556",Set("$Negative_i")),
    (Fixture.Multi,0) -> ("874259a1a47179c831f729ee56d9102c93467c2234b8de4f44b7701d4f021ae4",Set("$G_g")),
    (Fixture.Nested,0) -> ("7894d114855440732227521bb507e3a5f9e77250ad3989773e9717d08a76ea49",Set("$N_y")),
    (Fixture.Plain,0) -> ("c74b894e86ef594eb38be6271918f321a7e9f031c924d923def4d597ac86f566",Set.empty[String]))
  def snapshot(f: Fixture): String =
    java.util.HexFormat.of.formatHex(java.security.MessageDigest.getInstance("SHA-256")
      .digest(f.source.getBytes(java.nio.charset.StandardCharsets.UTF_8)))

  def apply(sat: Outcome.Sat): Either[Rejection,GraphData] =
    val a = sat.audit
    val sol = sat.solution
    try
      require(sol.satisfiable() && sol.getMaxTrace == -1 && sol.getMinTrace == -1 && sol.getOriginalCommand == a.command && sol.getBitwidth == a.width)
      val atoms = mutable.Map.empty[String,Atom]
      def label(s: Sig): String =
        if s == Sig.SIGINT then "Int"
        else
          require(sat.sigs.contains(s) && s.label.startsWith("this/"))
          s.label.stripPrefix("this/")
      for s <- sat.sigs; tuple <- sol.eval(s).asScala do
        require(tuple.arity() == 1 && tuple.sig(0) == s)
        val id = tuple.atom(0)
        require(!atoms.contains(id))
        atoms(id) = Atom(id,label(s))
      def table(name: String, typ: Type, tuples: A4TupleSet): Table =
        val products = typ.fold().asScala
        if products.size != 1 || products.head.asScala.exists(s => s != Sig.SIGINT && !sat.sigs.contains(s)) then
          throw new UnsupportedOperationException("unsupported product")
        val columns = products.head.asScala.map(label).toVector
        require(columns.nonEmpty && columns.size == tuples.arity())
        val rows = tuples.asScala.map { t =>
          require(t.arity() == columns.size)
          Vector.tabulate(t.arity()) { i =>
            val id = t.atom(i)
            val actual = if t.sig(i) == Sig.SEQIDX then Sig.SIGINT else t.sig(i)
            require(label(actual) == columns(i))
            if actual == Sig.SIGINT then
              val n = Atom(id,"Int",Some(id.toInt))
              require(atoms.getOrElseUpdate(id,n) == n)
            id
          }
        }.toVector
        Table(name,columns,rows.sortBy(_.mkString("\u0000")))
      val fields = for s <- sat.sigs; f <- s.getFields.asScala yield
        table(label(s)+"."+f.label,f.`type`(),sol.eval(f))
      val sk = if !a.check then Vector.empty else
        val vars = sol.getAllSkolems.asScala.toVector
        val values = vars.map(v => v -> sol.eval(v).asInstanceOf[A4TupleSet])
        if values.exists((_,ts) => ts.arity() == 0 || ts.size() == 0) then
          return Left(Rejection.Unsupported)
        if !reviewed.get((a.fixture,a.index)).contains((snapshot(a.fixture),vars.map(_.label).toSet)) ||
           a.depth != 1 then return Left(Rejection.Unsupported)
        values.map((v,ts) => table(v.label,v.`type`(),ts))
      val result = GraphData(atoms.values.toVector.sortBy(_.id),fields.sortBy(_.name),sk.sortBy(_.name))
      result.validate(a)
      Right(result)
    catch
      case _: UnsupportedOperationException => Left(Rejection.Unsupported)
      case _: IllegalArgumentException => Left(Rejection.Invalid)
      case NonFatal(_) => Left(Rejection.Internal)
