"""Deployment orchestrator -- plans and executes deployment steps."""

from __future__ import annotations

import subprocess
import shlex
from dataclasses import dataclass, field
from typing import List, Optional

from .detector import Stack
from .config import Config


@dataclass
class DeployStep:
    """A single step in the deployment pipeline."""

    description: str
    command: Optional[str] = None
    callback: Optional[object] = None  # callable
    allow_failure: bool = False

    def execute(self) -> bool:
        """Execute the step. Returns True on success."""
        if self.command:
            try:
                result = subprocess.run(
                    self.command,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=300,
                )
                return result.returncode == 0 or self.allow_failure
            except subprocess.TimeoutExpired:
                return self.allow_failure
        if callable(self.callback):
            try:
                self.callback()
                return True
            except Exception:
                return self.allow_failure
        return True


class Deployer:
    """Orchestrates the full deployment pipeline.

    Supports targets: docker, ssh, aws, gcp, vercel.
    """

    def __init__(
        self,
        stack: Stack,
        config: Config,
        target: str = "docker",
        dry_run: bool = False,
    ):
        self.stack = stack
        self.config = config
        self.target = target
        self.dry_run = dry_run

    # ------------------------------------------------------------------
    # Step generation
    # ------------------------------------------------------------------

    def get_steps(self) -> List[DeployStep]:
        """Return an ordered list of deployment steps for the chosen target."""
        steps: List[DeployStep] = []

        # Pre-deploy hooks
        for hook in self.config.hooks_pre_deploy:
            steps.append(DeployStep(
                description=f"Pre-deploy hook: {hook}",
                command=hook,
            ))

        # Target-specific steps
        dispatch = {
            "docker": self._docker_steps,
            "ssh": self._ssh_steps,
            "aws": self._aws_steps,
            "gcp": self._gcp_steps,
            "vercel": self._vercel_steps,
        }
        builder = dispatch.get(self.target, self._docker_steps)
        steps.extend(builder())

        # Health check
        if self.config.health_check_path:
            steps.append(DeployStep(
                description=f"Health check: {self.config.health_check_path}",
                command=self._health_check_command(),
                allow_failure=True,
            ))

        # Post-deploy hooks
        for hook in self.config.hooks_post_deploy:
            steps.append(DeployStep(
                description=f"Post-deploy hook: {hook}",
                command=hook,
                allow_failure=True,
            ))

        return steps

    # ------------------------------------------------------------------
    # Docker
    # ------------------------------------------------------------------

    def _docker_steps(self) -> List[DeployStep]:
        image = self._image_tag()
        steps = [
            DeployStep(
                description="Generating Dockerfile...",
                callback=self._generate_dockerfile,
            ),
            DeployStep(
                description=f"Building Docker image: {image}",
                command=f"docker build -t {image} .",
            ),
        ]

        if self.config.docker_registry:
            steps.append(DeployStep(
                description=f"Pushing image to {self.config.docker_registry}",
                command=f"docker push {image}",
            ))

        if self.config.strategy == "blue_green":
            steps.extend(self._blue_green_steps(image))
        else:
            steps.append(DeployStep(
                description="Starting container...",
                command=(
                    f"docker run -d --name {self.config.project_name} "
                    f"-p {self.stack.port}:{self.stack.port} {image}"
                ),
            ))

        return steps

    def _blue_green_steps(self, image: str) -> List[DeployStep]:
        name = self.config.project_name
        return [
            DeployStep(
                description="Starting green instance...",
                command=(
                    f"docker run -d --name {name}-green "
                    f"-p {self.stack.port + 1}:{self.stack.port} {image}"
                ),
            ),
            DeployStep(
                description="Switching traffic to green...",
                callback=lambda: None,  # Placeholder for LB reconfiguration
            ),
            DeployStep(
                description="Stopping blue instance...",
                command=f"docker rm -f {name}-blue",
                allow_failure=True,
            ),
            DeployStep(
                description="Renaming green -> blue...",
                command=f"docker rename {name}-green {name}-blue",
            ),
        ]

    # ------------------------------------------------------------------
    # SSH
    # ------------------------------------------------------------------

    def _ssh_steps(self) -> List[DeployStep]:
        ssh_target = self.config.ssh_target
        image = self._image_tag()
        return [
            DeployStep(
                description="Generating Dockerfile...",
                callback=self._generate_dockerfile,
            ),
            DeployStep(
                description=f"Building Docker image: {image}",
                command=f"docker build -t {image} .",
            ),
            DeployStep(
                description=f"Saving image as tarball...",
                command=f"docker save {image} -o /tmp/{self.config.project_name}.tar",
            ),
            DeployStep(
                description=f"Transferring image to {ssh_target}...",
                command=f"scp /tmp/{self.config.project_name}.tar {ssh_target}:/tmp/",
            ),
            DeployStep(
                description="Loading image on remote host...",
                command=f"ssh {ssh_target} 'docker load -i /tmp/{self.config.project_name}.tar'",
            ),
            DeployStep(
                description="Starting container on remote host...",
                command=(
                    f"ssh {ssh_target} 'docker run -d --name {self.config.project_name} "
                    f"-p {self.stack.port}:{self.stack.port} {image}'"
                ),
            ),
        ]

    # ------------------------------------------------------------------
    # AWS
    # ------------------------------------------------------------------

    def _aws_steps(self) -> List[DeployStep]:
        image = self._image_tag()
        return [
            DeployStep(
                description="Generating Dockerfile...",
                callback=self._generate_dockerfile,
            ),
            DeployStep(
                description=f"Building Docker image: {image}",
                command=f"docker build -t {image} .",
            ),
            DeployStep(
                description="Authenticating with AWS ECR...",
                command="aws ecr get-login-password | docker login --username AWS --password-stdin $(aws sts get-caller-identity --query Account --output text).dkr.ecr.us-east-1.amazonaws.com",
            ),
            DeployStep(
                description="Pushing image to ECR...",
                command=f"docker push {image}",
            ),
            DeployStep(
                description="Updating ECS service...",
                command=f"aws ecs update-service --cluster {self.config.project_name} --service {self.config.project_name} --force-new-deployment",
            ),
        ]

    # ------------------------------------------------------------------
    # GCP
    # ------------------------------------------------------------------

    def _gcp_steps(self) -> List[DeployStep]:
        image = self._image_tag()
        return [
            DeployStep(
                description="Generating Dockerfile...",
                callback=self._generate_dockerfile,
            ),
            DeployStep(
                description=f"Building image with Cloud Build...",
                command=f"gcloud builds submit --tag gcr.io/{self.config.project_name}/{self.config.project_name}",
            ),
            DeployStep(
                description="Deploying to Cloud Run...",
                command=(
                    f"gcloud run deploy {self.config.project_name} "
                    f"--image gcr.io/{self.config.project_name}/{self.config.project_name} "
                    f"--port {self.stack.port} --allow-unauthenticated"
                ),
            ),
        ]

    # ------------------------------------------------------------------
    # Vercel
    # ------------------------------------------------------------------

    def _vercel_steps(self) -> List[DeployStep]:
        return [
            DeployStep(
                description="Deploying to Vercel...",
                command="vercel --prod --yes",
            ),
        ]

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _image_tag(self) -> str:
        """Construct the full Docker image tag."""
        name = self.config.project_name
        registry = self.config.docker_registry
        if registry:
            return f"{registry}/{name}:latest"
        return f"{name}:latest"

    def _generate_dockerfile(self):
        """Generate a Dockerfile in the project directory."""
        from .generators import DockerfileGenerator

        gen = DockerfileGenerator(self.stack)
        content = gen.generate()
        (self.config._project_path / "Dockerfile").write_text(content)

    def _health_check_command(self) -> str:
        """Build a curl health-check command."""
        port = self.stack.port
        path = self.config.health_check_path
        timeout = self.config.health_check_timeout
        return (
            f"curl -sf --max-time {timeout} "
            f"http://localhost:{port}{path} || exit 1"
        )
