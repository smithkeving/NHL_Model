# Quick Start: Deploy to GCP

## Prerequisites
- GCP account with billing enabled
- `gcloud` CLI installed and authenticated

## 1. Set Your Project

```bash
export GCP_PROJECT_ID="your-project-id"
export GCP_REGION="us-central1"
```

## 2. Create Secrets

```bash
# The Odds API key
echo -n "your-api-key" | gcloud secrets create odds-api-key --data-file=-

# Google Sheets credentials (as JSON)
gcloud secrets create google-sheets-credentials --data-file=google_credentials.json
```

## 3. Deploy

```bash
chmod +x deploy.sh
./deploy.sh
```

## 4. Set Up Scheduler

```bash
# Get service URL
SERVICE_URL=$(gcloud run services describe nhl-betting-workflow \
    --platform managed \
    --region us-central1 \
    --format 'value(status.url)')

# Create daily job (9 AM Eastern)
gcloud scheduler jobs create http nhl-daily-workflow \
    --location=us-central1 \
    --schedule="0 9 * * *" \
    --uri="$SERVICE_URL" \
    --http-method=POST \
    --time-zone="America/New_York"
```

## 5. Test

```bash
# Health check
curl $SERVICE_URL/health

# Trigger manually
curl -X POST $SERVICE_URL/
```

## View Logs

```bash
gcloud run services logs read nhl-betting-workflow \
    --platform managed \
    --region us-central1 \
    --follow
```

## Troubleshooting

- **Service won't start**: Check logs, verify secrets exist
- **Workflow fails**: Check Cloud Run logs, verify API keys
- **Timeout**: Increase timeout in deploy.sh (max 900s)

See `README_DEPLOYMENT.md` for detailed documentation.

