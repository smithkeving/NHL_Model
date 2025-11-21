#!/bin/bash
# Watch GCP Cloud Run logs in real-time

PROJECT_ID="${GCP_PROJECT_ID:-betting-model-integration}"
REGION="${GCP_REGION:-us-central1}"
SERVICE_NAME="nhl-betting-workflow"

echo "=========================================="
echo "Watching NHL Betting Workflow Logs"
echo "=========================================="
echo "Service: ${SERVICE_NAME}"
echo "Region: ${REGION}"
echo ""
echo "Press Ctrl+C to stop watching"
echo ""

# Follow logs in real-time
gcloud run services logs read ${SERVICE_NAME} \
    --platform managed \
    --region ${REGION} \
    --follow

