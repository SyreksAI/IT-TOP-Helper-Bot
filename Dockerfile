FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bot.py .
ENV DB_PATH=/data/schedule.db
RUN mkdir /data
VOLUME /data
CMD ["python", "bot.py"]
