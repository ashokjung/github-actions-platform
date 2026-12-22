# Example: Java library (Gradle)

Consumer example for `java-ci.yml` with `build-tool: gradle`. The platform
injects JaCoCo and Checkstyle through an init script
(`configs/java/platform.init.gradle`), so `build.gradle` stays minimal.

```bash
./gradlew build
```
