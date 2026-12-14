# syntax=docker/dockerfile:1.7
# Builder and runtime use pinned Debian Bookworm images for linux/amd64.
ARG PYTHON_IMAGE=python:3.14.5-slim-bookworm@sha256:a9bee15510a364124aa24692899d269835683b883de42f7ebec8c293cf679ccb
ARG RUNTIME_IMAGE=debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e

FROM ${PYTHON_IMAGE} AS python-runtime


FROM python-runtime AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1

WORKDIR /build

# uv is a build-only tool. Application dependencies remain fixed in uv.lock.
RUN pip install --no-cache-dir uv==0.11.16

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project


FROM builder AS test

COPY app ./app
COPY monitoring ./monitoring
COPY .github/scripts ./.github/scripts
COPY tests ./tests
RUN uv sync --frozen --all-groups --no-install-project \
    && uv run pytest -q


# Monitoring has a deliberately separate dependency environment: Evidently and
# Blob support never enter the inference image.
FROM python-runtime AS monitoring-builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1

WORKDIR /build
RUN pip install --no-cache-dir uv==0.11.16
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --group monitoring --no-install-project


FROM ${RUNTIME_IMAGE} AS runtime

ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1

WORKDIR /app

# Keep only runtime libraries from Debian. The Python builder and uv stay out
# of this stage; Python extensions require OpenSSL and FFI, while XGBoost uses
# the OpenMP ABI available in the Debian runtime.
RUN apt-get update \
    && apt-get upgrade --no-install-recommends --yes \
    && apt-get install --no-install-recommends --yes ca-certificates libffi8 libgomp1 libssl3 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 appuser \
    && useradd --system --uid 10001 --gid appuser --create-home --shell /usr/sbin/nologin appuser

COPY --from=python-runtime /usr/local /usr/local
COPY --from=builder /build/.venv /opt/venv
# The champion and source are immutable to the unprivileged serving process.
COPY app ./app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).close()"]

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]


FROM ${RUNTIME_IMAGE} AS monitoring-runtime

ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1

WORKDIR /app
RUN apt-get update \
    && apt-get upgrade --no-install-recommends --yes \
    && apt-get install --no-install-recommends --yes ca-certificates libffi8 libgomp1 libssl3 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 appuser \
    && useradd --system --uid 10001 --gid appuser --create-home --shell /usr/sbin/nologin appuser

COPY --from=python-runtime /usr/local /usr/local
COPY --from=monitoring-builder /build/.venv /opt/venv
COPY app ./app
COPY monitoring ./monitoring
USER appuser
CMD ["python", "-m", "monitoring.job"]
