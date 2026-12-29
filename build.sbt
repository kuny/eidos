scalaVersion := "3.3.6"
name := "eidos"
Test / unmanagedJars += {
  val jar = baseDirectory.value / "work/m2/alloy.jar"
  val hash = java.security.MessageDigest.getInstance("SHA-256").digest(IO.readBytes(jar))
  require(java.util.HexFormat.of.formatHex(hash) == "6037cbeee0e8423c1c468447ed10f5fcf2f2743a2ffc39cb1c81f2905c0fdb9d", "Alloy digest mismatch")
  Attributed.blank(jar)
}
Test / run / fork := true
Test / javaOptions += "-Xmx512m"
Test / javaOptions += "-Dorg.slf4j.simpleLogger.defaultLogLevel=warn"
