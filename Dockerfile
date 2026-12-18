FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV DB_PATH=/app/db/visits.db
RUN mkdir /app/db
CMD ["sh","-c","python clean.py && python rank.py && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
