FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 BOUNTY_DB=/data/bounty.sqlite3 BOUNTY_BIND=0.0.0.0
RUN groupadd -g 10001 bounty && useradd -u 10001 -g bounty -M bounty && mkdir /data && chown bounty:bounty /data
COPY bountyai bountyai
COPY knowledge knowledge
COPY examples examples
USER bounty
EXPOSE 8080
CMD ["python","-m","bountyai.web"]
