#!/bin/sh
# Writes the Angular runtime config from environment variables.
set -eu
cat > /usr/share/nginx/html/env.js <<JS
window.__env = { apiBaseUrl: '${API_BASE_URL:-/api}' };
JS
echo "runtime env.js written (apiBaseUrl=${API_BASE_URL:-/api})"
