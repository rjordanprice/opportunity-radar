#!/usr/bin/env python3
"""
AI Opportunity Classifier
Uses LLM to classify AI use cases by maturity and category
"""

import json
import os
import sqlite3
from dataclasses import dataclass
from typing import Optional
from datetime import datetime
from pathlib import Path

# Try to load .env file if it exists
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).parent / '.env'
    if env_path.exists():
        load_dotenv(env_path)
except ImportError:
    pass  # python-dotenv not installed, rely on environment variables

# Try to import OpenAI, fall back to other providers
try:
    from openai import OpenAI
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False


@dataclass
class ClassificationResult:
    maturity: str
    maturity_reasoning: str
    confidence_score: float
    industry: str
    ai_technique: str
    use_case_type: str
    geography: Optional[str]


class OpportunityClassifier:
    """Classifies AI opportunities using LLM"""
    
    MATURITY_DEFINITIONS = {
        "Prime Time": "Commercially deployed, proven ROI, established vendors, mainstream adoption",
        "Emerging": "Pilot projects, early adoption, mixed results, limited commercial deployment",
        "Frontier": "Research/experimental, no commercial deployment yet, academic or lab stage"
    }
    
    def __init__(self, model: str = "gpt-4o-mini", api_key: Optional[str] = None):
        self.model = model
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        
        if not HAS_OPENAI:
            raise ImportError("OpenAI package not installed. Run: pip install openai")
        
        if not self.api_key:
            raise ValueError("OpenAI API key required. Set OPENAI_API_KEY environment variable.")
        
        self.client = OpenAI(api_key=self.api_key)
    
    def _build_prompt(self, title: str, description: str) -> str:
        """Build classification prompt"""
        return f"""Analyze this AI use case and classify it according to the following maturity framework:

MATURITY LEVELS:
- Prime Time: Commercially deployed, proven ROI, established vendors, mainstream adoption
- Emerging: Pilot projects, early adoption, mixed results, limited commercial deployment  
- Frontier: Research/experimental, no commercial deployment yet, academic or lab stage

CLASSIFICATION TASK:
Title: {title}
Description: {description}

Provide a JSON response with:
{{
    "maturity": "Prime Time|Emerging|Frontier",
    "maturity_reasoning": "2-3 sentences explaining why this maturity level",
    "confidence_score": 0.0-1.0,
    "industry": "Primary industry sector (e.g., Healthcare, Finance, Manufacturing, Agriculture, Education, Retail, Energy, Transportation, Media, Legal, etc.)",
    "ai_technique": "Primary AI technique (e.g., LLM/GenAI, Computer Vision, NLP, Robotics, Predictive Analytics, Reinforcement Learning, etc.)",
    "use_case_type": "Type of use case (e.g., Automation, Prediction, Generation, Optimization, Detection, Recommendation, etc.)",
    "geography": "Geographic focus if mentioned (e.g., Global, North America, Europe, Asia, or specific country), or null"
}}

Be critical in your assessment. Look for evidence of actual deployment vs. research claims."""

    def classify(self, title: str, description: str) -> ClassificationResult:
        """Classify an opportunity"""
        prompt = self._build_prompt(title, description)
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are an expert AI analyst specializing in market maturity assessment. Be objective and evidence-based."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.3
            )
            
            result = json.loads(response.choices[0].message.content)
            
            # Normalize maturity value
            maturity = result.get("maturity", "Uncategorized")
            if maturity not in ["Prime Time", "Emerging", "Frontier"]:
                # Try to map common variations
                maturity_lower = maturity.lower()
                if "prime" in maturity_lower or "mature" in maturity_lower:
                    maturity = "Prime Time"
                elif "emerging" in maturity_lower or "early" in maturity_lower:
                    maturity = "Emerging"
                elif "frontier" in maturity_lower or "research" in maturity_lower:
                    maturity = "Frontier"
                else:
                    maturity = "Uncategorized"
            
            return ClassificationResult(
                maturity=maturity,
                maturity_reasoning=result.get("maturity_reasoning", ""),
                confidence_score=float(result.get("confidence_score", 0.5)),
                industry=result.get("industry", "Unknown"),
                ai_technique=result.get("ai_technique", "Unknown"),
                use_case_type=result.get("use_case_type", "Unknown"),
                geography=result.get("geography")
            )
            
        except Exception as e:
            print(f"Classification error: {e}")
            # Return default classification on error
            return ClassificationResult(
                maturity="Uncategorized",
                maturity_reasoning=f"Classification failed: {str(e)}",
                confidence_score=0.0,
                industry="Unknown",
                ai_technique="Unknown",
                use_case_type="Unknown",
                geography=None
            )


def classify_pending_opportunities(db_path: str, model: str = "gpt-4o-mini"):
    """Classify all unclassified opportunities in database"""
    classifier = OpportunityClassifier(model=model)
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Get unclassified opportunities
    cursor.execute("""
        SELECT id, title, description 
        FROM opportunities 
        WHERE maturity = 'Uncategorized' OR maturity IS NULL
    """)
    
    pending = cursor.fetchall()
    print(f"Found {len(pending)} opportunities to classify")
    
    classified_count = 0
    for opp_id, title, description in pending:
        print(f"\nClassifying: {title[:60]}...")
        
        result = classifier.classify(title, description or "")
        
        cursor.execute("""
            UPDATE opportunities 
            SET maturity = ?,
                maturity_reasoning = ?,
                confidence_score = ?,
                industry = ?,
                ai_technique = ?,
                use_case_type = ?,
                geography = ?,
                classified_at = ?,
                classifier_model = ?
            WHERE id = ?
        """, (
            result.maturity,
            result.maturity_reasoning,
            result.confidence_score,
            result.industry,
            result.ai_technique,
            result.use_case_type,
            result.geography,
            datetime.now().isoformat(),
            model,
            opp_id
        ))
        
        classified_count += 1
        print(f"  → {result.maturity} ({result.industry}, {result.ai_technique})")
    
    conn.commit()
    conn.close()
    
    print(f"\n✓ Classified {classified_count} opportunities")
    return classified_count


if __name__ == "__main__":
    import sys
    
    db_path = sys.argv[1] if len(sys.argv) > 1 else "opportunity_radar.db"
    model = sys.argv[2] if len(sys.argv) > 2 else "gpt-4o-mini"
    
    classify_pending_opportunities(db_path, model)
