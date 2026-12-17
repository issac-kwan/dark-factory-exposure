FROM python:3.12-slim
WORKDIR /app
COPY domain.py legacy_domain.py versions.py service.py ./
COPY dashboard ./dashboard
ENV PYTHONUNBUFFERED=1 DATA_DIR=/app/data PORT=8080
RUN mkdir -p /app/data
EXPOSE 8080
CMD ["python", "service.py"]
