"""YAML-based configuration manager for DeployPilot."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore[assignment]


DEFAULT_CONFIG = """\
# DeployPilot Configuration
# https://github.com/youruser/deploy-pilot

project:
  name: {name}

environments:
  production:
    url: ""
    target: docker
    replicas: 1
    health_check:
      path: /health
      interval: 30
      timeout: 10
    ssl:
      enabled: false
      provider: letsencrypt
    hooks:
      pre_deploy: []
      post_deploy: []

  staging:
    url: ""
    target: docker
    replicas: 1
    health_check:
      path: /health
      interval: 60
      timeout: 15
    hooks:
      pre_deploy: []
      post_deploy: []

deploy:
  strategy: rolling
  docker:
    registry: ""
    build_args: {{}}
  ssh:
    host: ""
    user: deploy
    key: ~/.ssh/id_rsa
"""


@dataclass
class Config:
    """Parsed deployment configuration."""

    project_name: str = "app"
    url: str = ""
    target: str = "docker"
    replicas: int = 1
    strategy: str = "rolling"

    # Health checks
    health_check_path: str = "/health"
    health_check_interval: int = 30
    health_check_timeout: int = 10

    # SSL
    ssl_enabled: bool = False
    ssl_provider: str = "letsencrypt"

    # Docker
    docker_registry: str = ""
    docker_build_args: Dict[str, str] = field(default_factory=dict)

    # SSH
    ssh_host: str = ""
    ssh_user: str = "deploy"
    ssh_key: str = "~/.ssh/id_rsa"

    # Hooks
    hooks_pre_deploy: List[str] = field(default_factory=list)
    hooks_post_deploy: List[str] = field(default_factory=list)

    # Internal
    _project_path: Path = field(default_factory=lambda: Path("."), repr=False)

    @property
    def ssh_target(self) -> str:
        """Return user@host string for SSH commands."""
        if self.ssh_host:
            return f"{self.ssh_user}@{self.ssh_host}"
        return "deploy@localhost"

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    @classmethod
    def load(cls, path: str, environment: str = "production") -> "Config":
        """Load configuration from deploy.yml, falling back to defaults."""
        project_path = Path(path).resolve()
        config_file = project_path / "deploy.yml"

        config = cls(_project_path=project_path)
        config.project_name = project_path.name

        if not config_file.exists():
            return config

        if yaml is None:
            return config

        with open(config_file, "r") as f:
            raw = yaml.safe_load(f) or {}

        # Project settings
        project = raw.get("project", {})
        config.project_name = project.get("name", config.project_name)

        # Environment-specific settings
        envs = raw.get("environments", {})
        env_config = envs.get(environment, {})

        config.url = env_config.get("url", "")
        config.target = env_config.get("target", "docker")
        config.replicas = env_config.get("replicas", 1)

        # Health check
        hc = env_config.get("health_check", {})
        config.health_check_path = hc.get("path", "/health")
        config.health_check_interval = hc.get("interval", 30)
        config.health_check_timeout = hc.get("timeout", 10)

        # SSL
        ssl = env_config.get("ssl", {})
        config.ssl_enabled = ssl.get("enabled", False)
        config.ssl_provider = ssl.get("provider", "letsencrypt")

        # Hooks
        hooks = env_config.get("hooks", {})
        config.hooks_pre_deploy = hooks.get("pre_deploy", [])
        config.hooks_post_deploy = hooks.get("post_deploy", [])

        # Deploy section
        deploy = raw.get("deploy", {})
        config.strategy = deploy.get("strategy", "rolling")

        docker = deploy.get("docker", {})
        config.docker_registry = docker.get("registry", "")
        config.docker_build_args = docker.get("build_args", {})

        ssh = deploy.get("ssh", {})
        config.ssh_host = ssh.get("host", "")
        config.ssh_user = ssh.get("user", "deploy")
        config.ssh_key = ssh.get("key", "~/.ssh/id_rsa")

        return config

    # ------------------------------------------------------------------
    # Creation
    # ------------------------------------------------------------------

    @classmethod
    def create_default(cls, path: str) -> str:
        """Create a default deploy.yml in the given path. Returns the file path."""
        project_path = Path(path).resolve()
        project_name = project_path.name
        config_file = project_path / "deploy.yml"

        content = DEFAULT_CONFIG.format(name=project_name)
        config_file.write_text(content)

        return str(config_file)
