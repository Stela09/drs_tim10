FROM python:3.14-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt "gunicorn>=23,<27"

RUN useradd --create-home drs && mkdir /app/reports && chown drs:drs /app/reports
COPY . .
USER drs
# Jedan proces drži Socket.IO konekcije i sobe u memoriji.
CMD ["sh", "-ec", "python -m flask --app app db upgrade && exec gunicorn --bind 0.0.0.0:5000 --workers 1 --threads 32 app:app"]
