#!/bin/bash

# Set Bangkok timezone
export TZ="Asia/Bangkok"

DATE=$(date +"%d/%m/%Y")
FILENAME="MyClient.html"

echo "Fetching data for $DATE..."

curl -s \
  -H "Cookie: ADMIN_SERVICE_TOKEN=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJleHAiOjE3NzM0OTU1NzksImlhdCI6MTc3MzQwOTE3OSwiaXNzdWVyIjoiYWRtaW5TZXJ2aWNlIiwibnVtYmVySWQiOjEwNjUsInJvbGUiOiJhZG1pbiJ9.GTUUBWTqVxkocYMCn4EHm74V6amG2LTpOIvaH6-2H9o; _gcl_au=1.1.1885707118.1773466323; ab.storage.deviceId.15948391-adec-4198-86f3-ea5446aa5f2c=g%3A748078e2-01af-48aa-9f52-2376b33e9090%7Ce%3Aundefined%7Cc%3A1773466323322%7Cl%3A1773466323322; ab.storage.sessionId.15948391-adec-4198-86f3-ea5446aa5f2c=g%3A7a525603-7345-4943-a1b7-7d175c6c8f9d%7Ce%3A1773468123396%7Cc%3A1773466323321%7Cl%3A1773466323396; _ga_9JE1W8WKX9=GS2.1.s1773466323$o1$g0$t1773466323$j60$l0$h0; _ga_QWCXJT2JHN=GS2.1.s1773466323$o1$g0$t1773466323$j60$l0$h0; _ga=GA1.1.1725996223.1773466323; _ga_M4RQMDMS8D=GS2.1.s1773466323$o1$g0$t1773466323$j60$l0$h0; _ga_2GMNL14H9H=GS2.1.s1773466323$o1$g0$t1773466323$j60$l0$h0; _fbp=fb.1.1773466323649.28935246913402481; at=eyJhbGciOiJIUzI1NiJ9.eyJleHAiOjE4MDU4MTQzNTAsIm5iZiI6MTc3NDI3ODM1MCwiaWF0IjoxLjc3MzQwOTE3OUU5LCJpZFVzZXIiOjEwNjUuMCwiYXV0aGVuIjoiYTUxZDQ2MWU0NzI3MDQxNmI3MDg2OGU5NjkyNDYyNjY3NTFkZWQxNWRmNTdhNjg1NWMwZjFiNGRiY2IyOTczZSIsIl90aW1lc3RhbXAiOjE3NzQyNzgzNTB9.JoceF2oJTZgXGShQrtJtG4V0l8utBeGg1pJGvGUbBVQ; JSESSIONID=35736986332FB94FFE8ABE6E95E2501E" \
  -H "User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36" \
  -H "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8" \
  -H "Accept-Language: th,en;q=0.9" \
  -H "Referer: https://aecall.superresume.com/" \
  "https://aecall.superresume.com/ae/TrainingAssignServ?fn=rangeJobAssignDetailByTrainer&range=all&flag=total&group=current&ae=&before3Month=&nextMonth=&mthname=,,,&assignto=all&val=1&gift=&exp1=&exp2=&startDate=&endDate=23/03/2026&association=&hrsay=&majorplayer=&subgrade=&cc=&industry=&province=&district=&lastcontact=&lastzoom=&registerID=&attendID=&rangejob=" \
  -o "$FILENAME"

echo "Saved to $FILENAME"

# Push to GitHub
cd "$(dirname "$0")"
git add "MyClient.html"
git diff --cached --quiet || git commit -m "Auto-update: My Client Data $(date +'%d %b %Y')"
git push origin main

echo "Done!"