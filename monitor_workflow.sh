#!/bin/bash
# Monitor GCP Cloud Run workflow execution

PROJECT_ID="${GCP_PROJECT_ID:-betting-model-integration}"
REGION="${GCP_REGION:-us-central1}"
SERVICE_NAME="nhl-betting-workflow"

echo "=========================================="
echo "Monitoring NHL Betting Workflow"
echo "=========================================="
echo "Service: ${SERVICE_NAME}"
echo "Region: ${REGION}"
echo ""

# Get service URL
SERVICE_URL=$(gcloud run services describe ${SERVICE_NAME} \
    --platform managed \
    --region ${REGION} \
    --format 'value(status.url)' 2>/dev/null)

if [ -z "$SERVICE_URL" ]; then
    echo "ERROR: Could not get service URL. Is the service deployed?"
    exit 1
fi

echo "Service URL: ${SERVICE_URL}"
echo ""

# Check health
echo "=== Health Check ==="
HEALTH=$(curl -s ${SERVICE_URL}/health)
echo "$HEALTH"
echo ""

# Check recent logs
echo "=== Recent Logs (last 20 lines) ==="
gcloud run services logs read ${SERVICE_NAME} \
    --platform managed \
    --region ${REGION} \
    --limit=20 \
    --format="value(timestamp,textPayload,jsonPayload.message)" 2>&1 | tail -20
echo ""

# Check for errors in last hour
echo "=== Errors in Last Hour ==="
gcloud logging read "resource.type=cloud_run_revision AND resource.labels.service_name=${SERVICE_NAME} AND severity>=ERROR" \
    --limit=10 \
    --format="table(timestamp,severity,textPayload,jsonPayload.message)" \
    --freshness=1h 2>&1 | head -15
echo ""

# Check scheduler status
echo "=== Cloud Scheduler Jobs ==="
gcloud scheduler jobs list --location=${REGION} \
    --format="table(name,schedule,state,lastAttemptTime)" 2>&1
echo ""

# Check service status
echo "=== Service Status ==="
gcloud run services describe ${SERVICE_NAME} \
    --platform managed \
    --region ${REGION} \
    --format="table(status.url,status.conditions[0].status,status.latestReadyRevisionName)" 2>&1
echo ""

# Memory usage warning
echo "=== Memory Configuration ==="
MEMORY=$(gcloud run services describe ${SERVICE_NAME} \
    --platform managed \
    --region ${REGION} \
    --format="value(spec.template.spec.containers[0].resources.limits.memory)" 2>&1)
echo "Current memory limit: ${MEMORY}"
echo ""
if [ "$MEMORY" = "2Gi" ]; then
    echo "⚠️  WARNING: Service is configured with 2Gi memory."
    echo "   Recent runs have exceeded this limit during scraping."
    echo "   Consider increasing to 4Gi or optimizing the scraping process."
fi

echo ""
echo "To follow logs in real-time, run:"
echo "  gcloud run services logs read ${SERVICE_NAME} --platform managed --region ${REGION} --follow"
echo ""
echo "To trigger workflow manually, run:"
echo "  curl -X POST ${SERVICE_URL}/"

