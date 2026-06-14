#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"
EMAIL="${EMAIL:-user@example.com}"
PHONE="${PHONE:-+1234567890}"
PASSWORD="${PASSWORD:-securepassword}"

echo "1) Registration"
curl -s -X POST "$BASE_URL/register" \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"phone\":\"$PHONE\",\"password\":\"$PASSWORD\",\"first_name\":\"John\",\"last_name\":\"Doe\"}" | jq .

echo "2) Auth"
TOKEN=$(curl -s -X POST "$BASE_URL/auth" \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}" | jq -r .token)
echo "TOKEN=$TOKEN"

echo "3) Profile"
curl -s -X GET "$BASE_URL/user/profile" \
  -H "Authorization: Bearer $TOKEN" | jq .

echo "4) Negative external API verification example"
curl -s -i -X POST "$BASE_URL/register" \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"bad@blocked.com\",\"phone\":\"123\",\"password\":\"$PASSWORD\",\"first_name\":\"Bad\",\"last_name\":\"User\"}"
