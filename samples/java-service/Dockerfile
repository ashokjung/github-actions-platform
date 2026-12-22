# syntax=docker/dockerfile:1
# "Build once": CI builds and tests the JAR (java-ci.yml), docker-build.yml
# downloads that artifact into ./build-artifact and this file only packages it.
#
# Local build:  mvn -B package && mkdir -p build-artifact && cp target/*.jar build-artifact/ && docker build .
# Pin the base image by digest in production.
FROM eclipse-temurin:21-jre-alpine
# Pull in Alpine security fixes published since the base image was built.
RUN apk upgrade --no-cache && addgroup -S app && adduser -S app -G app
WORKDIR /app
COPY build-artifact/*.jar /app/app.jar
USER app
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1:8080/actuator/health/liveness || exit 1
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=75", "-jar", "/app/app.jar"]
