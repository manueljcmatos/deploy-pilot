```
     ____             _               ____  _ _       _
    |  _ \  ___ _ __ | | ___  _   _  |  _ \(_) | ___ | |_
    | | | |/ _ \ '_ \| |/ _ \| | | | | |_) | | |/ _ \| __|
    | |_| |  __/ |_) | | (_) | |_| | |  __/| | | (_) | |_
    |____/ \___| .__/|_|\___/ \__, | |_|   |_|_|\___/ \__|
               |_|            |___/
```

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![Docker](https://img.shields.io/badge/docker-supported-2496ED.svg?logo=docker&logoColor=white)](https://www.docker.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![PyPI version](https://img.shields.io/badge/pypi-v1.0.0-blue.svg)](https://pypi.org/project/deploypilot/)
[![CI](https://img.shields.io/badge/build-passing-brightgreen.svg)]()

# DeployPilot

**Zero-config deployment CLI that detects your stack and deploys anywhere.**
Supports Docker, AWS, GCP, Vercel, and bare-metal servers. One command to rule them all.

---

## Why DeployPilot?

Deploying web applications shouldn't require a PhD in DevOps. DeployPilot analyzes your project, detects the framework and language, generates optimized Docker images, and deploys to your target environment -- all with a single command.

```bash
$ deploypilot deploy .
```

That's it. No config files. No boilerplate. No tears.

---

## Features

- **Auto-Detect Project Type** -- Automatically identifies Node.js, Python, Go, Rust, and static sites by analyzing project files
- **Optimized Docker Image Generation** -- Produces multi-stage, production-ready Dockerfiles tailored to your stack
- **Multi-Environment Support** -- Manage staging, production, and custom environments with ease
- **Rollback Capability** -- Instantly revert to any previous deployment version
- **Health Checks** -- Built-in health check configuration for zero-downtime deployments
- **SSL Auto-Configuration** -- Automatic TLS certificate provisioning via Let's Encrypt
- **Deploy Hooks** -- Run custom scripts before and after deployment steps
- **Blue/Green Deployment** -- Zero-downtime releases with automatic traffic switching
- **Dry Run Mode** -- Preview every deployment step before executing

---

## Installation

```bash
pip install deploypilot
```

Or install from source:

```bash
git clone https://github.com/youruser/deploy-pilot.git
cd deploy-pilot
pip install -e .
```

---

## Quick Start

### 1. Detect your stack

```bash
$ deploypilot detect .

╭──── Detected Stack ────╮
│ Framework: Next.js      │
│ Language:  TypeScript    │
│ Runtime:   node:20      │
│ Build:     npm run build│
│ Start:     npm start    │
│ Port:      3000         │
╰─────────────────────────╯
```

### 2. Deploy

```bash
# Deploy to Docker (default)
$ deploypilot deploy .

# Deploy to AWS
$ deploypilot deploy . --target aws --env production

# Dry run first
$ deploypilot deploy . --dry-run
```

### 3. Generate a Dockerfile

```bash
$ deploypilot dockerfile .
```

### 4. Rollback

```bash
# Rollback one version
$ deploypilot rollback

# Rollback three versions
$ deploypilot rollback --steps 3
```

---

## Configuration

DeployPilot works with zero configuration, but you can customize behavior with a `deploy.yml` file:

```bash
$ deploypilot init .
```

This creates a `deploy.yml`:

```yaml
project:
  name: my-app

environments:
  production:
    url: https://my-app.example.com
    target: docker
    replicas: 3
    health_check:
      path: /health
      interval: 30
      timeout: 10
    ssl:
      enabled: true
      provider: letsencrypt
    hooks:
      pre_deploy:
        - npm run test
        - npm run lint
      post_deploy:
        - curl -X POST https://hooks.slack.com/notify

  staging:
    url: https://staging.my-app.example.com
    target: docker
    replicas: 1
    health_check:
      path: /health
      interval: 60
      timeout: 15

deploy:
  strategy: blue_green
  docker:
    registry: ghcr.io/youruser
    build_args:
      NODE_ENV: production
  ssh:
    host: deploy.example.com
    user: deploy
    key: ~/.ssh/deploy_key
```

---

## Supported Stacks

| Language   | Frameworks                        | Auto-Detected |
|------------|-----------------------------------|:-------------:|
| JavaScript | Next.js, Nuxt.js, React, Express | Yes           |
| TypeScript | Next.js, Nuxt.js, React, Express | Yes           |
| Python     | Django, FastAPI, Flask            | Yes           |
| Go         | Standard library, Gin, Echo      | Yes           |
| Rust       | Actix, Axum, Rocket              | Yes           |
| HTML       | Static sites                      | Yes           |

---

## Deployment Targets

| Target   | Description                          | Status |
|----------|--------------------------------------|--------|
| `docker` | Build and run a Docker container     | Stable |
| `ssh`    | Deploy to any server over SSH        | Stable |
| `aws`    | Deploy to AWS ECS / Fargate          | Stable |
| `gcp`    | Deploy to Google Cloud Run           | Stable |
| `vercel` | Deploy to Vercel                     | Beta   |

---

## CLI Reference

```
Usage: deploypilot [OPTIONS] COMMAND [ARGS]...

Commands:
  detect      Detect the project stack and show deployment plan
  deploy      Deploy the application
  dockerfile  Generate an optimized Dockerfile for the project
  init        Initialize deployment configuration
  rollback    Rollback to a previous deployment version

Options:
  --version  Show the version and exit.
  --help     Show this message and exit.
```

---

## Architecture

```
deploypilot/
  cli.py         # Click CLI interface with Rich output
  detector.py    # Stack detection engine
  deployer.py    # Deployment orchestrator
  config.py      # YAML configuration manager
  generators.py  # Dockerfile & docker-compose generators
```

The pipeline:

```
Detect Stack --> Load Config --> Plan Steps --> Execute Deployment
     |               |              |                |
  Analyze       Merge env      Build image      Health check
  files         overrides      Push registry    Traffic switch
```

---

## Development

```bash
# Clone and install in dev mode
git clone https://github.com/youruser/deploy-pilot.git
cd deploy-pilot
pip install -e ".[dev]"

# Run tests
pytest

# Run linting
ruff check deploypilot/
```

---

## License

MIT License. See [LICENSE](LICENSE) for details.
