#!/bin/bash
# Deployment script for GCP Cloud Run

set -e  # Exit on error

# Configuration - UPDATE THESE VALUES
# Default to betting-model-integration (from your Google credentials)
PROJECT_ID="${GCP_PROJECT_ID:-betting-model-integration}"
REGION="${GCP_REGION:-us-central1}"
SERVICE_NAME="nhl-betting-workflow"
IMAGE_NAME="gcr.io/${PROJECT_ID}/${SERVICE_NAME}"

echo "=========================================="
echo "Deploying NHL Betting Workflow to GCP"
echo "=========================================="
echo "Project ID: ${PROJECT_ID}"
echo "Region: ${REGION}"
echo "Service: ${SERVICE_NAME}"
echo ""

# Check if PROJECT_ID is valid
if [ -z "$PROJECT_ID" ] || [ "$PROJECT_ID" = "your-gcp-project-id" ]; then
    echo "ERROR: Please set GCP_PROJECT_ID environment variable"
    echo "Example: export GCP_PROJECT_ID=betting-model-integration"
    exit 1
fi

# Set GCP project
echo "Setting GCP project..."
gcloud config set project ${PROJECT_ID}

# Enable required APIs
echo "Enabling required GCP APIs..."
gcloud services enable \
    run.googleapis.com \
    cloudbuild.googleapis.com \
    secretmanager.googleapis.com \
    cloudscheduler.googleapis.com \
    artifactregistry.googleapis.com

# Build and push container image
echo "Building container image..."
gcloud builds submit --tag ${IMAGE_NAME} --timeout=20m

# Deploy to Cloud Run
echo "Deploying to Cloud Run..."
gcloud run deploy ${SERVICE_NAME} \
    --image ${IMAGE_NAME} \
    --platform managed \
    --region ${REGION} \
    --allow-unauthenticated \
    --memory 4Gi \
    --cpu 2 \
    --timeout 540s \
    --max-instances 1 \
    --set-env-vars="GCP_PROJECT_ID=${PROJECT_ID},GOOGLE_SHEETS_SPREADSHEET_ID=1c9UovYjai7fH25FxRZ_qw0Q4B8Td6JRl0aI9BAhjeNU,GOOGLE_SHEETS_WORKSHEET_NAME=NHL_Current" \
    --set-secrets="ODDS_API_KEY=odds-api-key:latest" \
    --set-secrets="GOOGLE_SHEETS_CREDENTIALS=google-sheets-credentials:latest"

# Get the service URL
SERVICE_URL=$(gcloud run services describe ${SERVICE_NAME} \
    --platform managed \
    --region ${REGION} \
    --format 'value(status.url)')

echo ""
echo "=========================================="
echo "Deployment complete!"
echo "=========================================="
echo "Service URL: ${SERVICE_URL}"
echo ""
echo "Next steps:"
echo "1. Test the service: curl ${SERVICE_URL}/health"
echo "2. Set up Cloud Scheduler (see README_DEPLOYMENT.md)"
echo ""

