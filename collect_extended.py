#!/usr/bin/env python3
"""
Opportunity Radar - Extended Sources
Additional collectors: GitHub, Product Hunt, Patents, Papers With Code, etc.
"""

import json
import os
import re
import sqlite3
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

try:
    import feedparser
    HAS_FEEDPARSER = True
except ImportError:
    HAS_FEEDPARSER = False


class ExtendedOpportunityCollector:
    """Extended collectors for additional AI sources"""
    
    def __init__(self, db_path: str = "opportunity_radar.db"):
        self.db_path = db_path
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Opportunity-Radar-Bot/1.0 (Research Purpose)'
        })
    
    def _insert_opportunity(self, title: str, description: str, url: str, 
                           source_name: str, source_type: str,
                           published_at: Optional[datetime] = None) -> bool:
        """Insert opportunity if not exists. Returns True if new."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                INSERT INTO opportunities (title, description, source_url, source_name, source_type, published_at, discovered_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (title, description, url, source_name, source_type, published_at, datetime.now().isoformat()))
            conn.commit()
            conn.close()
            return True
        except sqlite3.IntegrityError:
            conn.close()
            return False
    
    # ==================== GITHUB TRENDING ====================
    
    def collect_from_github(self, max_results: int = 10) -> int:
        """Collect trending AI/ML repositories from GitHub"""
        print(f"\n⚡ Collecting from GitHub...")
        new_count = 0
        
        # Search for trending AI repos (last 30 days, by stars)
        search_queries = [
            "machine learning stars:>100 pushed:>2025-01-01",
            "artificial intelligence stars:>100 pushed:>2025-01-01",
            "llm stars:>50 pushed:>2025-01-01",
            "computer vision stars:>50 pushed:>2025-01-01"
        ]
        
        github_token = os.getenv("GITHUB_TOKEN")
        headers = {}
        if github_token:
            headers["Authorization"] = f"token {github_token}"
        else:
            print("  ! GITHUB_TOKEN not set - using unauthenticated (rate limited)")
        
        for query in search_queries:
            try:
                url = f"https://api.github.com/search/repositories"
                params = {
                    "q": query,
                    "sort": "updated",
                    "order": "desc",
                    "per_page": 5
                }
                
                resp = self.session.get(url, headers=headers, params=params, timeout=30)
                
                if resp.status_code == 403:
                    print(f"  ✗ GitHub rate limit hit - try setting GITHUB_TOKEN")
                    break
                
                if resp.status_code != 200:
                    continue
                
                data = resp.json()
                
                for repo in data.get("items", []):
                    # Filter for AI use case repositories
                    if not self._is_ai_use_case_repo(repo):
                        continue
                    
                    title = f"{repo['full_name']}: {repo['description'][:80] if repo['description'] else 'AI Repository'}"
                    description = f"""
GitHub Repository: {repo['full_name']}
Stars: {repo['stargazers_count']} | Language: {repo['language'] or 'Multi'}
{repo['description'] or ''}

Topics: {', '.join(repo.get('topics', [])[:5])}
Last updated: {repo['updated_at']}
                    """.strip()
                    
                    if self._insert_opportunity(
                        title=title,
                        description=description[:2000],
                        url=repo['html_url'],
                        source_name="GitHub",
                        source_type="github",
                        published_at=datetime.fromisoformat(repo['created_at'].replace('Z', '+00:00'))
                    ):
                        new_count += 1
                        print(f"  + {repo['full_name'][:50]}...")
                        
            except Exception as e:
                print(f"  ✗ Error fetching GitHub: {e}")
        
        print(f"  → {new_count} new opportunities")
        return new_count
    
    def _is_ai_use_case_repo(self, repo: Dict) -> bool:
        """Filter GitHub repos for AI use cases vs. tutorials/frameworks"""
        text = (repo.get('description', '') + ' ' + ' '.join(repo.get('topics', []))).lower()
        
        # Use case indicators
        use_case_terms = [
            'application', 'detection', 'classification', 'prediction',
            'diagnosis', 'automation', 'analysis', 'monitoring',
            'chatbot', 'assistant', 'recommendation', 'forecast',
            'recognition', 'generation', 'synthesis', 'optimization'
        ]
        
        # Exclude these (tutorials, frameworks, learning resources)
        exclude_terms = [
            'tutorial', 'course', 'learn', 'awesome-list', 'curated',
            'roadmap', 'cheatsheet', 'interview', 'leetcode',
            'framework only', 'library only', 'sdk', 'wrapper'
        ]
        
        use_score = sum(1 for term in use_case_terms if term in text)
        exclude_score = sum(1 for term in exclude_terms if term in text)
        
        # Also check for reasonable star count (not too small)
        has_stars = repo.get('stargazers_count', 0) > 50
        
        return use_score > 0 and exclude_score < 2 and has_stars
    
    # ==================== PRODUCT HUNT ====================
    
    def collect_from_product_hunt(self, max_results: int = 10) -> int:
        """Collect AI product launches from Product Hunt"""
        print(f"\n🚀 Collecting from Product Hunt...")
        new_count = 0
        
        # Product Hunt requires API token for full access
        ph_token = os.getenv("PRODUCT_HUNT_TOKEN")
        
        if not ph_token:
            print("  ! PRODUCT_HUNT_TOKEN not set - using public feed (limited)")
            # Fallback to RSS feed
            return self._collect_from_product_hunt_rss()
        
        try:
            # GraphQL query for recent AI posts
            url = "https://api.producthunt.com/v2/api/graphql"
            headers = {
                "Authorization": f"Bearer {ph_token}",
                "Content-Type": "application/json"
            }
            
            query = """
            {
              posts(first: 20, topic: "artificial-intelligence") {
                edges {
                  node {
                    id
                    name
                    tagline
                    description
                    url
                    createdAt
                    votesCount
                    topics { edges { node { name } } }
                  }
                }
              }
            }
            """
            
            resp = self.session.post(url, headers=headers, json={"query": query}, timeout=30)
            data = resp.json()
            
            for edge in data.get('data', {}).get('posts', {}).get('edges', []):
                post = edge['node']
                
                if not self._is_ai_use_case_product(post):
                    continue
                
                title = f"{post['name']}: {post['tagline']}"
                description = f"""
Product Hunt Launch

{post['description'] or post['tagline']}

Votes: {post['votesCount']}
Topics: {', '.join([t['node']['name'] for t in post['topics']['edges'][:5]])}
                """.strip()
                
                created = datetime.fromisoformat(post['createdAt'].replace('Z', '+00:00'))
                
                if self._insert_opportunity(
                    title=title,
                    description=description[:2000],
                    url=post['url'],
                    source_name="Product Hunt",
                    source_type="product_launch",
                    published_at=created
                ):
                    new_count += 1
                    print(f"  + {post['name'][:50]}...")
                    
        except Exception as e:
            print(f"  ✗ Error fetching Product Hunt: {e}")
            # Try RSS fallback
            return self._collect_from_product_hunt_rss()
        
        print(f"  → {new_count} new opportunities")
        return new_count
    
    def _collect_from_product_hunt_rss(self) -> int:
        """Fallback RSS collection from Product Hunt"""
        new_count = 0
        
        try:
            if not HAS_FEEDPARSER:
                return 0
            
            feed = feedparser.parse("https://www.producthunt.com/feed?category=ai")
            cutoff = datetime.now() - timedelta(days=7)
            
            for entry in feed.entries[:10]:
                title = entry.get('title', '')
                if not self._is_ai_use_case_text(title):
                    continue
                
                description = BeautifulSoup(entry.get('summary', ''), 'html.parser').get_text()[:1500]
                
                if self._insert_opportunity(
                    title=title,
                    description=description,
                    url=entry.get('link', ''),
                    source_name="Product Hunt",
                    source_type="product_launch"
                ):
                    new_count += 1
                    print(f"  + {title[:50]}... (RSS)")
                    
        except Exception as e:
            print(f"  ✗ RSS fallback failed: {e}")
        
        return new_count
    
    def _is_ai_use_case_product(self, post: Dict) -> bool:
        """Check if Product Hunt post is an AI use case"""
        text = (post.get('tagline', '') + ' ' + post.get('description', '')).lower()
        return self._is_ai_use_case_text(text)
    
    # ==================== PATENTS (USPTO) ====================
    
    def collect_from_uspto_patents(self, max_results: int = 10) -> int:
        """Collect recent AI-related patents from USPTO"""
        print(f"\n📜 Collecting from USPTO Patents...")
        new_count = 0
        
        # USPTO Open Data API
        # Search for AI patents filed in last 30 days
        try:
            # Use USPTO's Patent Public Search API
            url = "https://developer.uspto.gov/ipmarketplace-api/search"
            
            # Search terms for AI patents
            search_terms = [
                "artificial intelligence",
                "machine learning",
                "neural network",
                "deep learning",
                "computer vision"
            ]
            
            for term in search_terms:
                params = {
                    "q": term,
                    "f": "[application_filing_date:2025-01-01 TO 2026-12-31]",
                    "rows": 5,
                    "sort": "application_filing_date desc"
                }
                
                try:
                    resp = self.session.get(url, params=params, timeout=30)
                    if resp.status_code != 200:
                        continue
                    
                    data = resp.json()
                    
                    for patent in data.get('patents', [])[:5]:
                        title = patent.get('invention_title', '')
                        
                        # Filter for AI applications
                        if not self._is_ai_use_case_text(title + ' ' + patent.get('abstract', '')):
                            continue
                        
                        description = f"""
USPTO Patent Application
Patent Number: {patent.get('patent_number', 'Pending')}
Filing Date: {patent.get('application_filing_date', 'N/A')}
Assignee: {patent.get('assignee', 'N/A')}

Abstract:
{patent.get('abstract', 'No abstract available')[:500]}
                        """.strip()
                        
                        filed_date = None
                        if patent.get('application_filing_date'):
                            filed_date = datetime.strptime(patent['application_filing_date'], '%Y-%m-%d')
                        
                        if self._insert_opportunity(
                            title=f"Patent: {title}",
                            description=description[:2000],
                            url=f"https://patents.google.com/patent/{patent.get('patent_number', '')}",
                            source_name="USPTO",
                            source_type="patent",
                            published_at=filed_date
                        ):
                            new_count += 1
                            print(f"  + Patent: {title[:50]}...")
                            
                except Exception as e:
                    print(f"  ✗ Error with term '{term}': {e}")
                    continue
                    
        except Exception as e:
            print(f"  ✗ Error fetching patents: {e}")
        
        print(f"  → {new_count} new opportunities")
        return new_count
    
    # ==================== PAPERS WITH CODE ====================
    
    def collect_from_papers_with_code(self, max_results: int = 10) -> int:
        """Collect trending papers with code implementations"""
        print(f"\n📊 Collecting from Papers With Code...")
        new_count = 0
        
        try:
            # Papers With Code API
            url = "https://paperswithcode.com/api/v1/papers/"
            params = {
                "ordering": "-published",
                "items_per_page": 20
            }
            
            resp = self.session.get(url, params=params, timeout=30)
            
            if resp.status_code != 200:
                print(f"  ✗ API error: {resp.status_code}")
                return 0
            
            data = resp.json()
            
            for paper in data.get('results', [])[:max_results]:
                # Check if paper has code
                if not paper.get('github_url'):
                    continue
                
                # Filter for AI use cases
                abstract = paper.get('abstract', '')
                title = paper.get('title', '')
                
                if not self._is_application_paper_extended(title, abstract):
                    continue
                
                description = f"""
Paper With Code Implementation

{abstract[:800]}

📄 arXiv: {paper.get('url_pdf', 'N/A')}
💻 Code: {paper.get('github_url', 'N/A')}
⭐ Stars: {paper.get('stars', 'N/A')}
Framework: {paper.get('framework', 'N/A')}
                """.strip()
                
                published = None
                if paper.get('published'):
                    published = datetime.strptime(paper['published'], '%Y-%m-%d')
                
                if self._insert_opportunity(
                    title=title,
                    description=description[:2000],
                    url=paper.get('url_abs') or paper.get('url_pdf', ''),
                    source_name="Papers With Code",
                    source_type="academic",
                    published_at=published
                ):
                    new_count += 1
                    print(f"  + {title[:50]}...")
                    
        except Exception as e:
            print(f"  ✗ Error fetching Papers With Code: {e}")
        
        print(f"  → {new_count} new opportunities")
        return new_count
    
    def _is_application_paper_extended(self, title: str, abstract: str) -> bool:
        """Extended heuristic for application papers"""
        text = (title + " " + abstract).lower()
        
        app_terms = [
            "application", "deployment", "industry", "clinical", "medical",
            "financial", "agriculture", "manufacturing", "robotics", "autonomous",
            "detection", "diagnosis", "prediction", "forecasting", "optimization",
            "healthcare", "drug", "materials", "energy", "transportation",
            "real-world", "production", "industrial", "commercial"
        ]
        
        theory_terms = [
            "theorem", "proof only", "convergence analysis", "theoretical",
            "pure mathematics", "complexity theory", "bounds only"
        ]
        
        app_score = sum(1 for term in app_terms if term in text)
        theory_score = sum(1 for term in theory_terms if term in text)
        
        return app_score > theory_score
    
    # ==================== HUGGING FACE ====================
    
    def collect_from_hugging_face(self, max_results: int = 10) -> int:
        """Collect trending models and datasets from Hugging Face"""
        print(f"\n🤗 Collecting from Hugging Face...")
        new_count = 0
        
        try:
            # Hugging Face API for models
            url = "https://huggingface.co/api/models"
            params = {
                "sort": "downloads",
                "direction": -1,
                "limit": 20,
                "filter": "task"
            }
            
            resp = self.session.get(url, params=params, timeout=30)
            
            if resp.status_code != 200:
                print(f"  ✗ API error: {resp.status_code}")
                return 0
            
            models = resp.json()
            
            for model in models[:max_results]:
                # Skip base models, focus on application models
                model_id = model.get('id', '')
                
                # Filter for application-specific models
                if not self._is_hf_use_case_model(model):
                    continue
                
                description = f"""
Hugging Face Model

Model ID: {model_id}
Downloads: {model.get('downloads', 0):,}
Likes: {model.get('likes', 0)}
Tags: {', '.join(model.get('tags', [])[:5])}
Pipeline: {model.get('pipeline_tag', 'N/A')}

{model.get('description', 'No description')[:500]}
                """.strip()
                
                if self._insert_opportunity(
                    title=f"HF Model: {model_id.split('/')[-1][:60]}",
                    description=description[:2000],
                    url=f"https://huggingface.co/{model_id}",
                    source_name="Hugging Face",
                    source_type="github"
                ):
                    new_count += 1
                    print(f"  + {model_id.split('/')[-1][:40]}...")
                    
        except Exception as e:
            print(f"  ✗ Error fetching Hugging Face: {e}")
        
        print(f"  → {new_count} new opportunities")
        return new_count
    
    def _is_hf_use_case_model(self, model: Dict) -> bool:
        """Filter Hugging Face models for use cases"""
        tags = ' '.join(model.get('tags', [])).lower()
        model_id = model.get('id', '').lower()
        
        # Application indicators
        app_tags = [
            'summarization', 'translation', 'question-answering',
            'text-classification', 'ner', 'sentiment', 'chatbot',
            'image-classification', 'object-detection', 'ocr',
            'speech-recognition', 'text-to-speech', 'code'
        ]
        
        # Exclude base models
        exclude = ['base', 'foundation', 'pretrained', 'checkpoint']
        
        has_app = any(tag in tags or tag in model_id for tag in app_tags)
        is_base = any(ex in tags or ex in model_id for ex in exclude)
        
        return has_app and not is_base and model.get('downloads', 0) > 1000
    
    # ==================== CRUNCHBASE (STARTUPS) ====================
    
    def collect_from_crunchbase(self, max_results: int = 10) -> int:
        """Collect AI startup funding news from Crunchbase"""
        print(f"\n💰 Collecting from Crunchbase...")
        new_count = 0
        
        # Crunchbase requires API key
        cb_key = os.getenv("CRUNCHBASE_API_KEY")
        
        if not cb_key:
            print("  ! CRUNCHBASE_API_KEY not set - skipping (get key at crunchbase.com)")
            return 0
        
        try:
            url = "https://api.crunchbase.com/api/v4/searches/funding_rounds"
            headers = {"X-cb-user-key": cb_key}
            
            # Search for recent AI funding
            data = {
                "field_ids": ["funding_round_money_raised", "funding_round_announced_on", 
                             "organization_name", "organization_description", "funding_round_name"],
                "query": [
                    {"field_id": "organization_description", "operator_id": "contains", "value": "artificial intelligence"}
                ],
                "order": [{"field_id": "funding_round_announced_on", "sort": "desc"}],
                "limit": 10
            }
            
            resp = self.session.post(url, headers=headers, json=data, timeout=30)
            
            if resp.status_code != 200:
                print(f"  ✗ API error: {resp.status_code}")
                return 0
            
            result = resp.json()
            
            for item in result.get('entities', []):
                props = item.get('properties', {})
                
                title = f"{props.get('organization_name', 'Unknown')} raises funding for AI"
                description = f"""
AI Startup Funding Round

Company: {props.get('organization_name', 'N/A')}
Round: {props.get('funding_round_name', 'N/A')}
Amount: {props.get('funding_round_money_raised', {}).get('value_usd', 'Undisclosed')}
Announced: {props.get('funding_round_announced_on', 'N/A')}

{props.get('organization_description', 'No description')[:600]}
                """.strip()
                
                announced = None
                if props.get('funding_round_announced_on'):
                    announced = datetime.strptime(props['funding_round_announced_on'], '%Y-%m-%d')
                
                if self._insert_opportunity(
                    title=title,
                    description=description[:2000],
                    url=f"https://www.crunchbase.com/organization/{props.get('organization_identifier', {}).get('value', '')}",
                    source_name="Crunchbase",
                    source_type="news",
                    published_at=announced
                ):
                    new_count += 1
                    print(f"  + {props.get('organization_name', 'Unknown')[:40]}...")
                    
        except Exception as e:
            print(f"  ✗ Error fetching Crunchbase: {e}")
        
        print(f"  → {new_count} new opportunities")
        return new_count
    
    # ==================== HELPER METHODS ====================
    
    def _is_ai_use_case_text(self, text: str) -> bool:
        """Check if text describes an AI use case"""
        text = text.lower()
        
        use_case_terms = [
            'ai ', 'artificial intelligence', 'machine learning', 'ml ',
            'automation', 'prediction', 'detection', 'classification',
            'analysis', 'assistant', 'chatbot', 'recommendation',
            'optimization', 'recognition', 'generation', 'synthesis'
        ]
        
        return any(term in text for term in use_case_terms)


def run_extended_collection(db_path: str = "opportunity_radar.db") -> Dict[str, int]:
    """Run all extended collectors"""
    collector = ExtendedOpportunityCollector(db_path)
    
    results = {}
    
    print("\n" + "="*60)
    print("EXTENDED SOURCES COLLECTION")
    print("="*60)
    
    results['github'] = collector.collect_from_github(max_results=10)
    results['product_hunt'] = collector.collect_from_product_hunt(max_results=10)
    results['patents'] = collector.collect_from_uspto_patents(max_results=10)
    results['papers_with_code'] = collector.collect_from_papers_with_code(max_results=10)
    results['hugging_face'] = collector.collect_from_hugging_face(max_results=10)
    results['crunchbase'] = collector.collect_from_crunchbase(max_results=10)
    
    total = sum(results.values())
    
    print("\n" + "="*60)
    print(f"Extended collection complete: {total} new opportunities")
    print("="*60)
    for source, count in results.items():
        print(f"  • {source}: {count}")
    
    return results


if __name__ == "__main__":
    import sys
    db_path = sys.argv[1] if len(sys.argv) > 1 else "opportunity_radar.db"
    run_extended_collection(db_path)
