FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir boto3==1.38.23
COPY backup_replicate.py ./backup_replicate.py
COPY restore_offsite.py ./restore_offsite.py
CMD ["python", "-u", "backup_replicate.py"]
