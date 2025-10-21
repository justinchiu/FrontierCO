#!/usr/bin/env python3
"""Extract problem descriptions from all config files."""

import sys
import os

problems = ['CFLP', 'CPMP', 'CVRP', 'FJSP', 'MDS', 'MIS', 'STP', 'TSP']

for problem in problems:
    config_path = f'data/{problem}/config.py'
    sys.path.insert(0, f'data/{problem}')

    try:
        # Import the config module
        config = __import__('config')

        # Print the description
        print(f"{'='*80}")
        print(f"Problem: {problem}")
        print(f"{'='*80}")
        print(config.DESCRIPTION)
        print()

        # Clean up the module
        del sys.modules['config']
        sys.path.pop(0)
    except Exception as e:
        print(f"Error loading {problem}: {e}")
        sys.path.pop(0)