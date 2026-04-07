FROM eclipse-temurin:21-jdk-jammy AS builder
WORKDIR /app
COPY backend/java-api/gradlew backend/java-api/build.gradle backend/java-api/settings.gradle* ./
COPY backend/java-api/gradle ./gradle
RUN ./gradlew dependencies --no-daemon
COPY backend/java-api/src ./src
RUN ./gradlew bootJar --no-daemon -x test

FROM eclipse-temurin:21-jre-jammy
WORKDIR /app
COPY --from=builder /app/build/libs/apex-java-api.jar app.jar
EXPOSE 8080
HEALTHCHECK --interval=30s CMD curl -f http://localhost:8080/actuator/health || exit 1
CMD ["java", "-XX:+UseG1GC", "-XX:MaxRAMPercentage=75", "-jar", "app.jar"]
