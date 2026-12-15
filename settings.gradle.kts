rootProject.name = "Chronon"
include("chronon-core-java", "chronon-bridge", "chronon-benchmarks", "chronon-validation", "chronon-neoforge")
include("chronon-api", "chronon-scheduler")
// Plain JVM builds stay usable on machines without a game installation.
val host = providers.environmentVariable("CHRONON_HOST").orNull
val libraries = if (host == null) file(".local/libraries") else file("$host/libraries")
if (libraries.resolve("net/neoforged/neoforge/21.1.228").isDirectory) {
    include("chronon-library", "chronon-meter", "sensor-example", "press-example")
    project(":sensor-example").projectDir = file("examples/sensor-mod")
    project(":press-example").projectDir = file("examples/press-mod")
}
