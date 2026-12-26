#!/bin/sh
# Writes backend/.env with random secrets for a test run. It never overwrites an existing one.
set -eu
cd "$(dirname "$0")/../backend"
if [ -e .env ]; then
  echo "backend/.env already exists, leaving it alone"
  exit 0
fi
secret() { od -An -N24 -tx1 /dev/urandom | tr -d ' \n'; }
sed -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(secret)/" \
    -e "s/^SECRET_KEY=.*/SECRET_KEY=$(secret)/" \
    -e "s/^ADMIN_PASSWORD=.*/ADMIN_PASSWORD=$(secret)/" .env.example > .env
