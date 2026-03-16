#!/bin/bash
# Opportunity Radar - Full Pipeline Runner

set -e

echo "🎯 Opportunity Radar - Starting Collection & Classification"
echo "==========================================================="

# Check for API key
if [ -z "$OPENAI_API_KEY" ]; then
    echo "⚠️  Warning: OPENAI_API_KEY not set. Classification will be skipped."
fi

# Run collection
echo ""
echo "📚 Step 1: Collecting opportunities..."
python collect.py

# Run classification if API key is set
if [ -n "$OPENAI_API_KEY" ]; then
    echo ""
    echo "🤖 Step 2: Classifying opportunities..."
    python classifier.py
else
    echo ""
    echo "⏭️  Skipping classification (no API key)"
fi

# Show stats
echo ""
echo "📊 Step 3: Current statistics"
python radar.py stats

echo ""
echo "✅ Complete! Run 'python radar.py list' to see results."
