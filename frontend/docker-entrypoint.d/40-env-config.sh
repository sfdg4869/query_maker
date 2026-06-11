#!/bin/sh
set -eu

api_base_url="${VITE_API_BASE_URL:-http://127.0.0.1:8000}"
escaped_api_base_url="$(printf '%s' "$api_base_url" | sed 's/\\/\\\\/g; s/"/\\"/g')"

cat <<EOF >/usr/share/nginx/html/env-config.js
window.__QUERY_MAKER_CONFIG__ = {
  VITE_API_BASE_URL: "${escaped_api_base_url}"
};
EOF
