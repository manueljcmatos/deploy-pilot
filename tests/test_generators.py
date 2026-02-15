"""Tests for Docker generators."""

import pytest

from deploypilot.detector import Stack
from deploypilot.generators import DockerfileGenerator, DockerComposeGenerator


class TestDockerfileGenerator:
    def test_node_dockerfile(self):
        stack = Stack(
            language="JavaScript",
            framework="Next.js",
            runtime="node:20-alpine",
            build_command="npm run build",
            start_command="npm start",
            port=3000,
            install_command="npm ci",
            dockerfile_base="node:20-alpine",
        )
        gen = DockerfileGenerator(stack)
        output = gen.generate()

        assert "FROM node:20-alpine" in output
        assert "npm ci" in output
        assert "npm run build" in output
        assert "EXPOSE 3000" in output
        assert "HEALTHCHECK" in output
        assert "appuser" in output

    def test_python_dockerfile(self):
        stack = Stack(
            language="Python",
            framework="FastAPI",
            runtime="python:3.12-slim",
            start_command="uvicorn app.main:app --host 0.0.0.0",
            port=8000,
            install_command="pip install -r requirements.txt",
            dockerfile_base="python:3.12-slim",
        )
        gen = DockerfileGenerator(stack)
        output = gen.generate()

        assert "FROM python:3.12-slim" in output
        assert "pip install" in output
        assert "EXPOSE 8000" in output
        assert "appuser" in output

    def test_go_dockerfile(self):
        stack = Stack(
            language="Go",
            framework="Go",
            runtime="golang:1.22-alpine",
            build_command="go build -o app .",
            start_command="./app",
            port=8080,
            install_command="go mod download",
            dockerfile_base="golang:1.22-alpine",
        )
        gen = DockerfileGenerator(stack)
        output = gen.generate()

        assert "FROM golang:1.22-alpine" in output
        assert "CGO_ENABLED=0" in output
        assert "distroless" in output
        assert "EXPOSE 8080" in output

    def test_rust_dockerfile(self):
        stack = Stack(
            language="Rust",
            framework="Rust",
            runtime="rust:1.75-slim",
            build_command="cargo build --release",
            start_command="./target/release/app",
            port=8080,
            dockerfile_base="rust:1.75-slim",
        )
        gen = DockerfileGenerator(stack)
        output = gen.generate()

        assert "FROM rust:1.75-slim" in output
        assert "cargo build --release" in output
        assert "debian:bookworm-slim" in output

    def test_static_dockerfile(self):
        stack = Stack(
            language="HTML",
            framework="Static Site",
            runtime="nginx:alpine",
            dockerfile_base="nginx:alpine",
            port=80,
        )
        gen = DockerfileGenerator(stack)
        output = gen.generate()

        assert "FROM nginx:alpine" in output
        assert "EXPOSE 80" in output


class TestDockerComposeGenerator:
    def test_basic_compose(self):
        stack = Stack(
            language="Python",
            framework="FastAPI",
            port=8000,
        )
        gen = DockerComposeGenerator(stack)
        output = gen.generate()

        assert 'version: "3.9"' in output
        assert "8000:8000" in output
        assert "healthcheck" in output
