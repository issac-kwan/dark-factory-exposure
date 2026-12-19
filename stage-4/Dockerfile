FROM python:3.12-slim
WORKDIR /app
COPY temporal.py stage3_domain.py domain.py stage2_domain.py legacy_domain.py versions.py history.py bundles.py service.py ./
COPY dashboard ./dashboard
ENV PYTHONUNBUFFERED=1 DATA_DIR=/app/data PORT=8080
RUN mkdir -p /app/data
EXPOSE 8080
CMD ["python", "service.py"]
