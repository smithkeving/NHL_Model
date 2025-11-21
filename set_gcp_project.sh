#!/bin/bash
# Quick script to set GCP project for deployment

export GCP_PROJECT_ID="betting-model-integration"
export GCP_REGION="us-central1"

echo "GCP Project ID: $GCP_PROJECT_ID"
echo "GCP Region: $GCP_REGION"
echo ""
echo "To use these settings, run:"
echo "  source set_gcp_project.sh"
echo "  ./deploy.sh"
