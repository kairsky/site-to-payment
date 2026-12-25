# Показ: собирается в один файл.
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY web ./
RUN npm run build

# Сервер: показ, живой голос, ответы на вопросы и приём документов.
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY pyproject.toml ./
RUN python -c "import tomllib; print('\n'.join(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies']))" > /tmp/need.txt \
 && pip install --no-cache-dir -r /tmp/need.txt
COPY s2p ./s2p
COPY sql ./sql
COPY data/object.json data/contracts.json data/reports.json data/topics.npz data/questions*.txt ./data/
COPY data/day/docs.json ./data/day/docs.json
COPY --from=web /web/dist ./web/dist
RUN useradd --create-home app
USER app
EXPOSE 8777
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8777/api/health', timeout=2)"
CMD ["uvicorn", "s2p.api:app", "--host", "0.0.0.0", "--port", "8777"]
