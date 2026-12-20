# AMX World Linux dedicated server. The packaged server from build-server is copied into ./server.
FROM ubuntu:24.04

# hadolint ignore=DL3008
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates netcat-openbsd procps \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10001 amx

WORKDIR /srv/amx
COPY --chown=amx:amx server/ ./
COPY --chown=amx:amx healthcheck.sh /usr/local/bin/healthcheck.sh
RUN chmod +x ./*.sh /usr/local/bin/healthcheck.sh

USER amx
EXPOSE 7777/udp
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD ["/usr/local/bin/healthcheck.sh"]
ENTRYPOINT ["./AMXWorldServer.sh", "-log", "-port=7777"]
