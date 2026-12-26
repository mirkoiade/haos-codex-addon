FROM ghcr.io/openai/tunnel-client:v0.0.23 AS tunnel
FROM python:3.13-alpine
RUN pip install --no-cache-dir --no-deps websockets==16.0
COPY --from=tunnel /usr/bin/tunnel-client /usr/bin/tunnel-client
COPY --chmod=0644 server.py launch.py house.py admin.py premium.py pmu.py advanced.py broker.py relay.py /app/
RUN chmod 755 /app /app/server.py /app/relay.py && tunnel-client --help >/dev/null
ENTRYPOINT ["/usr/local/bin/python3", "/app/launch.py"]
