FROM node:22-bookworm-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb
RUN apt-get update && apt-get install -y --no-install-recommends python3 ca-certificates curl git && rm -rf /var/lib/apt/lists/*
RUN npm install -g @openai/codex@0.164.0
RUN useradd -m -u 1001 agent && mkdir -p /workspace /logs/verifier /logs/agent /logs/artifacts && chown agent:agent /workspace /logs/agent /logs/artifacts && chmod 700 /logs/verifier
WORKDIR /workspace
COPY agent-entrypoint.sh /usr/local/bin/agent-entrypoint
ENTRYPOINT ["/usr/local/bin/agent-entrypoint"]
CMD ["sleep","infinity"]
