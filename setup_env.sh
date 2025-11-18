#!/bin/bash

# Setup script for TED environment configuration

echo "TED Environment Setup"
echo "====================="
echo ""

# Check if .env already exists
if [ -f .env ]; then
    echo "⚠️  .env file already exists!"
    read -p "Do you want to overwrite it? (y/N) " -n 1 -r
    echo ""
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "Setup cancelled."
        exit 0
    fi
fi

# Copy template
cp env.example .env

echo "✓ Created .env file from template"
echo ""
echo "⚠️  IMPORTANT: You must edit .env and configure the following:"
echo ""
echo "1. AWS Credentials:"
echo "   - TED_AWS_ACCESS_KEY_ID"
echo "   - TED_AWS_SECRET_ACCESS_KEY"
echo ""
echo "2. Amazon Textract:"
echo "   - TED_TEXTRACT_S3_BUCKET (create an S3 bucket)"
echo "   - TED_TEXTRACT_ROLE_ARN (optional, for async jobs)"
echo ""
echo "3. Databricks LLM:"
echo "   - TED_DATABRICKS_LLM_ENDPOINT"
echo "   - TED_DATABRICKS_LLM_KEY"
echo ""
echo "4. Database:"
echo "   - TED_DB_PASSWORD (set a secure password)"
echo ""
echo "Edit the file now?"
read -p "(y/N) " -n 1 -r
echo ""

if [[ $REPLY =~ ^[Yy]$ ]]; then
    # Try to open with common editors
    if command -v code &> /dev/null; then
        code .env
    elif command -v nano &> /dev/null; then
        nano .env
    elif command -v vim &> /dev/null; then
        vim .env
    else
        echo "Please edit .env manually with your preferred editor"
    fi
else
    echo ""
    echo "Remember to edit .env before starting TED!"
fi

echo ""
echo "Next steps:"
echo "  1. Edit .env with your credentials"
echo "  2. Start PostgreSQL: docker-compose up -d postgres"
echo "  3. Run migrations: poetry run alembic upgrade head"
echo "  4. Start TED: poetry run ted-server"
echo ""

