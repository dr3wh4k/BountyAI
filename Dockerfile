FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 BOUNTY_DB=/data/bounty.sqlite3 BOUNTY_BIND=0.0.0.0 BOUNTY_INBOX=/inbox
ARG INSTALL_CLAUDE=0
RUN groupadd -g 10001 bounty && useradd -u 10001 -g bounty -m bounty && mkdir /data /inbox /lab-outbox && chown bounty:bounty /data /inbox /lab-outbox
# Opt-in CLI installation at build time; runtime is not privileged.
RUN if [ "$INSTALL_CLAUDE" = "1" ]; then apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*; fi
USER bounty
ENV HOME=/home/bounty
RUN if [ "$INSTALL_CLAUDE" = "1" ]; then curl -fsSL https://claude.ai/install.sh -o /tmp/install-claude.sh && bash /tmp/install-claude.sh && rm /tmp/install-claude.sh && /home/bounty/.local/bin/claude --version; fi
ENV PATH=/home/bounty/.local/bin:$PATH
COPY bountyai bountyai
COPY knowledge knowledge
COPY examples examples
EXPOSE 8080
CMD ["python","-m","bountyai.web"]
