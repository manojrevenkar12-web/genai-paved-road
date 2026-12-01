# Gateway image: the platform only. The lab and world are not installed in production images.
FROM python:3.12-slim AS build
WORKDIR /src
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir --prefix=/install . \
 && rm -rf /install/lib/python3.12/site-packages/paved/lab /install/lib/python3.12/site-packages/paved/world

FROM python:3.12-slim
RUN useradd --uid 10001 --create-home paved
COPY --from=build /install /usr/local
COPY config/platform.yaml config/redteam.yaml /app/config/
COPY templates /app/templates
COPY reports/routes.json /app/reports/routes.json
ENV PAVED_CONFIG=/app/config PAVED_TEMPLATES=/app/templates PAVED_REPORTS=/app/reports PAVED_HOST=0.0.0.0 PAVED_PORT=8700 PYTHONUNBUFFERED=1
USER 10001
EXPOSE 8700
HEALTHCHECK --interval=15s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8700/health')"
CMD ["python", "-c", "from paved.core.api import main; main()"]
