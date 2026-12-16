FROM node:22-bookworm-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHON=/opt/venv/bin/python \
    HOST=0.0.0.0 \
    NODE_ENV=production

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/venv

WORKDIR /app

COPY requirements.txt ./requirements.txt
RUN /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

COPY web/package.json web/package-lock.json ./web/
RUN cd web && npm ci --include=dev

COPY . .
RUN cd web && npm run build

EXPOSE 3001
CMD ["node", "web/server/index.js"]
