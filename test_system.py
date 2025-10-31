#!/usr/bin/env python3
"""Test script to verify the FrontierCO trace collection system."""

import sys
import os
from pathlib import Path
import importlib.util

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))


def test_problem_loading(problem: str) -> bool:
    """Test loading a problem configuration.

    Args:
        problem: Problem type (e.g., 'CFLP')

    Returns:
        True if successful
    """
    print(f"\nTesting {problem}...")

    try:
        # Load config module
        config_path = Path("data") / problem / "config.py"
        spec = importlib.util.spec_from_file_location(f"{problem}_config", config_path)
        config_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(config_module)

        # Check required attributes
        assert hasattr(config_module, "DESCRIPTION"), "Missing DESCRIPTION"
        assert hasattr(config_module, "load_data"), "Missing load_data function"
        assert hasattr(config_module, "solve"), "Missing solve function"

        print("  ✓ Config loaded successfully")
        print(f"  Description length: {len(config_module.DESCRIPTION)} chars")

        # Try loading an instance if available
        instance_dir = Path("instances") / problem
        if instance_dir.exists():
            instance_files = list(instance_dir.glob("*.*"))
            if instance_files:
                test_file = instance_files[0]
                print(f"  Testing instance: {test_file.name}")

                data = config_module.load_data(str(test_file))
                if isinstance(data, list) and len(data) > 0:
                    data = data[0]

                print(f"  ✓ Instance loaded: {type(data)}")
                print(
                    f"  Data keys: {list(data.keys()) if isinstance(data, dict) else 'Not a dict'}"
                )

        return True

    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False


def test_all_problems():
    """Test all problem types."""
    problems = ["CFLP", "CPMP", "CVRP", "FJSP", "MDS", "MIS", "STP", "TSP"]

    print("=" * 60)
    print("Testing FrontierCO System")
    print("=" * 60)

    results = {}
    for problem in problems:
        results[problem] = test_problem_loading(problem)

    print("\n" + "=" * 60)
    print("Test Results Summary")
    print("=" * 60)

    success_count = sum(1 for v in results.values() if v)
    for problem, success in results.items():
        status = "✓ PASS" if success else "✗ FAIL"
        print(f"  {problem}: {status}")

    print(f"\nTotal: {success_count}/{len(problems)} passed")

    # Check for instances directory
    print("\n" + "=" * 60)
    print("Checking Instance Generation")
    print("=" * 60)

    instances_dir = Path("instances")
    if instances_dir.exists():
        for problem in problems:
            problem_dir = instances_dir / problem
            if problem_dir.exists():
                files = list(problem_dir.glob("*.*"))
                print(f"  {problem}: {len(files)} instances")
            else:
                print(f"  {problem}: No instances directory")
    else:
        print("  No instances directory found")
        print("  Run: bash generate_all_instances.sh")

    # Check for API key
    print("\n" + "=" * 60)
    print("Checking Claude API Setup")
    print("=" * 60)

    if os.environ.get("ANTHROPIC_API_KEY"):
        print("  ✓ ANTHROPIC_API_KEY is set")
    else:
        print("  ✗ ANTHROPIC_API_KEY not set")
        print("  Set with: export ANTHROPIC_API_KEY='your-key'")

    # Test Anthropic SDK
    try:
        from anthropic import Anthropic

        print("  ✓ Anthropic SDK available")
    except ImportError:
        print("  ✗ Anthropic SDK not installed")
        print("  Install with: uv add anthropic")

    print("\n" + "=" * 60)
    print("Quick Start Instructions")
    print("=" * 60)
    print("1. Generate instances (if not done):")
    print("   bash generate_all_instances.sh")
    print()
    print("2. Set Claude API key:")
    print("   export ANTHROPIC_API_KEY='your-api-key'")
    print()
    print("3. Collect traces for a single problem:")
    print("   uv run python collect_claude_traces.py --problems CFLP --max-instances 2")
    print()
    print("4. Collect traces for all problems:")
    print("   uv run python collect_claude_traces.py")
    print()
    print("5. View collected traces:")
    print("   ls traces/")


if __name__ == "__main__":
    test_all_problems()
