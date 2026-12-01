#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

echo "==> python tests"
(cd app && PYTHONPATH=. pytest -q tests)

echo "==> YAML parse"
python -c "import glob,yaml; [list(yaml.safe_load_all(open(p, encoding='utf-8'))) for p in glob.glob('**/*.yaml', recursive=True)]; print('yaml ok')"

echo "==> kubeconform manifests"
if command -v kubeconform >/dev/null 2>&1; then
  kubeconform -strict -ignore-missing-schemas -summary manifests/
  kubeconform -strict -ignore-missing-schemas -summary chaos/
fi

echo "==> hadolint"
if command -v hadolint >/dev/null 2>&1; then
  hadolint app/Dockerfile
fi

echo "==> shellcheck"
if command -v shellcheck >/dev/null 2>&1; then
  shellcheck scripts/*.sh
fi

echo "==> actionlint"
if command -v actionlint >/dev/null 2>&1; then
  actionlint
fi

echo "validation complete"
