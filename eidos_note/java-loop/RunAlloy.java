import edu.mit.csail.sdg.alloy4.A4Reporter;
import edu.mit.csail.sdg.parser.CompUtil;
import edu.mit.csail.sdg.ast.Command;
import edu.mit.csail.sdg.ast.Module;
import edu.mit.csail.sdg.translator.A4Options;
import edu.mit.csail.sdg.translator.A4Solution;
import edu.mit.csail.sdg.translator.TranslateAlloyToKodkod;

/**
 * Minimal Eidos-style harness: feed an .als file, execute every command
 * (run and check), write each first solution as Alloy XML.
 * The same shape as the user's iPhone harness (Java + Alloy JAR + shell),
 * reproduced on this machine so the full loop can be closed here.
 *
 * Usage: java RunAlloy <model.als> <outDir>
 * Output: outDir/solution-<i>.xml plus one stdout line per command:
 *   CMD <i> kind=<run|check> sat=<true|false> cmd=<command text>
 */
public class RunAlloy {
    public static void main(String[] args) throws Exception {
        String filename = args[0];
        String outDir = args[1];
        A4Reporter rep = new A4Reporter();
        Module world = CompUtil.parseEverything_fromFile(rep, null, filename);
        A4Options opt = new A4Options();
        // solver stays at the Alloy 6 default (SATFactory.DEFAULT = Sat4J,
        // pure Java, no native library needed).
        java.io.PrintWriter manifest = new java.io.PrintWriter(
                new java.io.FileWriter(outDir + "/manifest.txt"));
        int i = 0;
        for (Command cmd : world.getAllCommands()) {
            long t0 = System.currentTimeMillis();
            A4Solution sol = TranslateAlloyToKodkod.execute_command(
                    rep, world.getAllReachableSigs(), cmd, opt);
            long ms = System.currentTimeMillis() - t0;
            String kind = cmd.check ? "check" : "run";
            String line = "CMD " + i + " kind=" + kind
                    + " sat=" + sol.satisfiable()
                    + " solveMs=" + ms
                    + " cmd=" + cmd.toString();
            System.out.println(line);
            manifest.println(line);
            if (sol.satisfiable()) {
                // NOTE: Alloy 6.2.0's one-arg writeXML passes a null
                // extraSkolems iterable internally and NPEs; the two-arg
                // overload with an empty list works.
                sol.writeXML(outDir + "/solution-" + i + ".xml",
                        java.util.Collections.emptyList());
            }
            i++;
        }
        manifest.close();
    }
}
