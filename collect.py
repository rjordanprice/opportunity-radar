#!/usr/bin/env python3
"""
Opportunity Radar Collector
Fetches AI use cases from multiple sources and stores in database
"""

import json
import os
import sqlite3
import re
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

# RSS feed parsing
try:
    import feedparser
    HAS_FEEDPARSER = True
except ImportError:
    HAS_FEEDPARSER = False


class OpportunityCollector:
    """Collects AI opportunities from various sources"""
    
    def __init__(self, db_path: str = "opportunity_radar.db"):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Initialize database if not exists"""
        conn = sqlite3.connect(self.db_path)
        with open("schema.sql", "r") as f:
            conn.executescript(f.read())
        conn.close()
    
    def _insert_opportunity(self, title: str, description: str, url: str, 
                           source_name: str, source_type: str,
                           published_at: Optional[datetime] = None) -> bool:
        """Insert opportunity if not exists. Returns True if new."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                INSERT INTO opportunities (title, description, source_url, source_name, source_type, published_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (title, description, url, source_name, source_type, published_at))
            conn.commit()
            conn.close()
            return True
        except sqlite3.IntegrityError:
            # Already exists
            conn.close()
            return False
    
    def collect_from_arxiv(self, categories: List[str] = None, max_results: int = 20) -> int:
        """Collect from arXiv CS/AI papers"""
        if categories is None:
            categories = ["cs.AI", "cs.LG", "cs.CL", "cs.CV", "cs.RO"]
        
        print(f"\n📚 Collecting from arXiv...")
        new_count = 0
        
        for category in categories:
            url = f"http://export.arxiv.org/api/query?search_query=cat:{category}&sortBy=submittedDate&sortOrder=descending&max_results={max_results}"
            
            try:
                if HAS_FEEDPARSER:
                    feed = feedparser.parse(url)
                    for entry in feed.entries[:max_results]:
                        title = entry.get("title", "").replace("\n", " ").strip()
                        abstract = entry.get("summary", "")
                        paper_url = entry.get("link", "")
                        published = datetime.fromisoformat(entry.get("published", "").replace("Z", "+00:00"))
                        
                        # Check if it's a use case/application paper
                        if self._is_application_paper(title, abstract):
                            if self._insert_opportunity(
                                title=title,
                                description=abstract[:2000],
                                url=paper_url,
                                source_name="arXiv",
                                source_type="academic",
                                published_at=published
                            ):
                                new_count += 1
                                print(f"  + {title[:60]}...")
                else:
                    # Fallback to requests + XML parsing
                    resp = requests.get(url, timeout=30)
                    # Simple regex extraction as fallback
                    pass
                    
            except Exception as e:
                print(f"  ✗ Error fetching {category}: {e}")
        
        print(f"  → {new_count} new opportunities")
        return new_count
    
    def _is_application_paper(self, title: str, abstract: str) -> bool:
        """Heuristic to detect application/use case papers vs. theory"""
        text = (title + " " + abstract).lower()
        
        # Application indicators
        app_terms = [
            "application", "deployment", "industry", "clinical", "medical",
            "financial", "agriculture", "manufacturing", "robotics", "autonomous",
            "detection", "diagnosis", "prediction", "forecasting", "optimization",
            "healthcare", "drug", "materials", "energy", "transportation"
        ]
        
        # Theory/method indicators (exclude these)
        theory_terms = [
            "theorem", "proof", "convergence", "bounds", "theoretical analysis",
            "pure mathematics", "complexity theory"
        ]
        
        app_score = sum(1 for term in app_terms if term in text)
        theory_score = sum(1 for term in theory_terms if term in text)
        
        return app_score > theory_score
    
    def collect_from_tech_news(self, days_back: int = 1) -> int:
        """Collect from tech news RSS feeds"""
        feeds = [
            ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/"),
            ("VentureBeat AI", "https://venturebeat.com/category/ai/feed/"),
            ("MIT Technology Review", "https://www.technologyreview.com/feed/"),
        ]
        
        print(f"\n📰 Collecting from tech news...")
        new_count = 0
        cutoff = datetime.now() - timedelta(days=days_back)
        
        for source_name, feed_url in feeds:
            try:
                if not HAS_FEEDPARSER:
                    print(f"  ! feedparser not installed, skipping RSS")
                    break
                
                feed = feedparser.parse(feed_url)
                for entry in feed.entries[:10]:
                    title = entry.get("title", "").strip()
                    summary = entry.get("summary", "") or entry.get("description", "")
                    url = entry.get("link", "")
                    
                    # Parse published date
                    published = None
                    if hasattr(entry, 'published_parsed') and entry.published_parsed:
                        published = datetime(*entry.published_parsed[:6])
                    
                    # Skip old entries
                    if published and published < cutoff:
                        continue
                    
                    # Extract clean description
                    description = BeautifulSoup(summary, "html.parser").get_text()[:1500]
                    
                    # Filter for AI use cases
                    if self._is_use_case_article(title, description):
                        if self._insert_opportunity(
                            title=title,
                            description=description,
                            url=url,
                            source_name=source_name,
                            source_type="news",
                            published_at=published
                        ):
                            new_count += 1
                            print(f"  + {title[:60]}...")
                            
            except Exception as e:
                print(f"  ✗ Error fetching {source_name}: {e}")
        
        print(f"  → {new_count} new opportunities")
        return new_count
    
    def _is_use_case_article(self, title: str, description: str) -> bool:
        """Filter articles for AI use cases vs. general AI news"""
        text = (title + " " + description).lower()
        
        # Use case indicators
        use_case_terms = [
            "uses", "deploy", "implementation", "launches", "unveils",
            "startup", "company", "enterprise", "adopts", "integrates",
            "application", "platform", "system", "tool", "solution",
            "clinical", "diagnoses", "detects", "predicts", "automation"
        ]
        
        # Exclude general news
        exclude_terms = [
            "stock", "earnings", "quarterly", "regulation", "policy",
            "congress", "senate", "lawsuit", "fired", "hired", "ceo"
        ]
        
        use_score = sum(1 for term in use_case_terms if term in text)
        exclude_score = sum(1 for term in exclude_terms if term in text)
        
        return use_score > 1 and exclude_score < 2
    
    def run_extended_collection(self) -> int:
        """Run extended collectors from collect_extended.py"""
        try:
            from collect_extended import ExtendedOpportunityCollector
            collector = ExtendedOpportunityCollector(self.db_path)
            
            print("\n" + "="*60)
            print("EXTENDED SOURCES")
            print("="*60)
            
            total = 0
            total += collector.collect_from_github(max_results=10)
            total += collector.collect_from_product_hunt(max_results=10)
            total += collector.collect_from_uspto_patents(max_results=10)
            total += collector.collect_from_papers_with_code(max_results=10)
            total += collector.collect_from_hugging_face(max_results=10)
            total += collector.collect_from_crunchbase(max_results=10)
            
            return total
        except Exception as e:
            print(f"\n⚠ Extended collection error: {e}")
            return 0
    
    def run_collection(self, run_id: int):
        """Run full collection cycle"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # Get pre-collection count
            cursor.execute("SELECT COUNT(*) FROM opportunities")
            before_count = cursor.fetchone()[0]
            
            # Collect from sources
            arxiv_new = self.collect_from_arxiv()
            news_new = self.collect_from_tech_news()
            
            # Collect from extended sources
            extended_new = self.run_extended_collection()
            
            # Get post-collection count
            cursor.execute("SELECT COUNT(*) FROM opportunities")
            after_count = cursor.fetchone()[0]
            total_new = after_count - before_count
            
            # Update run record
            cursor.execute("""
                UPDATE collection_runs 
                SET completed_at = ?, items_found = ?, items_new = ?, status = ?
                WHERE id = ?
            """, (datetime.now().isoformat(), total_new, total_new, "completed", run_id))
            
            conn.commit()
            print(f"\n{'='*50}")
            print(f"Collection complete: {total_new} new opportunities")
            print(f"  - arXiv: {arxiv_new}")
            print(f"  - News: {news_new}")
            print(f"  - Extended sources: {extended_new}")
            
        except Exception as e:
            cursor.execute("""
                UPDATE collection_runs 
                SET completed_at = ?, status = ?, error_message = ?
                WHERE id = ?
            """, (datetime.now().isoformat(), "failed", str(e), run_id))
            conn.commit()
            raise
        finally:
            conn.close()


def main():
    """CLI entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Collect AI opportunities")
    parser.add_argument("--db", default="opportunity_radar.db", help="Database path")
    parser.add_argument("--arxiv", action="store_true", help="Collect from arXiv only")
    parser.add_argument("--news", action="store_true", help="Collect from news only")
    parser.add_argument("--extended", action="store_true", help="Collect from extended sources only")
    parser.add_argument("--days", type=int, default=1, help="Days back for news")
    parser.add_argument("--source", choices=["github", "product_hunt", "patents", "papers_with_code", "hugging_face", "crunchbase"],
                       help="Collect from specific extended source")
    
    args = parser.parse_args()
    
    collector = OpportunityCollector(args.db)
    
    # Create collection run record
    conn = sqlite3.connect(args.db)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO collection_runs (source_name) VALUES (?)", ("full",))
    run_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    if args.arxiv:
        collector.collect_from_arxiv()
    elif args.news:
        collector.collect_from_tech_news(days_back=args.days)
    elif args.extended:
        collector.run_extended_collection()
    elif args.source:
        from collect_extended import ExtendedOpportunityCollector
        ext = ExtendedOpportunityCollector(args.db)
        method = getattr(ext, f"collect_from_{args.source}", None)
        if method:
            method()
        else:
            print(f"Unknown source: {args.source}")
    else:
        collector.run_collection(run_id)


if __name__ == "__main__":
    main()
