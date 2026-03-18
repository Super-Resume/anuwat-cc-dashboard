#!/bin/bash

cd ~/Documents/GitHub/Dashboard

echo "Running Databricks notebook..."

# Run the notebook and wait for it to finish
databricks runs submit --wait \
  --existing-cluster-id YOUR_CLUSTER_ID \
  --notebook-task '{"notebook_path": "/Workspace/Users/nattadit@topgunthailand.com/All_Current_for_Github"}'

echo "Exporting CSV..."

# Download the output CSV from DBFS to local
databricks fs cp \
  dbfs:/Users/Nattadit/Documents/GitHub/Dashboard/All_Current_13MAR2026.csv \
  ./All_Current_13MAR2026.csv \
  --overwrite

echo "Pushing to GitHub..."

git add "*.csv"
git diff --cached --quiet || git commit -m "Export: Databricks data $(date +'%d %b %Y')"
git push origin main

echo "Done!"