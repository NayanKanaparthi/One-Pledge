# OnePledge layer 1 harness image: provisioning, migrations, data generation and seeding (SPEC 22).
# Build context: the repository root (docker-compose.layer1.yml builds it for the one-shot
# `provision` service). It installs datagen, outside records, the bank agent and the harness at the
# versions of constraints.txt, so their administrative commands run inside the compose network. No
# secret is in any image layer: .env is mounted at run time and .dockerignore keeps it out of the
# build context.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /src
COPY constraints.txt ./
COPY datagen ./datagen
COPY outside_records ./outside_records
COPY bank_agent ./bank_agent
COPY evaluation ./evaluation
RUN pip install --no-cache-dir -c constraints.txt ./datagen ./outside_records ./bank_agent ./evaluation \
    && useradd --system --uid 10001 --no-create-home onepledge \
    && mkdir /work && chown onepledge /work

WORKDIR /work
USER onepledge
# A one-shot job serves no port: the health check proves the harness is installed and importable.
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import onepledge_evaluation"

ENTRYPOINT ["onepledge-eval"]
CMD ["--help"]
