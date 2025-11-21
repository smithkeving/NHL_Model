#!/bin/bash
# Step-by-step deployment guide for GCP

set -e

# Add gcloud to PATH
export PATH=/opt/homebrew/share/google-cloud-sdk/bin:"$PATH"

# Set project
export GCP_PROJECT_ID="betting-model-integration"
export GCP_REGION="us-central1"

echo "=========================================="
echo "NHL Workflow - GCP Deployment Guide"
echo "=========================================="
echo ""

# Step 1: Check authentication
echo "Step 1: Checking GCP authentication..."
if ! gcloud auth list --filter=status:ACTIVE --format="value(account)" | grep -q .; then
    echo "⚠ Not authenticated. Please run:"
    echo "   gcloud auth login"
    echo ""
    echo "Press Enter after you've authenticated, or Ctrl+C to exit..."
    read
else
    echo "✓ Already authenticated"
    gcloud auth list --filter=status:ACTIVE --format="value(account)"
fi
echo ""

# Step 2: Set project
echo "Step 2: Setting GCP project..."
gcloud config set project $GCP_PROJECT_ID
echo "✓ Project set to: $GCP_PROJECT_ID"
echo ""

# Step 3: Check if secrets exist
echo "Step 3: Checking secrets..."
if gcloud secrets describe odds-api-key --project=$GCP_PROJECT_ID &>/dev/null; then
    echo "✓ odds-api-key secret exists"
else
    echo "⚠ odds-api-key secret not found"
    echo "  Creating it now..."
    read -p "Enter your The Odds API key: " -s ODDS_KEY
    echo ""
    echo -n "$ODDS_KEY" | gcloud secrets create odds-api-key --data-file=-
    echo "✓ Created odds-api-key secret"
fi

if gcloud secrets describe google-sheets-credentials --project=$GCP_PROJECT_ID &>/dev/null; then
    echo "✓ google-sheets-credentials secret exists"
else
    echo "⚠ google-sheets-credentials secret not found"
    echo "  Creating it from google_credentials.json..."
    if [ -f "google_credentials.json" ]; then
        gcloud secrets create google-sheets-credentials --data-file=google_credentials.json
        echo "✓ Created google-sheets-credentials secret"
    else
        echo "✗ Error: google_credentials.json not found!"
        exit 1
    fi
fi
echo ""

# Step 4: Deploy
echo "Step 4: Deploying to Cloud Run..."
echo "This will take a few minutes..."
echo ""
./deploy.sh

echo ""
echo "=========================================="
echo "Deployment Complete!"
echo "=========================================="
echo ""
echo "Next: Set up Cloud Scheduler (see README_DEPLOYMENT.md)"

