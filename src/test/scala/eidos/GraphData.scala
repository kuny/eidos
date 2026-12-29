package eidos


case class Atom(id: String, sig: String, number: Option[Int] = None)
case class Table(name: String, columns: Vector[String], rows: Vector[Vector[String]])
case class GraphData(atoms: Vector[Atom], fields: Vector[Table], skolems: Vector[Table]):
  def validate(a: Audit): Unit =
    def unique(names: Vector[String]): Unit =
      require(names.forall(_.nonEmpty) && names.distinct.size == names.size)
    unique(atoms.map(_.id))
    unique(fields.map(_.name))
    unique(skolems.map(_.name))
    unique(a.bounds.map(_.sig))
    require(a.width > 0 && a.width <= 32)
    val limit = 1L << (a.width-1)
    val refs = atoms.map(t => t.id -> t.sig).toMap
    for t <- atoms do
      require(t.sig.nonEmpty && (t.sig == "Int") == t.number.isDefined)
      t.number.foreach(i => require(i.toString == t.id && i >= -limit && i < limit))
    def validateTable(t: Table): Unit =
      require(t.columns.forall(_.nonEmpty) && t.rows.distinct == t.rows)
      for row <- t.rows do
        require(row.size == t.columns.size)
        row.zip(t.columns).foreach((id,sig) => require(refs.get(id).contains(sig)))
    for t <- fields do
      require(t.columns.size >= 2 && t.name.startsWith(t.columns.head + "."))
      validateTable(t)
    for t <- skolems do
      require(a.check && t.name.startsWith("$") && t.columns.nonEmpty && t.rows.nonEmpty)
      validateTable(t)

object Json02:
  import com.google.gson.{JsonArray, JsonObject, JsonPrimitive, JsonElement}
  private def array(xs: Iterable[JsonElement]): JsonArray =
    val out = new JsonArray()
    xs.foreach(x => out.add(x))
    out
  private def strings(xs: Vector[String]) = array(xs.map(x => new JsonPrimitive(x)))
  def encode(a: Audit, graph: GraphData): String =
    document(a,Vector(graph))

  def document(a: Audit, graphs: Vector[GraphData]): String =
    val model = new JsonObject()
    model.addProperty("command",a.command)
    model.addProperty("intBitwidth",a.width)
    if a.bounds.nonEmpty then
      val scope = new JsonObject()
      a.bounds.foreach(b => scope.addProperty(b.sig,b.upper))
      model.add("scope",scope)
    val out = new JsonObject()
    out.addProperty("format","testera-output")
    out.addProperty("version","0.2")
    out.add("model",model)
    out.add("cases",array(graphs.zipWithIndex.map((g,i) => encodeCase(a,g,i+1))))
    out.toString

  private def encodeCase(a: Audit, graph: GraphData, ordinal: Int): JsonObject =
    graph.validate(a)
    val c = new JsonObject()
    c.addProperty("id","case-" + ordinal.toString.reverse.padTo(3,'0').reverse)
    c.addProperty("kind",if a.check then "counterexample" else "instance")
    c.add("atoms",array(graph.atoms.map { t =>
      val obj = new JsonObject()
      obj.addProperty("id",t.id)
      obj.add("sigs",strings(Vector(t.sig)))
      t.number.foreach(i => obj.addProperty("value",i))
      obj
    }))
    c.add("relations",array(graph.fields.map { t =>
      val obj = new JsonObject()
      obj.addProperty("field",t.name)
      obj.add("tuples",array(t.rows.map(strings)))
      obj
    }))
    if graph.skolems.nonEmpty then
      c.add("witnesses",array(for t <- graph.skolems; row <- t.rows yield
        val obj = new JsonObject()
        obj.addProperty("name",t.name)
        obj.add("atoms",strings(row))
        obj))
    c
