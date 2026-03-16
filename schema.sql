-- Opportunity Radar Database Schema
-- Tracks AI use cases with maturity classification

-- Main opportunities table
CREATE TABLE IF NOT EXISTS opportunities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT,
    source_url TEXT,
    source_name TEXT,
    source_type TEXT CHECK(source_type IN ('news', 'academic', 'github', 'product_launch', 'patent', 'other')),
    
    -- Maturity classification
    maturity TEXT CHECK(maturity IN ('Prime Time', 'Emerging', 'Frontier', 'Uncategorized')) DEFAULT 'Uncategorized',
    maturity_reasoning TEXT,
    confidence_score REAL CHECK(confidence_score BETWEEN 0 AND 1),
    
    -- Categorization
    industry TEXT,
    ai_technique TEXT,
    use_case_type TEXT,
    geography TEXT,
    
    -- Metadata
    discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMP,
    
    -- Classification metadata
    classified_at TIMESTAMP,
    classifier_model TEXT,
    
    -- Tracking
    is_reviewed BOOLEAN DEFAULT FALSE,
    is_featured BOOLEAN DEFAULT FALSE,
    notes TEXT,
    
    -- Unique constraint on source URL to avoid duplicates
    UNIQUE(source_url)
);

-- Tags for flexible categorization
CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    description TEXT,
    category TEXT
);

-- Many-to-many relationship
CREATE TABLE IF NOT EXISTS opportunity_tags (
    opportunity_id INTEGER,
    tag_id INTEGER,
    PRIMARY KEY (opportunity_id, tag_id),
    FOREIGN KEY (opportunity_id) REFERENCES opportunities(id) ON DELETE CASCADE,
    FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
);

-- Collection runs log
CREATE TABLE IF NOT EXISTS collection_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    source_name TEXT,
    items_found INTEGER DEFAULT 0,
    items_new INTEGER DEFAULT 0,
    items_classified INTEGER DEFAULT 0,
    status TEXT CHECK(status IN ('running', 'completed', 'failed')) DEFAULT 'running',
    error_message TEXT
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_opportunities_maturity ON opportunities(maturity);
CREATE INDEX IF NOT EXISTS idx_opportunities_industry ON opportunities(industry);
CREATE INDEX IF NOT EXISTS idx_opportunities_discovered ON opportunities(discovered_at);
CREATE INDEX IF NOT EXISTS idx_opportunities_reviewed ON opportunities(is_reviewed);

-- Sample queries for reference:
-- SELECT * FROM opportunities WHERE maturity = 'Frontier' ORDER BY discovered_at DESC;
-- SELECT maturity, COUNT(*) FROM opportunities GROUP BY maturity;
-- SELECT industry, maturity, COUNT(*) FROM opportunities GROUP BY industry, maturity;
