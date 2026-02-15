"""Stack detection engine -- analyzes project files to identify the technology stack."""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class Stack:
    """Represents a detected technology stack."""

    language: str = "unknown"
    framework: str = "unknown"
    runtime: str = "unknown"
    build_command: str = ""
    start_command: str = ""
    port: int = 3000
    dockerfile_base: str = ""
    install_command: str = ""

    @property
    def needs_build(self) -> bool:
        return bool(self.build_command)

    @property
    def summary(self) -> str:
        return f"{self.framework} ({self.language})"


class StackDetector:
    """Auto-detects project stack by analyzing project files.

    The detector follows a priority order:
      1. package.json          -> Node.js / TypeScript
      2. requirements.txt etc. -> Python
      3. go.mod                -> Go
      4. Cargo.toml            -> Rust
      5. index.html            -> Static site
    """

    def __init__(self, path: str):
        self.path = Path(path).resolve()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _exists(self, *filenames: str) -> bool:
        """Return True if any of the given filenames exist in the project root."""
        return any((self.path / f).exists() for f in filenames)

    def _read(self, filename: str) -> str:
        """Read a file from the project root. Returns '' if it does not exist."""
        fp = self.path / filename
        if fp.exists():
            return fp.read_text(errors="ignore")
        return ""

    def _read_json(self, filename: str) -> dict:
        """Read and parse a JSON file. Returns {} on failure."""
        text = self._read(filename)
        if text:
            try:
                return json.loads(text)
            except (json.JSONDecodeError, ValueError):
                pass
        return {}

    # ------------------------------------------------------------------
    # Main entry
    # ------------------------------------------------------------------

    def detect(self) -> Stack:
        """Detect the stack and return a Stack dataclass."""
        if self._exists("package.json"):
            return self._detect_node()
        if self._exists("requirements.txt", "Pipfile", "pyproject.toml", "setup.py"):
            return self._detect_python()
        if self._exists("go.mod"):
            return self._detect_go()
        if self._exists("Cargo.toml"):
            return self._detect_rust()
        if self._exists("index.html"):
            return Stack(
                language="HTML",
                framework="Static Site",
                runtime="nginx:alpine",
                start_command="nginx -g 'daemon off;'",
                port=80,
                dockerfile_base="nginx:alpine",
            )
        return Stack()

    # ------------------------------------------------------------------
    # Language-specific detectors
    # ------------------------------------------------------------------

    def _detect_node(self) -> Stack:
        pkg_text = self._read("package.json")
        pkg = self._read_json("package.json")
        deps = {
            **pkg.get("dependencies", {}),
            **pkg.get("devDependencies", {}),
        }

        stack = Stack(
            language="JavaScript",
            runtime="node:20-alpine",
            install_command="npm ci",
            dockerfile_base="node:20-alpine",
        )

        # --- Framework detection (order matters) ---
        if "next" in deps:
            stack.framework = "Next.js"
            stack.build_command = "npm run build"
            stack.start_command = "npm start"
            stack.port = 3000
        elif "nuxt" in deps or "nuxt3" in deps:
            stack.framework = "Nuxt.js"
            stack.build_command = "npm run build"
            stack.start_command = "npm start"
            stack.port = 3000
        elif "react-scripts" in deps:
            stack.framework = "React (CRA)"
            stack.build_command = "npm run build"
            stack.start_command = "npx serve -s build"
            stack.port = 3000
        elif "vite" in deps:
            stack.framework = "React (Vite)"
            stack.build_command = "npm run build"
            stack.start_command = "npx serve -s dist"
            stack.port = 3000
        elif "@angular/core" in deps:
            stack.framework = "Angular"
            stack.build_command = "npm run build"
            stack.start_command = "npx serve -s dist"
            stack.port = 4200
        elif "svelte" in deps or "@sveltejs/kit" in deps:
            stack.framework = "SvelteKit"
            stack.build_command = "npm run build"
            stack.start_command = "node build"
            stack.port = 3000
        elif "express" in deps:
            stack.framework = "Express.js"
            stack.start_command = "node index.js"
            stack.port = 4000
        elif "fastify" in deps:
            stack.framework = "Fastify"
            stack.start_command = "node index.js"
            stack.port = 3000
        elif "koa" in deps:
            stack.framework = "Koa"
            stack.start_command = "node index.js"
            stack.port = 3000
        else:
            stack.framework = "Node.js"
            stack.start_command = "node index.js"

        # --- Package manager detection ---
        if self._exists("yarn.lock"):
            stack.install_command = "yarn install --frozen-lockfile"
        elif self._exists("pnpm-lock.yaml"):
            stack.install_command = "pnpm install --frozen-lockfile"
        elif self._exists("bun.lockb"):
            stack.install_command = "bun install --frozen-lockfile"

        # --- TypeScript detection ---
        if "typescript" in deps or self._exists("tsconfig.json"):
            stack.language = "TypeScript"

        # --- Override start command if scripts.start is defined ---
        scripts = pkg.get("scripts", {})
        if "start" in scripts and stack.framework not in ("Express.js", "Fastify", "Koa", "Node.js"):
            stack.start_command = "npm start"

        return stack

    def _detect_python(self) -> Stack:
        stack = Stack(
            language="Python",
            runtime="python:3.12-slim",
            dockerfile_base="python:3.12-slim",
        )

        # Gather all dependency text for keyword matching
        reqs = (
            self._read("requirements.txt")
            + self._read("Pipfile")
            + self._read("pyproject.toml")
        ).lower()

        # --- Package manager ---
        if self._exists("Pipfile"):
            stack.install_command = "pipenv install --deploy --system"
        elif self._exists("poetry.lock"):
            stack.install_command = "pip install poetry && poetry install --no-dev"
        elif self._exists("requirements.txt"):
            stack.install_command = "pip install -r requirements.txt"
        else:
            stack.install_command = "pip install ."

        # --- Framework detection ---
        if "django" in reqs:
            stack.framework = "Django"
            stack.start_command = "gunicorn config.wsgi:application --bind 0.0.0.0:8000"
            stack.port = 8000
        elif "fastapi" in reqs:
            stack.framework = "FastAPI"
            stack.start_command = "uvicorn app.main:app --host 0.0.0.0 --port 8000"
            stack.port = 8000
        elif "flask" in reqs:
            stack.framework = "Flask"
            stack.start_command = "gunicorn app:app --bind 0.0.0.0:5000"
            stack.port = 5000
        elif "sanic" in reqs:
            stack.framework = "Sanic"
            stack.start_command = "sanic app.main:app --host 0.0.0.0 --port 8000"
            stack.port = 8000
        elif "tornado" in reqs:
            stack.framework = "Tornado"
            stack.start_command = "python main.py"
            stack.port = 8888
        else:
            stack.framework = "Python"
            stack.start_command = "python main.py"
            stack.port = 8000

        return stack

    def _detect_go(self) -> Stack:
        mod = self._read("go.mod")
        framework = "Go"

        if "github.com/gin-gonic/gin" in mod:
            framework = "Gin"
        elif "github.com/labstack/echo" in mod:
            framework = "Echo"
        elif "github.com/gofiber/fiber" in mod:
            framework = "Fiber"

        return Stack(
            language="Go",
            framework=framework,
            runtime="golang:1.22-alpine",
            build_command="go build -o app .",
            start_command="./app",
            port=8080,
            install_command="go mod download",
            dockerfile_base="golang:1.22-alpine",
        )

    def _detect_rust(self) -> Stack:
        cargo = self._read("Cargo.toml")
        framework = "Rust"

        if "actix-web" in cargo:
            framework = "Actix Web"
        elif "axum" in cargo:
            framework = "Axum"
        elif "rocket" in cargo:
            framework = "Rocket"

        return Stack(
            language="Rust",
            framework=framework,
            runtime="rust:1.75-slim",
            build_command="cargo build --release",
            start_command="./target/release/app",
            port=8080,
            install_command="cargo fetch",
            dockerfile_base="rust:1.75-slim",
        )
