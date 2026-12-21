FROM ghcr.io/astral-sh/uv:0.11.12@sha256:3a59a3cdd5f7c217faa36e32dbc7fddbb0412889c2a0a5229f6d790e5a019dd7 AS uv
FROM node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS node
FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2 AS python

FROM node AS web
WORKDIR /web
ENV NEXT_TELEMETRY_DISABLED=1 AGENTPROOF_CONTAINER=1
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./

FROM web AS local-web
RUN --network=none AGENTPROOF_MODE=local npm run build

FROM web AS demo-web
RUN --network=none AGENTPROOF_MODE=demo npm run build

FROM python AS deps
WORKDIR /srv
COPY --from=uv /uv /bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_NO_CACHE=1
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

FROM deps AS product
COPY README.md LICENSE alembic.ini ./
COPY src src
RUN uv sync --locked --no-dev --no-editable
COPY migrations migrations

FROM product AS seed
RUN uv sync --locked --no-editable
COPY ci/controls.py ci/
COPY release/seed.py release/
RUN --network=none AGENTPROOF_MODE=demo .venv/bin/python -m release.seed && chmod 0444 demo.db demo.sha256

FROM python AS runtime
WORKDIR /srv
ENV PATH="/srv/.venv/bin:${PATH}" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
COPY --from=node /usr/local/bin/node /usr/local/bin/node
RUN node --version
COPY LICENSE ./
COPY frontend/public web/public
COPY release/start.py release/
HEALTHCHECK --interval=15s --timeout=6s --start-period=30s --retries=3 CMD ["python","-m","release.start","check"]

FROM runtime AS local
COPY --from=product /srv/.venv .venv
COPY --from=product /srv/migrations migrations
COPY alembic.ini ./
COPY --from=local-web /web/.next/standalone web/
COPY --from=local-web /web/.next/static web/.next/static
RUN install -d -o 10001 -g 10001 -m 0700 /data
USER 10001:10001
EXPOSE 3000
ENTRYPOINT ["python","-m","release.start","local"]

# The default build is always the public, synthetic-only variant.
FROM runtime AS demo
COPY --from=deps /srv/.venv .venv
COPY --from=seed /srv/demo.db /srv/demo.sha256 ./
COPY release/demo_api.py release/
COPY --from=demo-web /web/.next/standalone web/
COPY --from=demo-web /web/.next/static web/.next/static
USER 10001:10001
EXPOSE 10000
ENTRYPOINT ["python","-m","release.start","demo"]
