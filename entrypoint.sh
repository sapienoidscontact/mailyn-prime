#!/bin/sh
set -e

if [ -z "$FERNET_KEY" ]; then
    export FERNET_KEY=$(python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
    echo "[palawan-creator] Generated FERNET_KEY for this session — set it in .env to persist"
fi

exec uvicorn backend.main:app --host 0.0.0.0 --port 8000 --log-level info
