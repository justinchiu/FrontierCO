#!/usr/bin/env python3
"""
Collect Claude 4.5 Sonnet traces for all FrontierCO problem instances.
This script loads problem instances, queries Claude for solutions, and saves traces.
"""

import os
import sys
import json
import time
import argparse
from pathlib import Path
from typing import Dict, List, Any, Generator
import importlib.util
from datetime import datetime

from anthropic import Anthropic


class FrontierCOTraceCollector:
    """Collect solution traces from Claude 4.5 Sonnet for FrontierCO problems."""

    PROBLEM_CONFIGS = {
        'CFLP': {'name': 'Capacitated Facility Location Problem', 'ext': '.txt'},
        'CPMP': {'name': 'Capacitated P-Median Problem', 'ext': '.txt'},
        'CVRP': {'name': 'Capacitated Vehicle Routing Problem', 'ext': '.vrp'},
        'FJSP': {'name': 'Flexible Job Shop Scheduling', 'ext': '.fjs'},
        'MDS': {'name': 'Minimum Dominating Set', 'ext': '.gr'},
        'MIS': {'name': 'Maximum Independent Set', 'ext': '.mis'},
        'STP': {'name': 'Steiner Tree Problem', 'ext': '.stp'},
        'TSP': {'name': 'Traveling Salesman Problem', 'ext': '.tsp'},
    }

    def __init__(self, model: str = "claude-sonnet-4-5-20250929",
                 base_dir: str = ".",
                 output_dir: str = "traces"):
        """Initialize the trace collector.

        Args:
            model: Model identifier for Claude
            base_dir: Base directory of FrontierCO repo
            output_dir: Directory to save traces
        """
        self.model = model
        self.base_dir = Path(base_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Initialize Anthropic client
        api_key = os.environ.get('ANTHROPIC_API_KEY')
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable not set")
        self.client = Anthropic(api_key=api_key)

        # Track costs
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cost = 0.0

    def load_problem_config(self, problem: str) -> tuple:
        """Load problem configuration and functions.

        Args:
            problem: Problem type (e.g., 'CFLP')

        Returns:
            Tuple of (description, load_data_func, solve_func)
        """
        config_path = self.base_dir / 'data' / problem / 'config.py'

        # Load the config module
        spec = importlib.util.spec_from_file_location(f"{problem}_config", config_path)
        config_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(config_module)

        return (
            config_module.DESCRIPTION,
            config_module.load_data,
            config_module.solve
        )

    def get_instance_files(self, problem: str) -> List[Path]:
        """Get all instance files for a problem type.

        Args:
            problem: Problem type

        Returns:
            List of instance file paths
        """
        instance_dir = self.base_dir / 'instances' / problem
        if not instance_dir.exists():
            print(f"Warning: No instances found for {problem}")
            return []

        ext = self.PROBLEM_CONFIGS[problem]['ext']
        files = list(instance_dir.glob(f"*{ext}"))
        return sorted(files)

    def get_small_example(self, problem: str, load_data) -> Dict[str, Any]:
        """Get a small example instance to show the data format.

        Args:
            problem: Problem type
            load_data: Function to load instance data

        Returns:
            Small example instance data
        """
        # Get the smallest instance file for this problem
        instance_files = self.get_instance_files(problem)
        if not instance_files:
            return {}

        # Try to find the smallest file
        smallest_file = min(instance_files, key=lambda f: f.stat().st_size)

        # Load the small example
        example_data = load_data(str(smallest_file))
        if isinstance(example_data, list) and len(example_data) > 0:
            example_data = example_data[0]

        return example_data

    def create_prompt(self, problem: str, description: str,
                     instance_data: Dict[str, Any], instance_name: str = None) -> str:
        """Create the prompt for Claude.

        Args:
            problem: Problem type
            description: Problem description
            instance_data: Instance data dictionary (small example for format)
            instance_name: Name of the actual instance being solved (optional)

        Returns:
            Formatted prompt string
        """
        instance_note = f"\nNote: You will be solving instance '{instance_name}', but the format is shown below.\n" if instance_name else ""

        prompt = f"""You are solving an instance of the {self.PROBLEM_CONFIGS[problem]['name']} ({problem}).

PROBLEM DESCRIPTION:
{description}
{instance_note}
EXAMPLE INSTANCE DATA FORMAT:
{json.dumps(instance_data, indent=2)}

TASK:
Write a Python function called `solve(**kwargs)` that solves this optimization problem instance.
Your function should:
1. Take the instance data as keyword arguments (matching the structure shown above)
2. Use a generator pattern with `yield` to progressively output better solutions
3. Each yielded solution should follow the exact format required by the problem
4. Continue yielding improved solutions until convergence or timeout

Important requirements:
- Use Python's `yield` keyword to produce a stream of solutions
- Each yielded solution should be better than the previous one
- The function should be self-contained and not rely on external imports except standard library
- Include clear comments explaining your approach
- Focus on solution quality while being computationally efficient
- The function must work for instances of any size, not just the example shown

Provide ONLY the Python code for the solve function, no additional explanation."""

        return prompt

    def query_claude(self, prompt: str) -> Dict[str, Any]:
        """Query Claude 4.5 Sonnet for a solution.

        Args:
            prompt: The prompt to send

        Returns:
            Dictionary with response and metadata
        """
        try:
            # Call Claude API using official SDK
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4000,
                temperature=0.7,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )

            # Extract code from response
            content = response.content[0].text if response.content else ""

            # Update token counts (Claude 4.5 Sonnet pricing)
            input_tokens = response.usage.input_tokens
            output_tokens = response.usage.output_tokens
            self.total_input_tokens += input_tokens
            self.total_output_tokens += output_tokens

            # Calculate cost (Claude 4.5 Sonnet: $3/1M input, $15/1M output)
            input_cost = input_tokens * 0.003 / 1000
            output_cost = output_tokens * 0.015 / 1000
            self.total_cost += input_cost + output_cost

            return {
                'success': True,
                'code': content,
                'input_tokens': input_tokens,
                'output_tokens': output_tokens,
                'total_tokens': input_tokens + output_tokens,
                'model': self.model,
                'timestamp': datetime.now().isoformat()
            }

        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }

    def collect_trace(self, problem: str, instance_file: Path,
                     description: str, example_data: Dict[str, Any]) -> Dict[str, Any]:
        """Collect a single trace for an instance.

        Args:
            problem: Problem type
            instance_file: Path to instance file
            description: Problem description
            example_data: Small example instance data for format

        Returns:
            Trace dictionary
        """
        print(f"  Processing {instance_file.name}...")

        # Create prompt using small example format
        prompt = self.create_prompt(problem, description, example_data, instance_file.name)

        # Query Claude
        response = self.query_claude(prompt)

        # Create trace record
        trace = {
            'problem': problem,
            'instance': instance_file.name,
            'example_format': example_data,  # Store the example format used
            'prompt': prompt,
            'response': response,
            'timestamp': datetime.now().isoformat()
        }

        return trace

    def collect_all_traces(self, problems: List[str] = None,
                          max_instances_per_problem: int = None):
        """Collect traces for all problems and instances.

        Args:
            problems: List of problems to process (None = all)
            max_instances_per_problem: Max instances per problem (None = all)
        """
        if problems is None:
            problems = list(self.PROBLEM_CONFIGS.keys())

        all_traces = {}

        for problem in problems:
            print(f"\n{'='*50}")
            print(f"Processing {problem} - {self.PROBLEM_CONFIGS[problem]['name']}")
            print(f"{'='*50}")

            # Load problem configuration once
            description, load_data, _ = self.load_problem_config(problem)

            # Get a small example for this problem type (for showing format)
            print(f"  Loading small example for format...")
            example_data = self.get_small_example(problem, load_data)

            # Get instance files
            instance_files = self.get_instance_files(problem)

            if not instance_files:
                print(f"  No instances found for {problem}")
                continue

            if max_instances_per_problem:
                instance_files = instance_files[:max_instances_per_problem]

            print(f"  Found {len(instance_files)} instances")

            # Collect traces for each instance
            problem_traces = []
            for instance_file in instance_files:
                trace = self.collect_trace(problem, instance_file, description, example_data)
                problem_traces.append(trace)

                # Save individual trace immediately
                trace_file = self.output_dir / f"{problem}_{instance_file.stem}_trace.json"
                with open(trace_file, 'w') as f:
                    json.dump(trace, f, indent=2)

                # Small delay to avoid rate limits
                time.sleep(1)

            all_traces[problem] = problem_traces

            # Save problem-level traces
            problem_trace_file = self.output_dir / f"{problem}_all_traces.json"
            with open(problem_trace_file, 'w') as f:
                json.dump(problem_traces, f, indent=2)

            print(f"  Saved {len(problem_traces)} traces for {problem}")

        # Save complete trace collection
        complete_trace_file = self.output_dir / "all_traces.json"
        with open(complete_trace_file, 'w') as f:
            json.dump(all_traces, f, indent=2)

        # Save summary
        summary = {
            'timestamp': datetime.now().isoformat(),
            'model': self.model,
            'problems_processed': list(all_traces.keys()),
            'total_instances': sum(len(traces) for traces in all_traces.values()),
            'total_input_tokens': self.total_input_tokens,
            'total_output_tokens': self.total_output_tokens,
            'total_tokens': self.total_input_tokens + self.total_output_tokens,
            'estimated_cost_usd': round(self.total_cost, 4),
            'traces_by_problem': {p: len(traces) for p, traces in all_traces.items()}
        }

        summary_file = self.output_dir / "collection_summary.json"
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)

        print(f"\n{'='*50}")
        print("COLLECTION COMPLETE")
        print(f"{'='*50}")
        print(f"Total instances processed: {summary['total_instances']}")
        print(f"Total input tokens: {summary['total_input_tokens']:,}")
        print(f"Total output tokens: {summary['total_output_tokens']:,}")
        print(f"Total tokens: {summary['total_tokens']:,}")
        print(f"Estimated cost: ${summary['estimated_cost_usd']:.2f}")
        print(f"Traces saved to: {self.output_dir}")

        return all_traces


def main():
    parser = argparse.ArgumentParser(
        description="Collect Claude 4.5 Sonnet traces for FrontierCO problems"
    )
    parser.add_argument(
        '--problems',
        nargs='+',
        choices=['CFLP', 'CPMP', 'CVRP', 'FJSP', 'MDS', 'MIS', 'STP', 'TSP'],
        help='Problems to process (default: all)'
    )
    parser.add_argument(
        '--max-instances',
        type=int,
        help='Maximum instances per problem (default: all)'
    )
    parser.add_argument(
        '--model',
        default='claude-sonnet-4-5-20250929',
        help='Claude model to use (default: Claude 4.5 Sonnet)'
    )
    parser.add_argument(
        '--output-dir',
        default='traces',
        help='Output directory for traces'
    )

    args = parser.parse_args()

    # Check for API key
    if not os.environ.get('ANTHROPIC_API_KEY'):
        print("Error: ANTHROPIC_API_KEY environment variable not set")
        print("Please set: export ANTHROPIC_API_KEY='your-api-key'")
        sys.exit(1)

    # Create collector
    collector = FrontierCOTraceCollector(
        model=args.model,
        output_dir=args.output_dir
    )

    # Collect traces
    collector.collect_all_traces(
        problems=args.problems,
        max_instances_per_problem=args.max_instances
    )


if __name__ == "__main__":
    main()
