"""Print Maven Central JAR inventory including inherited POM licenses."""
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path("work/m2/cache/https/repo.maven.apache.org/maven2")
def licenses(pom):
    doc = ET.parse(pom)
    names = [n.text.strip() for n in doc.findall("{*}licenses/{*}license/{*}name")]
    if names:
        return " | ".join(names)
    parent = doc.find("{*}parent")
    if parent is None:
        raise ValueError(pom)
    g,a,v = [parent.findtext("{*}"+k) for k in ("groupId","artifactId","version")]
    return licenses(root/g.replace(".","/")/a/v/f"{a}-{v}.pom")

for jar in sorted(root.rglob("*.jar")):
    print(sha256(jar.read_bytes()).hexdigest(),jar.relative_to(root),licenses(jar.with_suffix(".pom")),sep="\t")
