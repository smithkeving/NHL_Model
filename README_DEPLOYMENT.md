# GCP Cloud Run Deployment Guide

This guide explains how to deploy the NHL Betting Workflow to Google Cloud Platform (GCP) Cloud Run.

## Prerequisites

1. **GCP Account**: You need a Google Cloud Platform account
2. **gcloud CLI**: Install the [Google Cloud SDK](https://cloud.google.com/sdk/docs/install)
3. **Docker**: Not required (Cloud Build handles this)
4. **Billing**: Enable billing on your GCP project (Cloud Run has a free tier)

## Initial Setup

### 1. Set Your GCP Project

```bash
export GCP_PROJECT_ID="your-gcp-project-id"
export GCP_REGION="us-central1"  # or your preferred region
```

Or update `deploy.sh` with your project ID.

### 2. Authenticate with GCP

```bash
gcloud auth login
gcloud config set project $GCP_PROJECT_ID
```

### 3. Create Secrets in Secret Manager

Store your API keys and credentials securely:

```bash
# Store The Odds API key
echo -n "your-odds-api-key" | gcloud secrets create odds-api-key --data-file=-

# Store Google Sheets credentials
gcloud secrets create google-sheets-credentials --data-file=google_credentials.json
```

**Note**: If secrets already exist, update them:
```bash
echo -n "new-api-key" | gcloud secrets versions add odds-api-key --data-file=-
```

### 4. Create Service Account (Optional but Recommended)

```bash
# Create service account
gcloud iam service-accounts create nhl-workflow-sa \
    --display-name="NHL Betting Workflow Service Account"

# Grant necessary permissions
gcloud projects add-iam-policy-binding $GCP_PROJECT_ID \
    --member="serviceAccount:nhl-workflow-sa@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
    --role="roles/secretmanager.secretAccessor"

gcloud projects add-iam-policy-binding $GCP_PROJECT_ID \
    --member="serviceAccount:nhl-workflow-sa@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
    --role="roles/run.invoker"
```

Update `deploy.sh` to use this service account:
```bash
--service-account="nhl-workflow-sa@${PROJECT_ID}.iam.gserviceaccount.com"
```

## Deployment

### Quick Deploy

```bash
chmod +x deploy.sh
./deploy.sh
```

The script will:
1. Enable required GCP APIs
2. Build the container image
3. Deploy to Cloud Run
4. Configure secrets and environment variables

### Manual Deployment Steps

If you prefer to deploy manually:

```bash
# 1. Build and push image
gcloud builds submit --tag gcr.io/$GCP_PROJECT_ID/nhl-betting-workflow

# 2. Deploy to Cloud Run
gcloud run deploy nhl-betting-workflow \
    --image gcr.io/$GCP_PROJECT_ID/nhl-betting-workflow \
    --platform managed \
    --region us-central1 \
    --allow-unauthenticated \
    --memory 2Gi \
    --cpu 2 \
    --timeout 540s \
    --set-env-vars="GCP_PROJECT_ID=$GCP_PROJECT_ID" \
    --set-secrets="ODDS_API_KEY=odds-api-key:latest" \
    --set-secrets="GOOGLE_SHEETS_CREDENTIALS=google-sheets-credentials:latest"
```

## Set Up Cloud Scheduler

Create a scheduled job to trigger the workflow daily:

```bash
# Get your Cloud Run service URL
SERVICE_URL=$(gcloud run services describe nhl-betting-workflow \
    --platform managed \
    --region us-central1 \
    --format 'value(status.url)')

# Create scheduler job (runs daily at 9 AM Eastern)
gcloud scheduler jobs create http nhl-daily-workflow \
    --location=us-central1 \
    --schedule="0 9 * * *" \
    --uri="$SERVICE_URL" \
    --http-method=POST \
    --time-zone="America/New_York" \
    --description="Daily NHL betting workflow" \
    --attempt-deadline=600s
```

### Schedule Format

The schedule uses [cron format](https://cloud.google.com/scheduler/docs/configuring/cron-job-schedules):
- `0 9 * * *` - Daily at 9:00 AM
- `0 */6 * * *` - Every 6 hours
- `0 9 * * 1-5` - Weekdays at 9:00 AM

## Testing

### Test Locally (Optional)

```bash
# Install dependencies
pip install -r requirements.txt

# Run the Flask app
python main.py

# In another terminal, test the endpoint
curl http://localhost:8080/health
curl -X POST http://localhost:8080/
```

### Test on Cloud Run

```bash
# Get service URL
SERVICE_URL=$(gcloud run services describe nhl-betting-workflow \
    --platform managed \
    --region us-central1 \
    --format 'value(status.url)')

# Test health endpoint
curl $SERVICE_URL/health

# Trigger workflow
curl -X POST $SERVICE_URL/
```

## Monitoring

### View Logs

```bash
# Stream logs
gcloud run services logs read nhl-betting-workflow \
    --platform managed \
    --region us-central1 \
    --follow

# View recent logs
gcloud run services logs read nhl-betting-workflow \
    --platform managed \
    --region us-central1 \
    --limit 50
```

### View in Cloud Console

1. Go to [Cloud Run Console](https://console.cloud.google.com/run)
2. Click on `nhl-betting-workflow`
3. View logs, metrics, and revisions

## Updating the Service

### Update Code

1. Make your changes
2. Re-run deployment:
   ```bash
   ./deploy.sh
   ```

### Update Secrets

```bash
# Update API key
echo -n "new-api-key" | gcloud secrets versions add odds-api-key --data-file=-

# The next workflow run will use the new secret automatically
```

### Rollback

```bash
# List revisions
gcloud run revisions list --service nhl-betting-workflow --region us-central1

# Rollback to previous revision
gcloud run services update-traffic nhl-betting-workflow \
    --to-revisions REVISION_NAME=100 \
    --region us-central1
```

## Configuration

### Environment Variables

Set via Cloud Run:
```bash
gcloud run services update nhl-betting-workflow \
    --set-env-vars="KEY=value" \
    --region us-central1
```

### Secrets

Secrets are automatically mounted as environment variables:
- `ODDS_API_KEY` - From Secret Manager `odds-api-key`
- `GOOGLE_SHEETS_CREDENTIALS` - From Secret Manager `google-sheets-credentials`

## Cost Estimation

**Cloud Run** (per month, assuming 1 run/day, ~5 min each):
- Compute: ~$0.10 - $0.50
- Requests: Free (within limits)

**Cloud Scheduler**: Free (first 3 jobs)

**Secret Manager**: Free (first 6 versions)

**Cloud Build**: Free (120 build-minutes/day)

**Total**: Approximately **$3-15/month**

## Troubleshooting

### Service Won't Start

1. Check logs: `gcloud run services logs read nhl-betting-workflow --region us-central1`
2. Verify secrets exist: `gcloud secrets list`
3. Check service account permissions

### Workflow Fails

1. Check Cloud Run logs
2. Verify API keys are correct in Secret Manager
3. Check Google Sheets permissions
4. Verify Selenium/Chrome setup (check Dockerfile)

### Timeout Issues

Increase timeout:
```bash
gcloud run services update nhl-betting-workflow \
    --timeout 900s \
    --region us-central1
```

### Memory Issues

Increase memory:
```bash
gcloud run services update nhl-betting-workflow \
    --memory 4Gi \
    --region us-central1
```

## Security Best Practices

1. **Use Service Accounts**: Don't use your personal account
2. **Least Privilege**: Grant only necessary permissions
3. **Secrets**: Never commit secrets to code
4. **HTTPS**: Cloud Run uses HTTPS by default
5. **Authentication**: Consider adding authentication for production

## Next Steps

1. Set up monitoring/alerting in Cloud Monitoring
2. Configure error notifications (e.g., via Pub/Sub)
3. Set up CI/CD pipeline for automated deployments
4. Add authentication if needed

## Support

For issues:
1. Check Cloud Run logs
2. Review GCP documentation
3. Check GitHub issues (if applicable)

