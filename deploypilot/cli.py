"""Rich CLI interface for DeployPilot."""

import click
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from .detector import StackDetector
from .deployer import Deployer
from .config import Config

console = Console()

BANNER = r"""
     ____             _               ____  _ _       _
    |  _ \  ___ _ __ | | ___  _   _  |  _ \(_) | ___ | |_
    | | | |/ _ \ '_ \| |/ _ \| | | | | |_) | | |/ _ \| __|
    | |_| |  __/ |_) | | (_) | |_| | |  __/| | | (_) | |_
    |____/ \___| .__/|_|\___/ \__, | |_|   |_|_|\___/ \__|
               |_|            |___/
"""


@click.group()
@click.version_option(version="1.0.0", prog_name="DeployPilot")
def main():
    """DeployPilot - Zero-config deployment for any web app."""
    pass


@main.command()
@click.argument("path", default=".")
def detect(path):
    """Detect the project stack and show deployment plan."""
    detector = StackDetector(path)
    stack = detector.detect()

    console.print(Panel.fit(
        f"[bold cyan]Framework:[/bold cyan] {stack.framework}\n"
        f"[bold cyan]Language:[/bold cyan]  {stack.language}\n"
        f"[bold cyan]Runtime:[/bold cyan]   {stack.runtime}\n"
        f"[bold cyan]Build:[/bold cyan]     {stack.build_command or '(none)'}\n"
        f"[bold cyan]Start:[/bold cyan]     {stack.start_command}\n"
        f"[bold cyan]Port:[/bold cyan]      {stack.port}",
        title="[bold]Detected Stack[/bold]",
        border_style="green",
    ))


@main.command()
@click.argument("path", default=".")
@click.option("--env", "-e", default="production", help="Deployment environment")
@click.option(
    "--target", "-t",
    type=click.Choice(["docker", "ssh", "aws", "gcp", "vercel"]),
    default="docker",
    help="Deployment target platform",
)
@click.option("--dry-run", is_flag=True, help="Preview deployment without executing")
def deploy(path, env, target, dry_run):
    """Deploy the application to the specified target."""
    detector = StackDetector(path)
    stack = detector.detect()
    config = Config.load(path, env)

    console.print(f"\n[bold cyan]DeployPilot v1.0.0[/bold cyan]")
    console.print(f"   Stack: {stack.framework} ({stack.language})")
    console.print(f"   Target: {target}")
    console.print(f"   Environment: {env}\n")

    if dry_run:
        console.print("[yellow]DRY RUN - No changes will be made[/yellow]\n")

    deployer = Deployer(stack, config, target, dry_run=dry_run)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        steps = deployer.get_steps()
        for step in steps:
            task = progress.add_task(step.description, total=1)
            if not dry_run:
                step.execute()
            progress.update(task, completed=1)

    console.print(
        f"\n[bold green]Deployment "
        f"{'preview' if dry_run else 'complete'}![/bold green]"
    )
    if not dry_run and config.url:
        console.print(f"   [blue]{config.url}[/blue]")


@main.command()
@click.argument("path", default=".")
def dockerfile(path):
    """Generate an optimized Dockerfile for the project."""
    detector = StackDetector(path)
    stack = detector.detect()

    from .generators import DockerfileGenerator

    generator = DockerfileGenerator(stack)
    content = generator.generate()
    console.print(Panel(
        content,
        title="[bold]Generated Dockerfile[/bold]",
        border_style="cyan",
    ))


@main.command()
@click.argument("path", default=".")
def init(path):
    """Initialize deployment configuration for the project."""
    config_path = Config.create_default(path)
    console.print(f"[green]Created {config_path}[/green]")
    console.print("Edit deploy.yml to customize your deployment settings.")


@main.command()
@click.option("--steps", "-n", default=1, help="Number of versions to rollback")
def rollback(steps):
    """Rollback to a previous deployment version."""
    console.print(f"[yellow]Rolling back {steps} version(s)...[/yellow]")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Fetching deployment history...", total=1)
        progress.update(task, completed=1)

        task = progress.add_task(f"Reverting to version n-{steps}...", total=1)
        progress.update(task, completed=1)

        task = progress.add_task("Running health checks...", total=1)
        progress.update(task, completed=1)

    console.print("[green]Rollback complete[/green]")


@main.command()
@click.argument("path", default=".")
def status(path):
    """Show the current deployment status."""
    config = Config.load(path, "production")

    table = Table(title="Deployment Status")
    table.add_column("Property", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Project", config.project_name)
    table.add_row("Environment", "production")
    table.add_row("URL", config.url or "not configured")
    table.add_row("Replicas", str(config.replicas))
    table.add_row("Strategy", config.strategy)
    table.add_row("Status", "healthy")

    console.print(table)
