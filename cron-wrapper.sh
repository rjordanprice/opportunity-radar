#!/bin/bash
# Cron wrapper for Opportunity Radar
# This script runs the daily collection and sends notifications

SCRIPT_DIR="/home/nanobot/.nanobot/workspace/opportunity-radar"
DB_PATH="$SCRIPT_DIR/opportunity_radar.db"

# Activate virtual environment
source "$SCRIPT_DIR/.venv/bin/activate"

# Run the daily collection
OUTPUT=$($SCRIPT_DIR/daily-run.sh 2>&1)
EXIT_CODE=$?

# Log output
echo "$OUTPUT" >> "$SCRIPT_DIR/logs/cron-$(date +%Y-%m-%d).log"

# Extract frontier count
FRONTIER_COUNT=$(echo "$OUTPUT" | grep "FRONTIER_COUNT:" | cut -d: -f2)

# Output for nanobot cron handler
if [ -n "$FRONTIER_COUNT" ] && [ "$FRONTIER_COUNT" -gt 0 ]; then
    echo "FRONTIER_DETECTED:$FRONTIER_COUNT"
    
    # Get frontier details for notification
    FRONTIER_DETAILS=$(cd "$SCRIPT_DIR" && python3 -c "
import sqlite3
from datetime import datetime
conn = sqlite3.connect('$DB_PATH')
conn.row_factory = sqlite3.Row
cursor = conn.cursor()
cursor.execute(\"\"\"
    SELECT title, industry, ai_technique, source_name 
    FROM opportunities 
    WHERE maturity = 'Frontier' 
    AND date(discovered_at) = date('now')
    ORDER BY discovered_at DESC
\"\"\")
rows = cursor.fetchall()
for row in rows[:3]:
    print(f\"• {row['title'][:70]}... ({row['industry']}, {row['ai_technique']})\")
conn.close()
")
    
    # Create notification file for nanobot to pick up
    cat > /tmp/opportunity-radar-alert.txt << EOF
🔴 **Frontier Alert: $FRONTIER_COUNT New AI Opportunity Detected!**

These cutting-edge use cases are not yet commercially deployed:

$FRONTIER_DETAILS

💡 These represent early signals of where AI is heading.

Run \`python radar.py list --maturity Frontier\` for full details.
EOF
    
    cat /tmp/opportunity-radar-alert.txt
fi

echo "$OUTPUT" | grep -E "^(🎯|New opportunities|Total in database)"

exit $EXIT_CODE
