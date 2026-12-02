plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

val sharedAssetsOut = layout.buildDirectory.dir("generated/sharedAssets")
val repoAssetsDir = rootProject.projectDir.parentFile.resolve("assets")

val syncSharedAssets by tasks.registering(Sync::class) {
    from(repoAssetsDir) {
        include("cats/**", "plants/**", "christmas/**")
    }
    into(sharedAssetsOut)
}

android {
    namespace = "com.catgardener.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.catgardener.app"
        minSdk = 26
        targetSdk = 34
        versionCode = 1
        versionName = "1.0.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
        debug {
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-debug"
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }

    sourceSets {
        getByName("main") {
            assets.srcDir(sharedAssetsOut)
        }
    }

    androidResources {
        noCompress += "png"
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

tasks.configureEach {
    if (name == "preBuild" || (name.contains("Assets") && !name.contains("syncSharedAssets")) || name.startsWith("lint")) {
        dependsOn(syncSharedAssets)
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("com.google.android.material:material:1.12.0")

    testImplementation("junit:junit:4.13.2")
}
