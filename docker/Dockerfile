FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8765 \
    C3PA_DB_PATH=/app/data/explorer.db

# Install Node.js 22 (for the full scripted test suite; matches CI and .nvmrc)
# + minimal runtime deps. Uses the NodeSource apt repo (amd64 and arm64).
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key \
       | gpg --dearmor -o /etc/apt/keyrings/nodesource.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_22.x nodistro main" \
       > /etc/apt/sources.list.d/nodesource.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

# Non-root runtime user.
RUN groupadd --system app && useradd --system --gid app --create-home --home-dir /home/app app

WORKDIR /app

# Install Python deps first for layer caching. requirements.lock is fully
# pinned with hashes and is the install source; requirements.txt stays the
# top-level input used to regenerate it.
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir --require-hashes -r requirements.lock

# Copy application source (filtered by .dockerignore).
COPY . .

# Bake a deterministic fixture DB into a seed location. The runtime entrypoint
# copies it into C3PA_DB_PATH only when the target is missing, so a host mount
# over /app/data (docker compose) does not mask the baked DB and can be
# overridden by supplying a real DB.
RUN mkdir -p /app/seed /app/data \
    && python tests/make_fixture_db.py --out /app/seed/explorer.db \
    && chown -R app:app /app

USER app

EXPOSE 8765

# Seed the default DB if missing (handles the /app/data volume-mount footgun),
# then exec the container command.
ENTRYPOINT ["/bin/sh","-c","mkdir -p /app/data && if [ ! -f \"$C3PA_DB_PATH\" ] && [ -f /app/seed/explorer.db ]; then cp /app/seed/explorer.db \"$C3PA_DB_PATH\"; fi; exec \"$@\"","--"]
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8765"]
