"""Dockerfile and docker-compose generators tailored to detected stacks."""

from __future__ import annotations

import textwrap
from typing import Optional

from .detector import Stack


class DockerfileGenerator:
    """Generates optimized, multi-stage Dockerfiles based on the detected stack."""

    def __init__(self, stack: Stack, build_args: Optional[dict] = None):
        self.stack = stack
        self.build_args = build_args or {}

    def generate(self) -> str:
        """Return a complete Dockerfile as a string."""
        dispatch = {
            "JavaScript": self._node_dockerfile,
            "TypeScript": self._node_dockerfile,
            "Python": self._python_dockerfile,
            "Go": self._go_dockerfile,
            "Rust": self._rust_dockerfile,
            "HTML": self._static_dockerfile,
        }
        builder = dispatch.get(self.stack.language, self._generic_dockerfile)
        return builder()

    # ------------------------------------------------------------------
    # Node / TypeScript (multi-stage)
    # ------------------------------------------------------------------

    def _node_dockerfile(self) -> str:
        s = self.stack
        install = s.install_command or "npm ci"

        lines = [
            f"# ----- Stage 1: Dependencies -----",
            f"FROM {s.dockerfile_base} AS deps",
            f"WORKDIR /app",
            f"COPY package*.json ./",
        ]
        if "yarn" in install:
            lines.append("COPY yarn.lock ./")
        elif "pnpm" in install:
            lines.append("COPY pnpm-lock.yaml ./")
            lines.append("RUN corepack enable")
        lines.append(f"RUN {install}")

        if s.needs_build:
            lines += [
                f"",
                f"# ----- Stage 2: Build -----",
                f"FROM {s.dockerfile_base} AS builder",
                f"WORKDIR /app",
                f"COPY --from=deps /app/node_modules ./node_modules",
                f"COPY . .",
                f"RUN {s.build_command}",
            ]

        lines += [
            f"",
            f"# ----- Stage 3: Production -----",
            f"FROM {s.dockerfile_base} AS runner",
            f"WORKDIR /app",
            f"ENV NODE_ENV=production",
            f"",
            f"RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser",
            f"",
        ]

        if s.needs_build:
            # Copy build output
            if "next" in s.framework.lower():
                lines += [
                    f"COPY --from=builder /app/.next ./.next",
                    f"COPY --from=builder /app/public ./public",
                    f"COPY --from=builder /app/package.json ./",
                    f"COPY --from=deps /app/node_modules ./node_modules",
                ]
            else:
                lines += [
                    f"COPY --from=builder /app/dist ./dist",
                    f"COPY --from=builder /app/package.json ./",
                    f"COPY --from=deps /app/node_modules ./node_modules",
                ]
        else:
            lines += [
                f"COPY --from=deps /app/node_modules ./node_modules",
                f"COPY . .",
            ]

        lines += [
            f"",
            f"USER appuser",
            f"EXPOSE {s.port}",
            f"",
            f"HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \\",
            f"  CMD wget -qO- http://localhost:{s.port}/health || exit 1",
            f"",
            f'CMD ["{s.start_command.split()[0]}", '
            + ", ".join(f'"{w}"' for w in s.start_command.split()[1:])
            + "]",
        ]

        return "\n".join(lines) + "\n"

    # ------------------------------------------------------------------
    # Python (multi-stage)
    # ------------------------------------------------------------------

    def _python_dockerfile(self) -> str:
        s = self.stack
        install = s.install_command or "pip install -r requirements.txt"

        return textwrap.dedent(f"""\
            # ----- Stage 1: Dependencies -----
            FROM {s.dockerfile_base} AS builder
            WORKDIR /app

            ENV PYTHONDONTWRITEBYTECODE=1
            ENV PYTHONUNBUFFERED=1

            RUN pip install --upgrade pip
            COPY requirements.txt ./
            RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

            # ----- Stage 2: Production -----
            FROM {s.dockerfile_base} AS runner
            WORKDIR /app

            COPY --from=builder /install /usr/local
            COPY . .

            RUN useradd --create-home appuser
            USER appuser

            EXPOSE {s.port}

            HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \\
              CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:{s.port}/health')" || exit 1

            CMD {self._cmd_list(s.start_command)}
        """)

    # ------------------------------------------------------------------
    # Go (multi-stage with scratch)
    # ------------------------------------------------------------------

    def _go_dockerfile(self) -> str:
        s = self.stack
        return textwrap.dedent(f"""\
            # ----- Stage 1: Build -----
            FROM {s.dockerfile_base} AS builder
            WORKDIR /src

            COPY go.mod go.sum ./
            RUN {s.install_command}

            COPY . .
            RUN CGO_ENABLED=0 GOOS=linux go build -ldflags="-s -w" -o /app .

            # ----- Stage 2: Production -----
            FROM gcr.io/distroless/static-debian12 AS runner

            COPY --from=builder /app /app

            EXPOSE {s.port}
            USER nonroot:nonroot

            ENTRYPOINT ["/app"]
        """)

    # ------------------------------------------------------------------
    # Rust (multi-stage with scratch)
    # ------------------------------------------------------------------

    def _rust_dockerfile(self) -> str:
        s = self.stack
        return textwrap.dedent(f"""\
            # ----- Stage 1: Build -----
            FROM {s.dockerfile_base} AS builder
            WORKDIR /src

            COPY Cargo.toml Cargo.lock ./
            RUN mkdir src && echo 'fn main() {{}}' > src/main.rs
            RUN cargo build --release
            RUN rm -rf src

            COPY . .
            RUN cargo build --release

            # ----- Stage 2: Production -----
            FROM debian:bookworm-slim AS runner

            RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates \\
                && rm -rf /var/lib/apt/lists/*

            COPY --from=builder /src/target/release/app /usr/local/bin/app

            RUN useradd --create-home appuser
            USER appuser

            EXPOSE {s.port}

            HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \\
              CMD curl -f http://localhost:{s.port}/health || exit 1

            CMD ["app"]
        """)

    # ------------------------------------------------------------------
    # Static site
    # ------------------------------------------------------------------

    def _static_dockerfile(self) -> str:
        return textwrap.dedent("""\
            FROM nginx:alpine

            COPY . /usr/share/nginx/html

            EXPOSE 80

            HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \\
              CMD wget -qO- http://localhost/health || exit 1

            CMD ["nginx", "-g", "daemon off;"]
        """)

    # ------------------------------------------------------------------
    # Generic fallback
    # ------------------------------------------------------------------

    def _generic_dockerfile(self) -> str:
        s = self.stack
        return textwrap.dedent(f"""\
            FROM {s.dockerfile_base or 'ubuntu:22.04'}
            WORKDIR /app
            COPY . .
            EXPOSE {s.port}
            CMD {self._cmd_list(s.start_command)}
        """)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _cmd_list(command: str) -> str:
        """Convert a command string to Dockerfile CMD list format."""
        parts = command.split()
        return "[" + ", ".join(f'"{p}"' for p in parts) + "]"


class DockerComposeGenerator:
    """Generates a docker-compose.yml for local development and deployment."""

    def __init__(self, stack: Stack, config: Optional[object] = None):
        self.stack = stack
        self.config = config

    def generate(self) -> str:
        s = self.stack
        name = "app"
        if self.config and hasattr(self.config, "project_name"):
            name = self.config.project_name  # type: ignore[union-attr]

        replicas = 1
        if self.config and hasattr(self.config, "replicas"):
            replicas = self.config.replicas  # type: ignore[union-attr]

        compose = textwrap.dedent(f"""\
            version: "3.9"

            services:
              {name}:
                build:
                  context: .
                  dockerfile: Dockerfile
                ports:
                  - "{s.port}:{s.port}"
                environment:
                  - NODE_ENV=production
                restart: unless-stopped
                healthcheck:
                  test: ["CMD", "wget", "-qO-", "http://localhost:{s.port}/health"]
                  interval: 30s
                  timeout: 10s
                  retries: 3
                  start_period: 10s
                deploy:
                  replicas: {replicas}
                  restart_policy:
                    condition: on-failure
                    delay: 5s
                    max_attempts: 3
        """)

        return compose
