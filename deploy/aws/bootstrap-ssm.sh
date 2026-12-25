#!/usr/bin/env bash
# bootstrap-ssm.sh – write non-secret SSM parameters required by the
# CI/CD pipeline and ECS task definitions.
#
# Run once per AWS account / region before the first deployment.
# Actual secret values (JWT_SECRET, APP_SECRET, etc.) should be written
# separately via AWS Secrets Manager or the console.
#
# Usage:
#   AWS_REGION=us-east-1 bash deploy/aws/bootstrap-ssm.sh
#
set -euo pipefail

REGION="${AWS_REGION:-us-east-1}"
CLUSTER="${ECS_CLUSTER:-commerceops-cluster}"
REPO="${ECR_REPOSITORY:-commerceops-ai}"

put() {
  aws ssm put-parameter \
    --region "$REGION" \
    --name "$1" \
    --value "$2" \
    --type "${3:-String}" \
    --overwrite \
    --no-cli-pager \
    --output text
  echo "  ✓ $1"
}

echo "Writing SSM parameters to region $REGION …"

put "/commerceops/ecs/backend-service"  "commerceops-backend"
put "/commerceops/ecs/worker-service"   "commerceops-worker"
put "/commerceops/ecs/frontend-service" "commerceops-frontend"

# Replace with real deployed URLs after the load balancer is provisioned
put "/commerceops/backend-public-url"   "https://api.commerceops.example.com"
put "/commerceops/CORS_ORIGINS"         "https://app.commerceops.example.com"
put "/commerceops/PHOENIX_COLLECTOR_ENDPOINT" "http://phoenix:6006"
put "/commerceops/LANGSMITH_PROJECT"    "commerceops-ai"

echo ""
echo "These parameters still need real values (use SecureString or Secrets Manager):"
echo "  /commerceops/DATABASE_URL"
echo "  /commerceops/REDIS_URL"
echo "  /commerceops/JWT_SECRET"
echo "  /commerceops/APP_SECRET"
echo "  /commerceops/CREDENTIAL_MASTER_KEY_ID"
echo "  /commerceops/LANGSMITH_API_KEY"
echo ""
echo "Done."
