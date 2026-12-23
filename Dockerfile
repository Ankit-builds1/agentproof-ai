FROM ghcr.io/astral-sh/uv:0.11.12@sha256:3a59a3cdd5f7c217faa36e32dbc7fddbb0412889c2a0a5229f6d790e5a019dd7 AS uv
FROM node:24-alpine3.25@sha256:deb5d6677935319519001805859a80efb24b45a7e9e291f574809f3b938eba6f AS node
FROM python:3.12-alpine3.25@sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc AS python
RUN apk add --no-cache libstdc++=15.2.0-r9 libgcc=15.2.0-r9 \
    busybox=1.38.0-r13 busybox-binsh=1.38.0-r13 ssl_client=1.38.0-r13 \
    sqlite-libs=3.54.1-r1 krb5-libs=1.22.5-r0 \
    && python -m pip uninstall -y pip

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
# Ship bytecode. Without it every start recompiles all imports. Hash-based files stay reproducible.
ENV UV_PYTHON_DOWNLOADS=never UV_NO_CACHE=1 UV_COMPILE_BYTECODE=1 \
    PYC_INVALIDATION_MODE=UNCHECKED_HASH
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
RUN node --version && python -m compileall -q --invalidation-mode unchecked-hash \
    -x '/(ensurepip|idlelib|lib2to3|site-packages|test|tests|tkinter|turtledemo)/' /usr/local/lib/python3.12
COPY LICENSE ./
COPY release/compliance/OS-NOTICES.txt release/compliance/PYTHON-NOTICES.txt notices/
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
