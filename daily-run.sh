#!/bin/bash
# Opportunity Radar - Daily Automated Run
# Called by nanobot cron at 7am GMT

LOG_FILE="/home/nanobot/.nanobot/workspace/opportunity-radar/logs/daily-$(date +%Y-%m-%d).log"
DB_PATH="/home/nanobot/.nanobot/workspace/opportunity-radar/opportunity_radar.db"
SCRIPT_DIR="/home/nanobot/.nanobot/workspace/opportunity-radar"

# Activate virtual environment
source "$SCRIPT_DIR/.venv/bin/activate"

# Create logs directory if not exists
mkdir -p "$(dirname "$LOG_FILE")"

# Load environment variables from .env file
if [ -f "$SCRIPT_DIR/.env" ]; then
    source "$SCRIPT_DIR/.env"
else
    echo "❌ ERROR: .env file not found!" >&2
    echo "Please create $SCRIPT_DIR/.env with OPENAI_API_KEY" >&2
    exit 1
fi

# Verify API key is set
if [ -z "$OPENAI_API_KEY" ]; then
    echo "❌ ERROR: OPENAI_API_KEY not set in .env file!" >&2
    exit 1
fi

echo "🎯 Opportunity Radar - Daily Run $(date)" >> "$LOG_FILE"
echo "================================================" >> "$LOG_FILE"

# Get count before
cd "$SCRIPT_DIR"
BEFORE=$(python3 -c "import sqlite3; conn=sqlite3.connect('$DB_PATH'); c=conn.cursor(); c.execute('SELECT COUNT(*) FROM opportunities'); print(c.fetchone()[0]); conn.close()")

# Run collection
echo "📚 Collecting opportunities..." >> "$LOG_FILE"
python3 collect.py >> "$LOG_FILE" 2>&1

# Run classification
echo "🤖 Classifying opportunities..." >> "$LOG_FILE"
python3 classifier.py >> "$LOG_FILE" 2>&1

# Get count after
AFTER=$(python3 -c "import sqlite3; conn=sqlite3.connect('$DB_PATH'); c=conn.cursor(); c.execute('SELECT COUNT(*) FROM opportunities'); print(c.fetchone()[0]); conn.close()")
NEW=$((AFTER - BEFORE))

echo "" >> "$LOG_FILE"
echo "📊 Summary: $NEW new opportunities added (Total: $AFTER)" >> "$LOG_FILE"
echo "✅ Complete at $(date)" >> "$LOG_FILE"
echo "" >> "$LOG_FILE"

# Generate report if new opportunities found
if [ $NEW -gt 0 ]; then
    REPORT_FILE="reports/daily-$(date +%Y-%m-%d).md"
    mkdir -p "$(dirname "$REPORT_FILE")"
    python3 radar.py export --output "$REPORT_FILE" >> "$LOG_FILE" 2>&1
    echo "📄 Report saved to: $REPORT_FILE" >> "$LOG_FILE"
fi

# Check for Frontier opportunities discovered today
FRONTIER_OUTPUT=$(python3 notify_frontier.py "$DB_PATH")
if echo "$FRONTIER_OUTPUT" | grep -q "FRONTIER_ALERT"; then
    FRONTIER_COUNT=$(echo "$FRONTIER_OUTPUT" | grep "COUNT:" | cut -d: -f2)
    echo "🔴 FRONTIER ALERT: $FRONTIER_COUNT cutting-edge opportunities detected!" >> "$LOG_FILE"
    # Save frontier alert for notification
    echo "$FRONTIER_OUTPUT" | grep -A 100 "FRONTIER_ALERT:" | grep -v "COUNT:" > /tmp/frontier_alert.txt
fi

# Output summary for notification
echo "🎯 Opportunity Radar Complete!"
echo "New opportunities: $NEW"
echo "Total in database: $AFTER"

# Output frontier count for cron handler
if [ -n "$FRONTIER_COUNT" ]; then
    echo "FRONTIER_COUNT:$FRONTIER_COUNT"
fi
