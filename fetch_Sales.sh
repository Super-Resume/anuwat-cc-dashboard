#!/bin/bash

# Set Bangkok timezone
export TZ="Asia/Bangkok"

DATE=$(date +"%d/%m/%Y")
FILENAME="ยอดเดือน$(date +'%b%Y').html"

echo "Fetching data for $DATE..."

curl -s \
  -H "Cookie: ADMIN_SERVICE_TOKEN=ADMIN_SERVICE_TOKEN=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJleHAiOjE3NzM4MDQ1MDQsImlhdCI6MTc3MzcxODEwNCwiaXNzdWVyIjoiYWRtaW5TZXJ2aWNlIiwibnVtYmVySWQiOjIwNDQsInJvbGUiOiJhZG1pbiJ9.SInE9JZh6wyWx89u5AF8RtknvJzHkIU8NCOk_d5b4ek; at=eyJhbGciOiJIUzI1NiJ9.eyJleHAiOjE4MDUzNzcyMDEsIm5iZiI6MTc3Mzg0MTIwMSwiaWF0IjoxLjc3MzcxODEwNEU5LCJpZFVzZXIiOjIwNDQuMCwiYXV0aGVuIjoiZTE0ZTI4MzlhNjZiMDhmMGMyZjE2ZTFhYTQ5ODc3MjQyZDE3YjIzMTE2ZWE1N2Y2NDBjYTBmZTRmMjUxY2UzMSIsIl90aW1lc3RhbXAiOjE3NzM4NDEyMDF9.puFL8JHpiBHOvzBgp93KHVY8e1fYYqAEQVref6vvoFg; JSESSIONID=5FF250ED04E508B1F264A49BD1C25363" \
  -H "User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36" \
  -H "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8" \
  -H "Accept-Language: th,en;q=0.9" \
  -H "Referer: https://aecall.superresume.com/" \
  "https://aecall.superresume.com/ae/appointmentTotalResultByTrainer.jsp?date=${DATE}" \
  -o "$FILENAME"

echo "Saved to $FILENAME"

# Push to GitHub
cd "$(dirname "$0")"
git add "ยอดเดือน*.html"
git diff --cached --quiet || git commit -m "Auto-update: Total Sales Data $(date +'%d %b %Y')"
git push origin main

echo "Done!"