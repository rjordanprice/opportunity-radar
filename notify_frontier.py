#!/usr/bin/env python3
"""
Notify when Frontier opportunities are discovered
Called by daily-run.sh
"""

import sqlite3
import sys
from datetime import datetime, timedelta

def get_today_frontier(db_path: str):
    """Get Frontier opportunities discovered today"""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, title, industry, ai_technique, use_case_type, source_name, source_url
        FROM opportunities 
        WHERE maturity = 'Frontier' 
        AND date(discovered_at) = date('now')
        ORDER BY discovered_at DESC
    """)
    
    rows = cursor.fetchall()
    conn.close()
    return rows


def format_notification(frontier_opps):
    """Format notification message"""
    count = len(frontier_opps)
    
    message = f"🔴 **Frontier Alert: {count} New Opportunity{'s' if count > 1 else ''} Detected!**\n\n"
    message += "These are cutting-edge AI use cases not yet commercially deployed:\n\n"
    
    for opp in frontier_opps[:5]:  # Show max 5
        message += f"**• {opp['title'][:80]}**\n"
        message += f"  Industry: {opp['industry']} | Technique: {opp['ai_technique']}\n"
        message += f"  Source: {opp['source_name']}\n\n"
    
    if count > 5:
        message += f"... and {count - 5} more\n\n"
    
    message += "💡 These represent early signals of where AI is heading. Worth tracking!"
    
    return message


if __name__ == "__main__":
    db_path = sys.argv[1] if len(sys.argv) > 1 else "opportunity_radar.db"
    
    frontier_opps = get_today_frontier(db_path)
    
    if frontier_opps:
        message = format_notification(frontier_opps)
        # Print to stdout for nanobot to capture and send
        print("FRONTIER_ALERT:")
        print(message)
        print(f"COUNT:{len(frontier_opps)}")
    else:
        print("NO_FRONTIER")
