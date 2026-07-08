#!/bin/bash
# load_config.sh — Centralized Config Loader
#
# Loads a YAML config file and extracts specified keys using Python + jq.
# Exports variables to stdout in the format: VAR_NAME="value"
#
# Usage:
#   eval $(bash load_config.sh <CONFIG_PATH> <KEY1> <KEY2> ...)
#
# Example:
#   eval $(bash load_config.sh ghas-w2-config.yml environment.repo_root tools.mvn)
#   echo $REPO_ROOT
#   echo $MVN

set -e

if [ $# -lt 2 ]; then
  echo "Usage: load_config.sh <CONFIG_PATH> <KEY1> <KEY2> ..." >&2
  exit 1
fi

CONFIG_PATH="$1"
shift

if [ ! -f "$CONFIG_PATH" ]; then
  echo "ERROR: Config file not found: $CONFIG_PATH" >&2
  exit 1
fi

# Convert YAML to JSON
CONFIG_JSON=$(python3 -c "import yaml,json,sys; print(json.dumps(yaml.safe_load(open(sys.argv[1]))))" "$CONFIG_PATH")

# Extract each requested key
for KEY in "$@"; do
  # Convert dotted key to jq path
  JQ_PATH=$(echo ".$KEY" | sed 's/\./\./g')
  VALUE=$(echo "$CONFIG_JSON" | jq -r "$JQ_PATH")

  # Convert key to uppercase env var name
  VAR_NAME=$(echo "$KEY" | tr '[:lower:].' '[:upper:]_' | sed 's/^ENVIRONMENT_//' | sed 's/^TOOLS_//')

  echo "$VAR_NAME=\"$VALUE\""
done
