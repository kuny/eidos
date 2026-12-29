import java.io.*;
import java.net.*;
import java.nio.*;
import java.nio.file.*;
import java.util.*;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import static java.nio.file.Files.*;

// No Alloy classes. All workloads have a small independent ceiling.
public final class Boundary {
  static String cg(String key) throws IOException {
    return readString(Path.of("/sys/fs/cgroup",key)).trim();
  }
  static long cpu(String key) throws IOException {
    for (String row: cg("cpu.stat").split("\n"))
      if (row.startsWith(key+" ")) return Long.parseLong(row.split(" ")[1]);
    throw new IOException();
  }
  static void check(boolean ok) { if (!ok) throw new AssertionError(); }
  static void access() throws Exception {
    check(Runtime.version().feature()==17 && "Linux".equals(System.getProperty("os.name")));
    check(System.getenv("EIDOS_CANARY")==null && !exists(Path.of("/var/run/docker.sock")));
    check(!exists(Path.of("/Users")) && !exists(Path.of("/root/.docker")));
    Path tmp=Path.of("/tmp/test");
    check(!exists(tmp));
    writeString(tmp,"ok");
    check(readString(tmp).equals("ok"));
    createSymbolicLink(Path.of("/tmp/link"),Path.of("/etc/shadow"));
    for (String path:List.of("/etc/shadow","/tmp/../etc/shadow","/tmp/link","/Users/eidos-local-sentinel")) {
      try (var in=new FileInputStream(path)) { throw new AssertionError(); }
      catch(FileNotFoundException expected) {}
    }
    // /var/tmp is world-writable on the base image. Require a read-only mount.
    try { writeString(Path.of("/var/tmp/eidos-control"),"x"); throw new AssertionError(); }
    catch(FileSystemException denied) { check("Read-only file system".equals(denied.getReason())); }
    check(NetworkInterface.networkInterfaces().allMatch(n -> {
      try { return n.isLoopback(); } catch(IOException e) { throw new UncheckedIOException(e); }
    }));
    // Reserved documentation address. No DNS, no application data.
    try(var socket=new Socket()) {
      socket.connect(new InetSocketAddress("192.0.2.1",443),200);
      throw new AssertionError();
    } catch(SocketException e) { check(e.getMessage().contains("unreachable")); }
    System.out.println("files=denied network=unreachable tmp=private");
  }
  public static void main(String[] args) throws Exception {
    switch(args[0]) {
      case "manifest" -> {
        check(Runtime.version().toString().startsWith("17.0.21.1+2"));
        var sha=MessageDigest.getInstance("SHA-256");
        var root=Path.of("/app");
        try (var tree=walk(root)) {
          for (var f: tree.filter(Files::isRegularFile).sorted().toList()) {
            var hex=HexFormat.of().formatHex(sha.digest(readAllBytes(f)));
            System.out.println(hex+"  "+root.relativize(f));
          }
        }
      }
      case "access" -> access();
      case "cpu" -> {
        long start=cpu("nr_throttled"), used=cpu("usage_usec");
        long end=System.nanoTime()+1_500_000_000L;
        while(System.nanoTime()<end) Thread.onSpinWait();
        System.out.println("quota="+cg("cpu.max")+" throttled="+(cpu("nr_throttled")-start)
            +" usage_us="+(cpu("usage_usec")-used));
      }
      case "memory" -> {
        // Force off-heap pages. Never allocate more than 160 MiB.
        System.out.println("memory="+cg("memory.max")+" swap="+cg("memory.swap.max"));
        var keep=new ArrayList<ByteBuffer>();
        for(int i=0;i<160;i++) keep.add(ByteBuffer.allocateDirect(1<<20));
        throw new AssertionError();
      }
      case "family" -> {
        var kids=new ArrayList<Process>();
        for(int i=0;i<48;i++) {
          try { kids.add(new ProcessBuilder("/usr/bin/setsid","/bin/sleep","15").start()); }
          catch(IOException e) {
            if(!e.getMessage().contains("error=11")) throw e;
            break;
          } catch(OutOfMemoryError threadLimit) {
            // Each Process may require another JVM reaper thread.
            break;
          }
        }
        check(!kids.isEmpty() && kids.size()<48 && kids.stream().allMatch(Process::isAlive));
        check(Long.parseLong(cg("pids.events").split(" ")[1])>0);
        System.out.println("pids_denied kids="+kids.size()+" pids="+cg("pids.current"));
        Thread.sleep(12000);
      }
      case "crash" -> { writeString(Path.of("/tmp/test"),"x"); Runtime.getRuntime().halt(73); }
      case "output" -> { for(int i=0;i<128;i++) System.out.write(new byte[1024]); System.out.flush(); }
      case "size" -> { System.out.write(new byte[1024]); System.out.flush(); }
      default -> throw new IllegalArgumentException();
    }
  }
}
