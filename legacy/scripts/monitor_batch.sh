#!/bin/bash

# Monitor batch processing progress
echo "=== Batch Processing Monitor ==="
echo "Time: $(date)"
echo

# Check if process is running
if pgrep -f "python3.*batch_processing" > /dev/null; then
    echo "✅ Batch processing is RUNNING"
else
    echo "❌ Batch processing is NOT running"
fi

echo
echo "=== Recent Progress ==="
tail -10 /Users/<user>/Documents/TFG/Engine/batch_processing_full.log | grep -E "(SUCCESS|FAILED|completed|Results:|municipalities)"

echo
echo "=== Success/Failure Count ==="
grep -c "✅ SUCCESS" /Users/<user>/Documents/TFG/Engine/batch_processing_full.log 2>/dev/null || echo "0 successes so far"
grep -c "❌ FAILED" /Users/<user>/Documents/TFG/Engine/batch_processing_full.log 2>/dev/null || echo "0 failures so far"

echo
echo "=== Output Directory Status ==="
ls -la /Users/<user>/Documents/TFG/Engine/outputs/processed_municipalities/ | wc -l | xargs -I {} echo "{} total items in output directory"
