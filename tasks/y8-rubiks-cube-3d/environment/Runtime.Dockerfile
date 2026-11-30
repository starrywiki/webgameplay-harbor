FROM mcr.microsoft.com/playwright/python:v1.58.0-noble@sha256:678457c4c323b981d8b4befc57b95366bb1bb6aa30057b1269f6b171e8d9975a
COPY runtime/requirements.lock /opt/requirements.lock
RUN pip install --no-cache-dir -r /opt/requirements.lock
COPY game /opt/game
COPY runtime /opt/runtime
ENV PYTHONUNBUFFERED=1
WORKDIR /opt/runtime
CMD ["python","server.py"]
