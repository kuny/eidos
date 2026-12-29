import edu.mit.csail.sdg.alloy4.A4Reporter;
import edu.mit.csail.sdg.parser.CompUtil;
import edu.mit.csail.sdg.ast.Command;
import edu.mit.csail.sdg.ast.Module;
import edu.mit.csail.sdg.translator.A4Options;
import edu.mit.csail.sdg.translator.A4Solution;
import edu.mit.csail.sdg.translator.TranslateAlloyToKodkod;

/** Enumerate up to N solutions per command (A4Solution.next()).
 *  Usage: java EnumAlloy <model.als> <outDir> <maxPerCommand>
 *  Writes outDir/enum-<cmdIdx>-<k>.xml ; manifest-enum.txt lists count + ms per command.
 *  Experiment only — not the Eidos Scala path. */
public class EnumAlloy {
    public static void main(String[] args) throws Exception {
        String filename = args[0];
        String outDir = args[1];
        int max = Integer.parseInt(args[2]);
        A4Reporter rep = new A4Reporter();
        Module world = CompUtil.parseEverything_fromFile(rep, null, filename);
        A4Options opt = new A4Options();
        java.io.PrintWriter manifest = new java.io.PrintWriter(
                new java.io.FileWriter(outDir + "/manifest-enum.txt"));
        int i = 0;
        for (Command cmd : world.getAllCommands()) {
            long t0 = System.currentTimeMillis();
            A4Solution sol = TranslateAlloyToKodkod.execute_command(
                    rep, world.getAllReachableSigs(), cmd, opt);
            int k = 0;
            while (sol.satisfiable() && k < max) {
                sol.writeXML(outDir + "/enum-" + i + "-" + k + ".xml",
                        java.util.Collections.emptyList());
                k++;
                if (k >= max) break;
                sol = sol.next();
            }
            long ms = System.currentTimeMillis() - t0;
            String line = "CMD " + i + " kind=" + (cmd.check ? "check" : "run")
                    + " enumerated=" + k + " totalMs=" + ms + " cmd=" + cmd.toString();
            System.out.println(line);
            manifest.println(line);
            i++;
        }
        manifest.close();
    }
}
