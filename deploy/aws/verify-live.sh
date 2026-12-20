#!/usr/bin/env bash
# Public-internet verification of a deployment:  bash deploy/aws/verify-live.sh <EC2-PUBLIC-IP-or-DNS>
set -euo pipefail
HOST="${1:?usage: verify-live.sh <host>}"
echo "== Web UI";        curl -fsS -o /dev/null -w "HTTP %{http_code}  %{time_total}s\n" "http://$HOST/"
echo "== PHP API health"; curl -fsS "http://$HOST/api/health"; echo
echo "== Catalogue";     curl -fsS "http://$HOST/api/asteroids?status=fragile&limit=2" | head -c 400; echo
echo "== Research flow (register -> predict)"
EMAIL="live-$(date +%s)@example.com"
TOKEN=$(curl -fsS -H 'Content-Type: application/json' \
  -d "{\"name\":\"Live check\",\"email\":\"$EMAIL\",\"password\":\"live-check-123\"}" \
  "http://$HOST/api/auth/register" | sed -E 's/.*"token":"([a-f0-9]+)".*/\1/')
curl -fsS -H 'Content-Type: application/json' -H "Authorization: Bearer $TOKEN" \
  -d '{"mode":"full","e":0.827,"a":1.0782,"q":0.1865,"i":22.82,"tp":2459191.23,"H":16.9,"diameter":1.0,"albedo":0.51,"moid":0.0342}' \
  "http://$HOST/api/predictions"; echo
echo "== Latency (10 health calls)"
for _ in $(seq 10); do curl -fsS -o /dev/null -w "%{time_total}\n" "http://$HOST/api/health"; done | sort -n | awk '{a[NR]=$1} END {print "median " a[int((NR+1)/2)] "s, max " a[NR] "s"}'
