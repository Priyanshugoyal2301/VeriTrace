FROM python:3.12-slim
WORKDIR /app
COPY . .
# No pip install: VeriTrace is standard-library only.
RUN useradd --create-home veritrace && chown -R veritrace /app
USER veritrace
ENV PORT=8080
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')"
CMD ["python", "-m", "veritrace", "serve"]
