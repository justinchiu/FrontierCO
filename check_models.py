#!/usr/bin/env python3
"""Check available Claude models through Anthropic API."""

import os
from anthropic import Anthropic

# Initialize client
api_key = os.environ.get('ANTHROPIC_API_KEY')
if not api_key:
    print("Error: ANTHROPIC_API_KEY not set")
    exit(1)

client = Anthropic(api_key=api_key)

# Test Claude 4.5 Sonnet
model_ids_to_test = [
    "claude-sonnet-4-5-20250929",  # Claude 4.5 Sonnet
]

print("Testing available Claude models:")
print("=" * 50)

for model_id in model_ids_to_test:
    try:
        # Try a minimal request
        response = client.messages.create(
            model=model_id,
            max_tokens=10,
            messages=[{"role": "user", "content": "Hi"}]
        )
        print(f"✓ {model_id}: Available")
    except Exception as e:
        error_msg = str(e)
        if "model" in error_msg.lower():
            print(f"✗ {model_id}: Not available")
        else:
            print(f"? {model_id}: Error - {error_msg[:50]}...")

print("\nNote: Claude 4.5 Sonnet is the latest and most capable Sonnet model.")
print("The model ID is 'claude-sonnet-4-5-20250929'.")