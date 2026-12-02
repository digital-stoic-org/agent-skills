#!/usr/bin/env bash
# Build the base image conductor-cc:<CC_VERSION>, then optionally a project image on top of it. No token, no cost.
# Usage: [CC_VERSION=x.y.z] build.sh [project-image-dir [--build-arg K=V ...]]
#   project-image-dir: a folder whose Dockerfile starts with `ARG BASE` + `FROM ${BASE}` (adds your tools, plugins, MCP).
#   The project image is tagged $IMAGE (set IMAGE=<your-tag> before build.sh and every other script).
set -euo pipefail; . "$(dirname "$0")/common.sh"
img="$CONDUCTOR/image"; base="conductor-cc:${CC_VERSION}"
docker build -t "$base" --build-arg CC_VERSION="$CC_VERSION" "$img"
docker run --rm "$base" claude --version
if [ -n "${1:-}" ]; then
  dir="$(cd "$1" && pwd)"; shift
  [ "$IMAGE" != "$base" ] || { echo "set IMAGE=<project-tag> to build a project image" >&2; exit 2; }
  docker build -t "$IMAGE" --build-arg BASE="$base" "$@" "$dir"
fi
