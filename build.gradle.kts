plugins { base }

val core = project(":chronon-core-java")
val bridge = project(":chronon-bridge")
val validation = project(":chronon-validation")
val bench = project(":chronon-benchmarks")
val apiProject = project(":chronon-api")
val scheduler = project(":chronon-scheduler")

// The server adapter is compiled against the exact local installation by tools/run.py.
configure(listOf(core, bridge, validation, bench, apiProject, scheduler)) {
    apply(plugin = "java-library")
    extensions.configure<JavaPluginExtension> {
        toolchain.languageVersion.set(JavaLanguageVersion.of(21))
    }
    tasks.withType<JavaCompile>().configureEach {
        options.encoding = "UTF-8"
        options.release.set(21)
    }
}
bridge.dependencies.add("implementation", core)
validation.dependencies.add("implementation", core)
validation.dependencies.add("implementation", bridge)
validation.dependencies.add("implementation", apiProject)
validation.dependencies.add("implementation", scheduler)
bench.dependencies.add("implementation", bridge)

val nativeBuild = tasks.register<Exec>("nativeBuild") {
    commandLine("cargo", "build", "--release", "--locked")
}
val rustTests = tasks.register<Exec>("rustTests") {
    commandLine("cargo", "test", "--locked")
}
val library = file("target/release/" + System.mapLibraryName("chronon_bridge"))

fun Project.runner(task: String, entry: String, useNative: Boolean) =
    tasks.register<JavaExec>(task) {
        val sources = project.extensions.getByType<SourceSetContainer>()
        classpath = sources.named("main").get().runtimeClasspath
        mainClass.set(entry)
        if (useNative) {
            dependsOn(nativeBuild)
            systemProperty("chronon.native", library.absolutePath)
        }
    }

val sensors = validation.runner("sensors", "SensorTest", false)
val javaOnly = validation.runner("javaBatch", "BatchTest", false)
val both = validation.runner("nativeBatch", "BatchTest", true)
both.configure {
    jvmArgs("-Xcheck:jni")
    args("native")
}
val spatial = validation.runner("spatial", "SpatialTest", false)
val scheduling = validation.runner("scheduling", "SchedulerTest", false)
tasks.check { dependsOn(sensors, javaOnly, spatial, scheduling) }
tasks.register("nativeCheck") { dependsOn(sensors, both, rustTests) }
val replays = (1..3).map { fork ->
    bench.runner("replay$fork", "chronon.bench.Compare", true).apply {
        configure {
            jvmArgs("-Xms256m", "-Xmx256m", "-XX:+UseG1GC")
            args(rootProject.file(".local/kernel/$fork.csv").absolutePath, fork.toString())
        }
    }
}
bench.tasks.register("compare") { dependsOn(replays) }
project(":chronon-neoforge") {
    tasks.register<Exec>("labJar") {
        workingDir = rootProject.projectDir
        commandLine("python", "tools/build_host.py")
    }
}
tasks.assemble { dependsOn(":chronon-core-java:jar", ":chronon-bridge:jar", ":chronon-benchmarks:jar", ":chronon-scheduler:jar") }

// Build a standalone NeoForge library and a consumer against its *published jar*.
findProject(":chronon-library")?.let { libraryProject ->
    val example = project(":sensor-example")
    val press = project(":press-example")
    val meter = project(":chronon-meter")
    val host = providers.environmentVariable("CHRONON_HOST").orNull
    val libs = if (host == null) file(".local/libraries") else file("$host/libraries")
    val patched = libs.resolve("net/neoforged/neoforge/21.1.228/neoforge-21.1.228-server.jar")
    val jars = fileTree(libs) {
        include("**/*.jar")
        exclude("**/*-unpacked.jar", "**/*-slim.jar")
    }
    configure(listOf(libraryProject, example, press, meter)) {
        apply(plugin = "java-library")
        version = if (this == example || this == meter) "0.1.0-alpha.1" else "0.1.0-alpha.5"
        extensions.configure<JavaPluginExtension> {
            toolchain.languageVersion.set(JavaLanguageVersion.of(21))
        }
        tasks.withType<JavaCompile>().configureEach {
            options.encoding = "UTF-8"
            options.release.set(21)
            options.compilerArgs.add("-proc:none")
        }
        dependencies.add("compileOnly", files(patched, jars))
    }
    libraryProject.dependencies.add("compileOnly", apiProject)
    libraryProject.dependencies.add("compileOnly", scheduler)
    for (mod in listOf(libraryProject, meter)) {
        mod.tasks.named<ProcessResources>("processResources") {
            inputs.property("modVersion", mod.version)
            filesMatching("META-INF/neoforge.mods.toml") {
                expand("modVersion" to mod.version)
            }
        }
    }
    val meterJar = meter.tasks.named<Jar>("jar") {
        archiveBaseName.set("chronon-meter-neoforge-1.21.1")
        isPreserveFileTimestamps = false
        isReproducibleFileOrder = true
    }
    val meterSets = meter.extensions.getByType<SourceSetContainer>()
    val meterTests = meterSets.create("validation") {
        compileClasspath += meterSets.getByName("main").output
        runtimeClasspath += meterSets.getByName("main").output
    }
    val windowTest = meter.tasks.register<JavaExec>("windowTest") {
        classpath = meterTests.runtimeClasspath
        mainClass.set("dev.chronon.meter.WindowTest")
    }
    meter.tasks.named("test") { dependsOn(windowTest) }
    tasks.check { dependsOn(windowTest) }
    meter.tasks.register<Copy>("export") {
        dependsOn(windowTest)
        from(meterJar)
        into(rootProject.file("dist"))
    }
    val modJar = libraryProject.tasks.named<Jar>("jar") {
        archiveBaseName.set("chronon-neoforge-1.21.1")
        from(apiProject.extensions.getByType<SourceSetContainer>().named("main").get().output)
        from(scheduler.extensions.getByType<SourceSetContainer>().named("main").get().output)
        isPreserveFileTimestamps = false
        isReproducibleFileOrder = true
    }
    libraryProject.tasks.register<Copy>("export") {
        from(modJar)
        into(rootProject.file("dist"))
    }
    for (consumer in listOf(example, press)) {
        consumer.dependencies.add("compileOnly", files(modJar))
        val sets = consumer.extensions.getByType<SourceSetContainer>()
        val probeSources = sets.create("probe") {
            if (consumer == example) {
                sets.getByName("test").java.exclude("example/Probe.java")
                java.setSrcDirs(listOf(example.file("src/test/java")))
                java.include("example/Probe.java")
            }
            compileClasspath += sets.getByName("main").output
        }
        consumer.configurations.getByName("probeCompileOnly").extendsFrom(consumer.configurations.getByName("compileOnly"))
        consumer.tasks.register<Jar>("probeJar") {
            archiveClassifier.set("probe")
            from(sets.getByName("main").output, probeSources.output)
            isPreserveFileTimestamps = false
            isReproducibleFileOrder = true
        }
    }
    tasks.register("libraryTestJars") {
        dependsOn(modJar, ":sensor-example:jar", ":sensor-example:probeJar", ":press-example:jar", ":press-example:probeJar")
    }
}
