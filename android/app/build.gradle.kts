import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// La clé de signature reste hors du dépôt : cle/cle.properties (fichier, motdepasse, alias).
val cle = Properties().apply {
    rootProject.file("cle/cle.properties").takeIf { it.exists() }?.inputStream()?.use { load(it) }
}

android {
    namespace = "org.tousco.lacarte"
    compileSdk = 36
    defaultConfig {
        applicationId = "org.tousco.lacarte"
        minSdk = 26
        targetSdk = 36
        versionCode = 3
        versionName = "0.3"
        buildConfigField("boolean", "ESSAI", "false")
    }
    buildFeatures { buildConfig = true }
    if (cle.isNotEmpty()) signingConfigs.create("diffusion") {
        storeFile = rootProject.file("cle/" + cle.getProperty("fichier"))
        storePassword = cle.getProperty("motdepasse")
        keyAlias = cle.getProperty("alias")
        keyPassword = cle.getProperty("motdepasse")
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
            signingConfig = signingConfigs.findByName("diffusion")
        }
        // identique à la version diffusée, avec le journal et l'inspection de la page pour les essais automatiques
        create("essai") {
            initWith(getByName("release"))
            signingConfig = signingConfigs.getByName("debug")
            buildConfigField("boolean", "ESSAI", "true")
            matchingFallbacks += "release"
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

kotlin { compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) } }

dependencies {
    implementation("androidx.core:core-ktx:1.16.0")
    implementation("androidx.webkit:webkit:1.14.0")
}
