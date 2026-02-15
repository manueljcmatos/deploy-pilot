"""Tests for the Config manager."""

import os
from pathlib import Path

import pytest

from deploypilot.config import Config


@pytest.fixture
def tmp_project(tmp_path):
    return tmp_path


class TestConfigDefaults:
    def test_default_values(self):
        config = Config()
        assert config.project_name == "app"
        assert config.target == "docker"
        assert config.replicas == 1
        assert config.strategy == "rolling"
        assert config.health_check_path == "/health"

    def test_ssh_target_default(self):
        config = Config()
        assert config.ssh_target == "deploy@localhost"

    def test_ssh_target_configured(self):
        config = Config(ssh_host="example.com", ssh_user="admin")
        assert config.ssh_target == "admin@example.com"


class TestConfigLoad:
    def test_load_without_file(self, tmp_project):
        config = Config.load(str(tmp_project))
        assert config.project_name == tmp_project.name

    def test_load_with_yaml(self, tmp_project):
        yaml_content = """\
project:
  name: my-web-app

environments:
  production:
    url: https://my-app.com
    target: aws
    replicas: 3
    health_check:
      path: /api/health
      interval: 15
      timeout: 5
    ssl:
      enabled: true
      provider: letsencrypt
    hooks:
      pre_deploy:
        - npm test
      post_deploy:
        - curl https://hooks.slack.com/notify

deploy:
  strategy: blue_green
  docker:
    registry: ghcr.io/user
    build_args:
      NODE_ENV: production
  ssh:
    host: deploy.example.com
    user: deployer
    key: ~/.ssh/deploy_key
"""
        (tmp_project / "deploy.yml").write_text(yaml_content)

        config = Config.load(str(tmp_project), "production")
        assert config.project_name == "my-web-app"
        assert config.url == "https://my-app.com"
        assert config.target == "aws"
        assert config.replicas == 3
        assert config.health_check_path == "/api/health"
        assert config.ssl_enabled is True
        assert config.strategy == "blue_green"
        assert config.docker_registry == "ghcr.io/user"
        assert config.ssh_host == "deploy.example.com"
        assert config.hooks_pre_deploy == ["npm test"]
        assert config.hooks_post_deploy == ["curl https://hooks.slack.com/notify"]


class TestConfigCreate:
    def test_create_default(self, tmp_project):
        path = Config.create_default(str(tmp_project))
        assert Path(path).exists()
        content = Path(path).read_text()
        assert "project:" in content
        assert tmp_project.name in content
