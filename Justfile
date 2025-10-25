
# this help screen
show_help:
  @just --list

# View available commands
help: show_help

# Remove any cached files
clean:
  cd "{{justfile_directory()}}" && \
    find . -type d -name __pycache__ -exec rm -r {} \+


# Run formatting
format:
  cd "{{justfile_directory()}}" && \
    poetry run ruff format . && \
    poetry run ruff check . --fix --select I --select F401

# Lint
lint:
  cd "{{justfile_directory()}}" && \
    poetry run ruff format --check . && \
    poetry run ruff check . && \
    poetry run mypy --explicit-package-bases . && \
    poetry run bandit -c pyproject.toml -r .


# Install deps
install:
  cd "{{justfile_directory()}}" && poetry install --no-interaction --no-root


run:
    cd "{{justfile_directory()}}" && poetry run python app.py

build:
    #!/usr/bin/env bash
    cd "{{justfile_directory()}}" && poetry run pyinstaller \
      --onefile \
      --windowed \
      --name "GitHub Pipeline App" \
      --icon=icon.icns \
      --hidden-import=rumps \
      --hidden-import=aiohttp \
      --hidden-import=asyncio \
      --hidden-import=threading \
      --hidden-import=webbrowser \
      --hidden-import=os \
      --hidden-import=time \
      --hidden-import=dotenv \
      app.py