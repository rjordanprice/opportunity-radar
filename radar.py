#!/usr/bin/env python3
"""
Opportunity Radar CLI
Query and manage the opportunity database
"""

import sqlite3
import sys
from datetime import datetime, timedelta
from typing import Optional


def connect_db(db_path: str = "opportunity_radar.db"):
    """Connect to database with row factory"""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def list_opportunities(
    db_path: str,
    maturity: Optional[str] = None,
    industry: Optional[str] = None,
    limit: int = 20,
    unclassified_only: bool = False,
    recent_days: Optional[int] = None
):
    """List opportunities with filters"""
    conn = connect_db(db_path)
    cursor = conn.cursor()
    
    query = "SELECT * FROM opportunities WHERE 1=1"
    params = []
    
    if maturity:
        query += " AND maturity = ?"
        params.append(maturity)
    
    if industry:
        query += " AND industry LIKE ?"
        params.append(f"%{industry}%")
    
    if unclassified_only:
        query += " AND (maturity = 'Uncategorized' OR maturity IS NULL)"
    
    if recent_days:
        cutoff = (datetime.now() - timedelta(days=recent_days)).isoformat()
        query += " AND discovered_at > ?"
        params.append(cutoff)
    
    query += " ORDER BY discovered_at DESC LIMIT ?"
    params.append(limit)
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    
    print(f"\n{'='*80}")
    print(f"Found {len(rows)} opportunities")
    print(f"{'='*80}\n")
    
    for row in rows:
        maturity_emoji = {
            "Prime Time": "🟢",
            "Emerging": "🟡",
            "Frontier": "🔴",
            "Uncategorized": "⚪"
        }.get(row["maturity"], "⚪")
        
        print(f"{maturity_emoji} [{row['maturity']}] {row['title'][:70]}")
        print(f"   Industry: {row['industry']} | Technique: {row['ai_technique']}")
        print(f"   Source: {row['source_name']} | {row['discovered_at'][:16]}")
        if row['confidence_score']:
            print(f"   Confidence: {row['confidence_score']:.0%}")
        print(f"   URL: {row['source_url'][:70]}...")
        print()
    
    conn.close()


def show_stats(db_path: str):
    """Show database statistics"""
    conn = connect_db(db_path)
    cursor = conn.cursor()
    
    print(f"\n{'='*60}")
    print("OPPORTUNITY RADAR STATISTICS")
    print(f"{'='*60}\n")
    
    # Total counts
    cursor.execute("SELECT maturity, COUNT(*) FROM opportunities GROUP BY maturity")
    print("By Maturity:")
    for row in cursor.fetchall():
        emoji = {"Prime Time": "🟢", "Emerging": "🟡", "Frontier": "🔴", "Uncategorized": "⚪"}.get(row[0], "⚪")
        print(f"  {emoji} {row[0]}: {row[1]}")
    
    cursor.execute("SELECT COUNT(*) FROM opportunities")
    total = cursor.fetchone()[0]
    print(f"\n  Total: {total} opportunities\n")
    
    # By industry (top 10)
    cursor.execute("""
        SELECT industry, COUNT(*) as cnt 
        FROM opportunities 
        WHERE industry IS NOT NULL
        GROUP BY industry 
        ORDER BY cnt DESC 
        LIMIT 10
    """)
    print("Top Industries:")
    for row in cursor.fetchall():
        print(f"  • {row[0]}: {row[1]}")
    
    # By technique
    cursor.execute("""
        SELECT ai_technique, COUNT(*) as cnt 
        FROM opportunities 
        WHERE ai_technique IS NOT NULL AND ai_technique != 'Unknown'
        GROUP BY ai_technique 
        ORDER BY cnt DESC 
        LIMIT 10
    """)
    print("\nTop AI Techniques:")
    for row in cursor.fetchall():
        print(f"  • {row[0]}: {row[1]}")
    
    # Recent additions
    cursor.execute("""
        SELECT COUNT(*) FROM opportunities 
        WHERE discovered_at > datetime('now', '-7 days')
    """)
    recent = cursor.fetchone()[0]
    print(f"\n📈 Added in last 7 days: {recent}")
    
    # Pending classification
    cursor.execute("""
        SELECT COUNT(*) FROM opportunities 
        WHERE maturity = 'Uncategorized' OR maturity IS NULL
    """)
    pending = cursor.fetchone()[0]
    print(f"⏳ Pending classification: {pending}")
    
    conn.close()


def show_opportunity(db_path: str, opp_id: int):
    """Show full details of an opportunity"""
    conn = connect_db(db_path)
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM opportunities WHERE id = ?", (opp_id,))
    row = cursor.fetchone()
    
    if not row:
        print(f"Opportunity {opp_id} not found")
        return
    
    print(f"\n{'='*80}")
    print(f"ID: {row['id']}")
    print(f"Title: {row['title']}")
    print(f"{'='*80}\n")
    
    print(f"Maturity: {row['maturity']}")
    if row['maturity_reasoning']:
        print(f"Reasoning: {row['maturity_reasoning']}")
    print(f"Confidence: {row['confidence_score']:.0%}" if row['confidence_score'] else "Confidence: N/A")
    
    print(f"\nIndustry: {row['industry']}")
    print(f"AI Technique: {row['ai_technique']}")
    print(f"Use Case Type: {row['use_case_type']}")
    if row['geography']:
        print(f"Geography: {row['geography']}")
    
    print(f"\nSource: {row['source_name']} ({row['source_type']})")
    print(f"URL: {row['source_url']}")
    print(f"\nDiscovered: {row['discovered_at']}")
    if row['published_at']:
        print(f"Published: {row['published_at']}")
    
    print(f"\nDescription:\n{row['description'][:500]}...")
    
    conn.close()


def export_report(db_path: str, output_file: Optional[str] = None):
    """Export opportunities to markdown report"""
    conn = connect_db(db_path)
    cursor = conn.cursor()
    
    if not output_file:
        date_str = datetime.now().strftime("%Y-%m-%d")
        output_file = f"opportunity_radar_report_{date_str}.md"
    
    # Get all classified opportunities
    cursor.execute("""
        SELECT * FROM opportunities 
        WHERE maturity IN ('Prime Time', 'Emerging', 'Frontier')
        ORDER BY maturity, discovered_at DESC
    """)
    
    rows = cursor.fetchall()
    
    with open(output_file, 'w') as f:
        f.write(f"# Opportunity Radar Report\n\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n")
        f.write(f"Total Classified Opportunities: {len(rows)}\n\n")
        
        # By maturity
        for maturity in ["Frontier", "Emerging", "Prime Time"]:
            maturity_rows = [r for r in rows if r['maturity'] == maturity]
            if maturity_rows:
                f.write(f"\n## {maturity} ({len(maturity_rows)} opportunities)\n\n")
                
                for row in maturity_rows:
                    f.write(f"### {row['title']}\n\n")
                    f.write(f"- **Industry:** {row['industry']}\n")
                    f.write(f"- **AI Technique:** {row['ai_technique']}\n")
                    f.write(f"- **Use Case:** {row['use_case_type']}\n")
                    f.write(f"- **Source:** {row['source_name']}\n")
                    f.write(f"- **URL:** {row['source_url']}\n\n")
                    f.write(f"{row['description'][:300]}...\n\n")
                    f.write(f"---\n\n")
    
    conn.close()
    print(f"\n✓ Report exported to: {output_file}")


def main():
    """CLI entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Opportunity Radar - AI Use Case Tracker")
    parser.add_argument("--db", default="opportunity_radar.db", help="Database path")
    
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # List command
    list_parser = subparsers.add_parser("list", help="List opportunities")
    list_parser.add_argument("--maturity", choices=["Prime Time", "Emerging", "Frontier", "Uncategorized"])
    list_parser.add_argument("--industry", help="Filter by industry")
    list_parser.add_argument("--limit", type=int, default=20)
    list_parser.add_argument("--unclassified", action="store_true", help="Show only unclassified")
    list_parser.add_argument("--recent", type=int, help="Show only last N days")
    
    # Stats command
    subparsers.add_parser("stats", help="Show statistics")
    
    # Show command
    show_parser = subparsers.add_parser("show", help="Show opportunity details")
    show_parser.add_argument("id", type=int, help="Opportunity ID")
    
    # Export command
    export_parser = subparsers.add_parser("export", help="Export report")
    export_parser.add_argument("--output", help="Output file path")
    
    args = parser.parse_args()
    
    if args.command == "list":
        list_opportunities(
            args.db,
            maturity=args.maturity,
            industry=args.industry,
            limit=args.limit,
            unclassified_only=args.unclassified,
            recent_days=args.recent
        )
    elif args.command == "stats":
        show_stats(args.db)
    elif args.command == "show":
        show_opportunity(args.db, args.id)
    elif args.command == "export":
        export_report(args.db, args.output)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
