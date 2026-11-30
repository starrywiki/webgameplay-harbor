FROM mcr.microsoft.com/playwright/python:v1.58.0-noble
COPY runtime/requirements.lock /opt/requirements.lock
RUN pip install --no-cache-dir -r /opt/requirements.lock
COPY game /opt/game
COPY runtime /opt/runtime
ENV PYTHONUNBUFFERED=1
WORKDIR /opt/runtime
CMD ["python","server.py"]
