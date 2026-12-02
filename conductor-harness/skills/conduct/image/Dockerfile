# conductor-cc: interactive Claude Code (pinned) in tmux, driven from the host, with marker hooks.
# Base image only. Project tools (CLIs, MCP servers, plugins) go in a project image: `ARG BASE` + `FROM ${BASE}`, built by build.sh.
FROM node:22-bookworm-slim
ARG CC_VERSION=2.1.330

# git: the simulated user's repo. tmux: Claude Code runs in it, driven by send-keys. curl: lets the AI check URLs plainly.
RUN apt-get update \
 && apt-get install -y --no-install-recommends git tmux ca-certificates procps less curl \
 && rm -rf /var/lib/apt/lists/*

# Pinned so a replay runs the same Claude Code; bump CC_VERSION deliberately and record it as a change between references.
RUN npm install -g @anthropic-ai/claude-code@${CC_VERSION}

ENV DISABLE_AUTOUPDATER=1 TERM=xterm-256color LANG=C.UTF-8

# Marker hooks (UserPromptSubmit, Stop, Notification -> /markers), settings, onboarding skipped (theme, trust, no account).
COPY hooks/mark.sh /opt/conductor/mark.sh
RUN chmod 755 /opt/conductor/mark.sh && mkdir -p /work /markers && chown node:node /work /markers
USER node
RUN mkdir -p /home/node/.claude/projects
COPY --chown=node:node settings.json /home/node/.claude/settings.json
COPY --chown=node:node claude.json /home/node/.claude.json
WORKDIR /work
CMD ["sleep", "infinity"]
