#!/bin/bash

# Script to initialize the TED database

set -e

echo "TED Database Initialization Script"
echo "==================================="

# Check if PostgreSQL is running
echo "Checking PostgreSQL connection..."
poetry run python -c "
from ted.database.session import engine
from sqlalchemy import text

try:
    with engine.connect() as conn:
        result = conn.execute(text('SELECT version()'))
        print('✓ PostgreSQL connected successfully')
        print(f'  Version: {result.fetchone()[0][:50]}...')
except Exception as e:
    print(f'✗ Failed to connect to PostgreSQL: {e}')
    exit(1)
"

# Run migrations
echo ""
echo "Running database migrations..."
poetry run alembic upgrade head

echo ""
echo "✓ Database initialized successfully!"
echo ""
echo "Next steps:"
echo "  1. Create a test user: poetry run python scripts/create_test_user.py"
echo "  2. Start the server: poetry run ted-server"
echo "  3. Visit API docs: http://localhost:8001/docs"

