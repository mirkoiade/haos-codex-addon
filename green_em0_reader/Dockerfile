FROM ghcr.io/openai/tunnel-client:v0.0.23 AS tunnel
FROM python:3.13-alpine
COPY --from=tunnel /usr/bin/tunnel-client /usr/bin/tunnel-client
COPY server.py launch.py /app/
RUN chmod 755 /app/server.py && tunnel-client --help >/dev/null
ENTRYPOINT ["/usr/local/bin/python3", "/app/launch.py"]
