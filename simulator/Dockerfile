# FIX simulator for the course: the QuickFIX/J Executor acting as an exchange.
# It accepts FIX 4.2 and FIX 4.4 sessions on port 9876 and fills orders.
FROM maven:3.9-eclipse-temurin-17 AS deps
WORKDIR /build
COPY pom.xml .
RUN mvn -q -B dependency:copy-dependencies -DoutputDirectory=/build/lib

FROM eclipse-temurin:17-jre
WORKDIR /app
COPY --from=deps /build/lib /app/lib
COPY config /app/config
EXPOSE 9876
# Executor stops when stdin closes ("press <enter> to quit"), so feed it a stdin that never ends.
CMD ["sh", "-c", "tail -f /dev/null | exec java -cp '/app/lib/*' quickfix.examples.executor.Executor /app/config/executor.cfg"]
