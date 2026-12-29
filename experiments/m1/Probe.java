import java.nio.file.*;
import java.util.*;
import edu.mit.csail.sdg.alloy4.*;
import edu.mit.csail.sdg.parser.CompUtil;
import edu.mit.csail.sdg.translator.*;

class Probe {
  public static void main(String[] args) throws Exception {
    var rep = new A4Reporter();
    for (String name : List.of("probes","fact","binary-tree","int-model")) {
      Path path = Path.of(name.startsWith("binary") || name.startsWith("int")
          ? "../../eidos_note/java-loop" : ".", name+".als");
      var world = CompUtil.parseEverything_fromFile(rep,null,path.toString());
      int index = 0;
      for (var cmd : world.getAllCommands()) {
        for (int depth : new int[]{0,1,2}) {
          var opt = new A4Options();
          opt.skolemDepth = depth;
          String id = name+"-"+index+"-"+depth;
          var sol = TranslateAlloyToKodkod.execute_command(rep,world.getAllReachableSigs(),cmd,opt);
          System.out.println(String.join("\t","CMD",id,cmd.toString(),opt.solver.toString(),
              ""+sol.satisfiable(),""+cmd.pos.substring(Files.readString(path))));
          if (!sol.satisfiable()) continue;
          for (var v : sol.getAllSkolems()) {
            var ts = (A4TupleSet)sol.eval(v);
            var rows = new ArrayList<String>();
            for (var t : ts) {
              var row = new ArrayList<String>();
              for(int i=0;i<t.arity();i++) row.add(t.atom(i));
              rows.add(String.join(",",row));
            }
            System.out.println(String.join("\t","VAR",id,v.label,v.pos.y+":"+v.pos.x,
                ""+ts.arity(),rows.isEmpty() ? "[]" : String.join(";",rows)));
          }
          sol.writeXML("results/"+id+".xml",Collections.emptyList());
        }
        index++;
      }
    }
  }
}
