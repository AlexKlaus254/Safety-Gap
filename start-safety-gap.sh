#!/bin/bash
# Run ./start-safety-gap.sh to open Safety-Gap (Linux). The first start sets up Python and takes a minute or two.
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:$PATH"
fail() { echo; echo "Setup did not finish: $1"; echo "See docs/GETTING_STARTED.md, or ask for help with the message above."; read -r -p "Press Enter to close."; exit 1; }
if [ ! -x .venv/bin/python ]; then
  echo "First start: setting up Python and Safety-Gap. This takes a minute or two."
  if ! command -v uv >/dev/null 2>&1; then
    echo "Installing uv (a small tool that sets up Python)..."
    curl -LsSf https://astral.sh/uv/install.sh | sh || fail "could not install uv"
  fi
  uv venv --python 3.12 .venv || fail "could not create the Python environment"
fi
if ! .venv/bin/python -c "import safetygap.app" >/dev/null 2>&1; then
  if command -v uv >/dev/null 2>&1; then uv pip install --python .venv/bin/python -e . || fail "could not install Safety-Gap"
  else .venv/bin/python -m pip install -q -e . || fail "could not install Safety-Gap"; fi
fi
exec .venv/bin/python -m safetygap app
