allprojects {
    repositories {
        google()
        mavenCentral()
    }
}

subprojects {
    if (project.path != ":app") {
        project.evaluationDependsOn(":app")
    }
    afterEvaluate {
        val androidExt = extensions.findByName("android")
        if (androidExt != null) {
            try {
                val setCompileSdk = androidExt.javaClass.getMethod(
                    "setCompileSdk",
                    Int::class.javaPrimitiveType,
                )
                setCompileSdk.invoke(androidExt, 36)
            } catch (_: Exception) {
                try {
                    val setCompileSdkVersion = androidExt.javaClass.getMethod(
                        "setCompileSdkVersion",
                        Int::class.javaPrimitiveType,
                    )
                    setCompileSdkVersion.invoke(androidExt, 36)
                } catch (_: Exception) {}
            }
        }
    }
}

tasks.register<Delete>("clean") {
    delete(rootProject.layout.buildDirectory)
}