# 🎯 Opportunity Radar

An autonomous AI research bot that hunts for new AI use cases and categorizes them by maturity into an **Opportunity Database**.

## 📊 Maturity Framework

| Level | Description | Icon |
|-------|-------------|------|
| **Prime Time** | Commercially deployed, proven ROI, established vendors | 🟢 |
| **Emerging** | Pilot projects, early adoption, mixed results | 🟡 |
| **Frontier** | Research/experimental, no commercial deployment yet | 🔴 |

## 🚀 Quick Start

### 1. Setup Virtual Environment

```bash
cd opportunity-radar

# Create venv
python3 -m venv .venv

# Activate venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

**Note:** All scripts automatically activate the venv. For manual runs, activate first:
```bash
source .venv/bin/activate
python collect.py
```

### 2. Set API Keys

```bash
# Required
export OPENAI_API_KEY="your-key-here"

# Optional (enables extended sources)
export GITHUB_TOKEN="ghp_..."              # Higher rate limits
export PRODUCT_HUNT_TOKEN="..."            # AI product launches
export CRUNCHBASE_API_KEY="..."            # Startup funding data
```

Or copy `.env.example` to `.env` and fill in your keys.

### 3. Run Collection

```bash
# Collect from ALL sources (core + extended)
python collect.py

# Core sources only
python collect.py --arxiv     # arXiv papers
python collect.py --news      # Tech news

# Extended sources
python collect.py --extended  # All extended sources
python collect.py --source github          # GitHub only
python collect.py --source product_hunt    # Product Hunt only
python collect.py --source patents         # USPTO patents
python collect.py --source papers_with_code
python collect.py --source hugging_face
python collect.py --source crunchbase
```

### 4. Classify Opportunities

```bash
python classifier.py
```

### 5. Query Database

```bash
# View statistics
python radar.py stats

# List opportunities
python radar.py list --limit 10
python radar.py list --maturity "Frontier"
python radar.py list --recent 7

# Show details
python radar.py show 1

# Export report
python radar.py export --output report.md
```

## 📁 Project Structure

```
opportunity-radar/
├── schema.sql              # Database schema
├── collect.py              # Main data collector (core sources)
├── collect_extended.py     # ⭐ Extended sources (GitHub, PH, patents, etc.)
├── classifier.py           # LLM-based classification
├── radar.py                # CLI for querying database
├── notify_frontier.py      # ⭐ Frontier opportunity alerts
├── daily-run.sh            # Automated daily runner
├── cron-wrapper.sh         # Cron job wrapper with notifications
├── .env.example            # ⭐ API key template
├── requirements.txt        # Python dependencies
├── README.md              # This file
├── logs/                  # Execution logs
│   └── daily-YYYY-MM-DD.log
├── reports/               # Generated reports
│   └── daily-YYYY-MM-DD.md
└── opportunity_radar.db   # SQLite database
```

## 🔌 Data Sources

### Core Sources (Always Active)
| Source | Type | Description |
|--------|------|-------------|
| **arXiv** | Academic | CS/AI research papers with application focus |
| **Tech News** | News | TechCrunch, VentureBeat, MIT Tech Review |

### Extended Sources (API Keys Optional)
| Source | Type | API Key | Description |
|--------|------|---------|-------------|
| **GitHub** | Code | `GITHUB_TOKEN` | Trending AI/ML repositories with use cases |
| **Product Hunt** | Products | `PRODUCT_HUNT_TOKEN` | AI product launches and startups |
| **USPTO Patents** | Patents | Optional | Recent AI patent applications |
| **Papers With Code** | Academic | None | Papers with open-source implementations |
| **Hugging Face** | Models | None | Trending ML models and datasets |
| **Crunchbase** | Startups | `CRUNCHBASE_API_KEY` | AI startup funding rounds |

### API Key Setup

```bash
# Copy template
cp .env.example .env

# Edit with your keys
nano .env

# Source the file
source .env
```

## 🗄️ Database Schema

```sql
opportunities
├── id, title, description
├── source_url, source_name, source_type
├── maturity, maturity_reasoning, confidence_score
├── industry, ai_technique, use_case_type, geography
├── discovered_at, published_at, classified_at
└── is_reviewed, is_featured, notes
```

## 🔄 Automation

Set up daily collection:

```bash
# Add to crontab (daily at 6am)
0 6 * * * cd /path/to/opportunity-radar && python collect.py && python classifier.py
```

Or use nanobot's cron:

```bash
nanobot cron add --message "Run Opportunity Radar collection" --cron_expr "0 6 * * *"
```

## 📈 Example Queries

```bash
# Show frontier opportunities in healthcare
python radar.py list --maturity Frontier --industry Healthcare

# Show unclassified items needing review
python radar.py list --unclassified

# Show recent additions
python radar.py list --recent 3

# Show opportunities from specific sources
python radar.py list | grep "GitHub"
python radar.py list | grep "Product Hunt"

# Export report by maturity
python radar.py list --maturity Frontier --limit 50 > frontier_opportunities.md
```

## 🛣️ Roadmap

- [x] Phase 1: MVP (CLI, SQLite, basic classification)
- [ ] Phase 2: Automation (scheduled collection, alerts)
- [ ] Phase 3: Web UI (FastAPI + React dashboard)
- [ ] Phase 4: Advanced features (email summaries, trend analysis)

## 💡 Use Cases

- **VC/Investors**: Track emerging AI sectors
- **R&D Teams**: Monitor academic-to-commercial pipeline
- **Consultants**: Build market maturity maps
- **Strategy**: Identify white space opportunities

---

*Built with nanobot 🐈*
