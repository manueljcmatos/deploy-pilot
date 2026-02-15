"""Tests for the StackDetector engine."""

import json
import os
import tempfile
from pathlib import Path

import pytest

from deploypilot.detector import Stack, StackDetector


# ------------------------------------------------------------------
# Fixtures
# ------------------------------------------------------------------

@pytest.fixture
def tmp_project(tmp_path):
    """Yield a temporary directory that acts as a project root."""
    return tmp_path


def _write(path: Path, filename: str, content: str = ""):
    """Helper to write a file inside a project directory."""
    fp = path / filename
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(content)


# ------------------------------------------------------------------
# Basic Stack dataclass
# ------------------------------------------------------------------

class TestStack:
    def test_default_values(self):
        stack = Stack()
        assert stack.language == "unknown"
        assert stack.framework == "unknown"
        assert stack.port == 3000

    def test_needs_build_true(self):
        stack = Stack(build_command="npm run build")
        assert stack.needs_build is True

    def test_needs_build_false(self):
        stack = Stack(build_command="")
        assert stack.needs_build is False

    def test_summary(self):
        stack = Stack(framework="Next.js", language="TypeScript")
        assert stack.summary == "Next.js (TypeScript)"


# ------------------------------------------------------------------
# Node.js / TypeScript Detection
# ------------------------------------------------------------------

class TestNodeDetection:
    def test_nextjs(self, tmp_project):
        pkg = {"dependencies": {"next": "14.0.0", "react": "18.0.0"}}
        _write(tmp_project, "package.json", json.dumps(pkg))

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "Next.js"
        assert stack.language == "JavaScript"
        assert stack.port == 3000
        assert stack.build_command == "npm run build"

    def test_nextjs_typescript(self, tmp_project):
        pkg = {
            "dependencies": {"next": "14.0.0"},
            "devDependencies": {"typescript": "5.0.0"},
        }
        _write(tmp_project, "package.json", json.dumps(pkg))
        _write(tmp_project, "tsconfig.json", "{}")

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "Next.js"
        assert stack.language == "TypeScript"

    def test_react_cra(self, tmp_project):
        pkg = {"dependencies": {"react-scripts": "5.0.0"}}
        _write(tmp_project, "package.json", json.dumps(pkg))

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "React (CRA)"

    def test_react_vite(self, tmp_project):
        pkg = {"devDependencies": {"vite": "5.0.0"}}
        _write(tmp_project, "package.json", json.dumps(pkg))

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "React (Vite)"
        assert "dist" in stack.start_command

    def test_express(self, tmp_project):
        pkg = {"dependencies": {"express": "4.18.0"}}
        _write(tmp_project, "package.json", json.dumps(pkg))

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "Express.js"
        assert stack.port == 4000

    def test_nuxtjs(self, tmp_project):
        pkg = {"dependencies": {"nuxt": "3.0.0"}}
        _write(tmp_project, "package.json", json.dumps(pkg))

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "Nuxt.js"

    def test_plain_node(self, tmp_project):
        pkg = {"dependencies": {"lodash": "4.17.21"}}
        _write(tmp_project, "package.json", json.dumps(pkg))

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "Node.js"

    def test_yarn_lockfile(self, tmp_project):
        pkg = {"dependencies": {"next": "14.0.0"}}
        _write(tmp_project, "package.json", json.dumps(pkg))
        _write(tmp_project, "yarn.lock", "")

        stack = StackDetector(str(tmp_project)).detect()
        assert "yarn" in stack.install_command

    def test_pnpm_lockfile(self, tmp_project):
        pkg = {"dependencies": {"next": "14.0.0"}}
        _write(tmp_project, "package.json", json.dumps(pkg))
        _write(tmp_project, "pnpm-lock.yaml", "")

        stack = StackDetector(str(tmp_project)).detect()
        assert "pnpm" in stack.install_command


# ------------------------------------------------------------------
# Python Detection
# ------------------------------------------------------------------

class TestPythonDetection:
    def test_django(self, tmp_project):
        _write(tmp_project, "requirements.txt", "django==5.0\ngunicorn==21.2\n")

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "Django"
        assert stack.language == "Python"
        assert stack.port == 8000
        assert "gunicorn" in stack.start_command

    def test_fastapi(self, tmp_project):
        _write(tmp_project, "requirements.txt", "fastapi==0.109.0\nuvicorn==0.27.0\n")

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "FastAPI"
        assert "uvicorn" in stack.start_command

    def test_flask(self, tmp_project):
        _write(tmp_project, "requirements.txt", "flask==3.0.0\ngunicorn==21.2\n")

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "Flask"
        assert stack.port == 5000

    def test_plain_python(self, tmp_project):
        _write(tmp_project, "requirements.txt", "requests==2.31.0\n")

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "Python"
        assert stack.start_command == "python main.py"

    def test_pipfile(self, tmp_project):
        _write(tmp_project, "Pipfile", "[packages]\ndjango = '*'\n")

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "Django"
        assert "pipenv" in stack.install_command

    def test_pyproject_toml(self, tmp_project):
        _write(tmp_project, "pyproject.toml", '[project]\ndependencies = ["fastapi"]\n')

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "FastAPI"


# ------------------------------------------------------------------
# Go Detection
# ------------------------------------------------------------------

class TestGoDetection:
    def test_plain_go(self, tmp_project):
        _write(tmp_project, "go.mod", "module example.com/app\n\ngo 1.22\n")

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.language == "Go"
        assert stack.framework == "Go"
        assert stack.port == 8080
        assert "go build" in stack.build_command

    def test_gin_framework(self, tmp_project):
        _write(tmp_project, "go.mod", "module app\n\nrequire github.com/gin-gonic/gin v1.9.0\n")

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "Gin"

    def test_echo_framework(self, tmp_project):
        _write(tmp_project, "go.mod", "module app\n\nrequire github.com/labstack/echo v4.0.0\n")

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "Echo"


# ------------------------------------------------------------------
# Rust Detection
# ------------------------------------------------------------------

class TestRustDetection:
    def test_plain_rust(self, tmp_project):
        _write(tmp_project, "Cargo.toml", '[package]\nname = "app"\nversion = "0.1.0"\n')

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.language == "Rust"
        assert stack.port == 8080
        assert "cargo build" in stack.build_command

    def test_actix_web(self, tmp_project):
        _write(tmp_project, "Cargo.toml", '[dependencies]\nactix-web = "4"\n')

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "Actix Web"

    def test_axum(self, tmp_project):
        _write(tmp_project, "Cargo.toml", '[dependencies]\naxum = "0.7"\n')

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "Axum"


# ------------------------------------------------------------------
# Static Site Detection
# ------------------------------------------------------------------

class TestStaticDetection:
    def test_static_html(self, tmp_project):
        _write(tmp_project, "index.html", "<html><body>Hello</body></html>")

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.framework == "Static Site"
        assert stack.language == "HTML"
        assert stack.port == 80
        assert "nginx" in stack.dockerfile_base


# ------------------------------------------------------------------
# Unknown Project
# ------------------------------------------------------------------

class TestUnknownDetection:
    def test_empty_directory(self, tmp_project):
        stack = StackDetector(str(tmp_project)).detect()
        assert stack.language == "unknown"
        assert stack.framework == "unknown"


# ------------------------------------------------------------------
# Priority: package.json takes precedence over other files
# ------------------------------------------------------------------

class TestPriorityOrder:
    def test_node_over_python(self, tmp_project):
        """If both package.json and requirements.txt exist, Node takes priority."""
        pkg = {"dependencies": {"express": "4.18.0"}}
        _write(tmp_project, "package.json", json.dumps(pkg))
        _write(tmp_project, "requirements.txt", "flask==3.0.0\n")

        stack = StackDetector(str(tmp_project)).detect()
        assert stack.language == "JavaScript"
        assert stack.framework == "Express.js"
