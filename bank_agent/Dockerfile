# OnePledge bank agent: the program that runs inside one bank (SPEC 22).
# Build context: bank_agent. One image serves any bank: its code and name, its app role database URL,
# its token signing secret, the registry, key holder and outside records URLs and service keys, its
# member id and the registry's public keys all come from the environment at run time (the variables
# are listed in bank_agent/README.md); no secret is in any image layer. Provisioning, migrations,
# seeding and users are one-shot commands:
#   docker run ... onepledge-bank db migrate
#   docker run ... onepledge-bank users create --email E --name N --role R --password-env VAR
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    BIND_HOST=0.0.0.0 \
    PORT=8101

WORKDIR /app
COPY pyproject.toml README.md alembic.ini ./
COPY src ./src
COPY migrations ./migrations
RUN pip install --no-cache-dir . \
    && useradd --system --uid 10001 --no-create-home onepledge

USER onepledge
EXPOSE 8101
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/healthz', timeout=2)"

ENTRYPOINT ["onepledge-bank"]
CMD ["serve"]
