#!/usr/bin/env python3
"""
Collect Claude 4.5 Sonnet traces for all FrontierCO problem instances.
This script loads problem instances, queries Claude for solutions, and saves traces.
"""

import os
import sys
import json
import argparse
import asyncio
from pathlib import Path
from typing import Dict, List, Any
import importlib.util
from datetime import datetime
import logging

from anthropic import AsyncAnthropic, RateLimitError, APIError
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
)
from evaluation.yield_evaluate import run_yielding_instance_with_timeout

# Setup logging for retry
logger = logging.getLogger(__name__)


class FrontierCOTraceCollector:
    """Collect solution traces from Claude 4.5 Sonnet for FrontierCO problems."""

    PROBLEM_CONFIGS = {
        "CFLP": {"name": "Capacitated Facility Location Problem", "ext": ".txt"},
        "CPMP": {"name": "Capacitated P-Median Problem", "ext": ".txt"},
        "CVRP": {"name": "Capacitated Vehicle Routing Problem", "ext": ".vrp"},
        "FJSP": {"name": "Flexible Job Shop Scheduling", "ext": ".fjs"},
        "MDS": {"name": "Minimum Dominating Set", "ext": ".gr"},
        "MIS": {"name": "Maximum Independent Set", "ext": ".mis"},
        "STP": {"name": "Steiner Tree Problem", "ext": ".stp"},
        "TSP": {"name": "Traveling Salesman Problem", "ext": ".tsp"},
    }

    def __init__(
        self,
        model: str = "claude-sonnet-4-5-20250929",
        base_dir: str = ".",
        output_dir: str = "traces",
        max_concurrent: int = 32,
        eval_timeout: int = 30,
    ):
        """Initialize the trace collector.

        Args:
            model: Model identifier for Claude
            base_dir: Base directory of FrontierCO repo
            output_dir: Directory to save traces
            max_concurrent: Maximum number of concurrent API calls
            eval_timeout: Timeout in seconds for evaluating each solution
        """
        self.model = model
        self.base_dir = Path(base_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.max_concurrent = max_concurrent
        self.eval_timeout = eval_timeout

        # Initialize Anthropic async client
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable not set")
        self.async_client = AsyncAnthropic(api_key=api_key)

        # Track costs (needs to be thread-safe for async)
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cost = 0.0
        self._token_lock = asyncio.Lock()

    def load_problem_config(self, problem: str) -> tuple:
        """Load problem configuration and functions.

        Args:
            problem: Problem type (e.g., 'CFLP')

        Returns:
            Tuple of (description, load_data_func, solve_func)
        """
        config_path = self.base_dir / "data" / problem / "config.py"

        # Load the config module
        spec = importlib.util.spec_from_file_location(f"{problem}_config", config_path)
        config_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(config_module)

        return (config_module.DESCRIPTION, config_module.load_data, config_module.solve)

    def get_instance_files(self, problem: str) -> List[Path]:
        """Get all instance files for a problem type.

        Args:
            problem: Problem type

        Returns:
            List of instance file paths
        """
        instance_dir = self.base_dir / "instances" / problem
        if not instance_dir.exists():
            print(f"Warning: No instances found for {problem}")
            return []

        ext = self.PROBLEM_CONFIGS[problem]["ext"]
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

    def create_prompt(
        self,
        problem: str,
        description: str,
        instance_data: Dict[str, Any],
        instance_name: str = None,
    ) -> str:
        """Create the prompt for Claude.

        Args:
            problem: Problem type
            description: Problem description
            instance_data: Instance data dictionary (small example for format)
            instance_name: Name of the actual instance being solved (optional)

        Returns:
            Formatted prompt string
        """
        instance_note = (
            f"\nNote: You will be solving instance '{instance_name}', but the format is shown below.\n"
            if instance_name
            else ""
        )

        prompt = f"""You are solving an instance of the {self.PROBLEM_CONFIGS[problem]["name"]} ({problem}).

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

    @retry(
        retry=retry_if_exception_type((RateLimitError, APIError)),
        wait=wait_exponential(multiplier=1, min=4, max=60),
        stop=stop_after_attempt(5),
        before_sleep=before_sleep_log(logger, logging.WARNING),
    )
    async def query_claude(self, prompt: str) -> Dict[str, Any]:
        """Query Claude 4.5 Sonnet for a solution asynchronously with retry logic.

        Args:
            prompt: The prompt to send

        Returns:
            Dictionary with response and metadata
        """
        try:
            # Prepare API call parameters
            api_params = {
                "model": self.model,
                "max_tokens": 16000,
                "temperature": 1,
                "messages": [{"role": "user", "content": prompt}],
            }

            # Add extended thinking for models that support it (Claude 3.7+)
            # Extended thinking is available for claude-3-7-sonnet and later
            if (
                "claude-3-7" in self.model
                or "claude-4" in self.model
                or "claude-sonnet-4" in self.model
            ):
                api_params["thinking"] = {"type": "enabled", "budget_tokens": 4000}

            # Call Claude API using official async SDK
            response = await self.async_client.messages.create(**api_params)

            # Extract code and thinking from response
            # With extended thinking, response.content contains multiple blocks
            content = ""
            thinking_content = None

            for block in response.content:
                # Handle different block types
                if block.type == "text":
                    content = block.text
                elif block.type == "thinking":
                    # Thinking blocks use .thinking attribute (not .text)
                    thinking_content = block.thinking

            # Update token counts (Claude 4.5 Sonnet pricing) - thread-safe
            input_tokens = response.usage.input_tokens
            output_tokens = response.usage.output_tokens

            async with self._token_lock:
                self.total_input_tokens += input_tokens
                self.total_output_tokens += output_tokens

                # Calculate cost (Claude 4.5 Sonnet: $3/1M input, $15/1M output)
                input_cost = input_tokens * 0.003 / 1000
                output_cost = output_tokens * 0.015 / 1000
                self.total_cost += input_cost + output_cost

            result = {
                "success": True,
                "code": content,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
                "model": self.model,
                "timestamp": datetime.now().isoformat(),
            }

            # Add thinking if present
            if thinking_content:
                result["thinking"] = thinking_content

            return result

        except (RateLimitError, APIError) as e:
            # Re-raise to trigger retry
            logger.warning(f"Retryable error occurred: {type(e).__name__}: {str(e)}")
            raise
        except Exception as e:
            # Non-retryable error, return error dict
            return {
                "success": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat(),
            }

    def evaluate_solution(
        self,
        problem: str,
        instance_file: Path,
        generated_code: str,
        load_data,
        config_path: Path,
        timeout: int = 30,
    ) -> Dict[str, Any]:
        """Evaluate a generated solution on an instance using the repo's evaluation system.

        Args:
            problem: Problem type
            instance_file: Path to instance file
            generated_code: The generated solve function code
            load_data: Function to load instance data
            config_path: Path to the problem's config.py
            timeout: Timeout in seconds for solution generation

        Returns:
            Dictionary with evaluation results
        """
        try:
            # Load the actual instance data
            instance_data = load_data(str(instance_file))
            if isinstance(instance_data, list) and len(instance_data) > 0:
                instance_data = instance_data[0]

            # Extract code from markdown code blocks if present
            code = generated_code
            if "```python" in code:
                # Extract code from markdown
                parts = code.split("```python")
                if len(parts) > 1:
                    code = parts[1].split("```")[0].strip()
            elif "```" in code:
                parts = code.split("```")
                if len(parts) > 1:
                    code = parts[1].strip()

            # Use the repo's evaluation system which handles:
            # - Running in subprocess
            # - Collecting yielded solutions
            # - Timeout handling
            # - Process cleanup
            result = run_yielding_instance_with_timeout(
                instance_data, code, str(config_path), timeout
            )

            # Check if result is a score or an error message
            if isinstance(result, (int, float)):
                return {"success": True, "score": result}
            else:
                # Result is an error message
                return {"success": False, "error": str(result)}

        except Exception as e:
            return {"success": False, "error": f"Evaluation error: {str(e)}"}

    async def collect_trace(
        self,
        problem: str,
        instance_file: Path,
        description: str,
        example_data: Dict[str, Any],
        load_data,
        config_path: Path,
    ) -> Dict[str, Any]:
        """Collect a single trace for an instance asynchronously.

        Args:
            problem: Problem type
            instance_file: Path to instance file
            description: Problem description
            example_data: Small example instance data for format
            load_data: Function to load instance data
            config_path: Path to the problem's config.py

        Returns:
            Trace dictionary
        """
        print(f"  Starting {instance_file.name}...")

        # Create prompt using small example format
        prompt = self.create_prompt(
            problem, description, example_data, instance_file.name
        )

        # Query Claude asynchronously
        response = await self.query_claude(prompt)

        # Evaluate the generated solution if successful
        evaluation = None
        if response.get("success") and response.get("code"):
            print(f"  Evaluating {instance_file.name}...")
            # Run evaluation in thread pool executor to avoid blocking the event loop
            # The evaluation uses multiprocessing internally, so we need to run it in a separate thread
            loop = asyncio.get_event_loop()
            evaluation = await loop.run_in_executor(
                None,  # Use default executor
                self.evaluate_solution,
                problem,
                instance_file,
                response["code"],
                load_data,
                config_path,
                self.eval_timeout,
            )

        # Create trace record
        trace = {
            "problem": problem,
            "instance": instance_file.name,
            "example_format": example_data,  # Store the example format used
            "prompt": prompt,
            "response": response,
            "evaluation": evaluation,
            "timestamp": datetime.now().isoformat(),
        }

        # Save individual trace immediately
        trace_file = self.output_dir / f"{problem}_{instance_file.stem}_trace.json"
        with open(trace_file, "w") as f:
            json.dump(trace, f, indent=2)

        print(f"  Completed {instance_file.name}")

        return trace

    async def collect_all_traces_async(
        self, problems: List[str] = None, max_instances_per_problem: int = None
    ):
        """Collect traces for all problems and instances asynchronously.

        Args:
            problems: List of problems to process (None = all)
            max_instances_per_problem: Max instances per problem (None = all)
        """
        if problems is None:
            problems = list(self.PROBLEM_CONFIGS.keys())

        all_traces = {}

        # Create a semaphore to limit concurrent API calls
        semaphore = asyncio.Semaphore(self.max_concurrent)

        async def limited_collect_trace(
            problem, instance_file, description, example_data, load_data, config_path
        ):
            """Wrapper to limit concurrent API calls."""
            async with semaphore:
                return await self.collect_trace(
                    problem,
                    instance_file,
                    description,
                    example_data,
                    load_data,
                    config_path,
                )

        for problem in problems:
            print(f"\n{'=' * 50}")
            print(f"Processing {problem} - {self.PROBLEM_CONFIGS[problem]['name']}")
            print(f"{'=' * 50}")

            # Load problem configuration once
            description, load_data, solve_func = self.load_problem_config(problem)

            # Get config path for evaluation
            config_path = self.base_dir / "data" / problem / "config.py"

            # Get a small example for this problem type (for showing format)
            print("  Loading small example for format...")
            example_data = self.get_small_example(problem, load_data)

            # Get instance files
            instance_files = self.get_instance_files(problem)

            if not instance_files:
                print(f"  No instances found for {problem}")
                continue

            if max_instances_per_problem:
                instance_files = instance_files[:max_instances_per_problem]

            print(f"  Found {len(instance_files)} instances")
            print(
                f"  Processing all instances concurrently (max {self.max_concurrent} at a time)..."
            )

            # Collect traces for all instances concurrently
            tasks = [
                limited_collect_trace(
                    problem,
                    instance_file,
                    description,
                    example_data,
                    load_data,
                    config_path,
                )
                for instance_file in instance_files
            ]

            problem_traces = await asyncio.gather(*tasks)

            all_traces[problem] = problem_traces

            # Save problem-level traces
            problem_trace_file = self.output_dir / f"{problem}_all_traces.json"
            with open(problem_trace_file, "w") as f:
                json.dump(problem_traces, f, indent=2)

            print(f"  Saved {len(problem_traces)} traces for {problem}")

        # Save complete trace collection
        complete_trace_file = self.output_dir / "all_traces.json"
        with open(complete_trace_file, "w") as f:
            json.dump(all_traces, f, indent=2)

        # Calculate evaluation statistics
        total_instances = sum(len(traces) for traces in all_traces.values())
        successful_generations = 0
        successful_evaluations = 0
        failed_evaluations = 0

        for problem, traces in all_traces.items():
            for trace in traces:
                if trace.get("response", {}).get("success"):
                    successful_generations += 1
                if trace.get("evaluation"):
                    if trace["evaluation"].get("success"):
                        successful_evaluations += 1
                    else:
                        failed_evaluations += 1

        # Save summary
        summary = {
            "timestamp": datetime.now().isoformat(),
            "model": self.model,
            "problems_processed": list(all_traces.keys()),
            "total_instances": total_instances,
            "successful_generations": successful_generations,
            "successful_evaluations": successful_evaluations,
            "failed_evaluations": failed_evaluations,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_tokens": self.total_input_tokens + self.total_output_tokens,
            "estimated_cost_usd": round(self.total_cost, 4),
            "traces_by_problem": {p: len(traces) for p, traces in all_traces.items()},
        }

        summary_file = self.output_dir / "collection_summary.json"
        with open(summary_file, "w") as f:
            json.dump(summary, f, indent=2)

        print(f"\n{'=' * 50}")
        print("COLLECTION COMPLETE")
        print(f"{'=' * 50}")
        print(f"Total instances processed: {summary['total_instances']}")
        print(
            f"Successful code generations: {successful_generations}/{total_instances}"
        )
        print(f"Successful evaluations: {successful_evaluations}/{total_instances}")
        print(f"Failed evaluations: {failed_evaluations}/{total_instances}")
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
        "--problems",
        nargs="+",
        choices=["CFLP", "CPMP", "CVRP", "FJSP", "MDS", "MIS", "STP", "TSP"],
        help="Problems to process (default: all)",
    )
    parser.add_argument(
        "--max-instances", type=int, help="Maximum instances per problem (default: all)"
    )
    parser.add_argument(
        "--model",
        default="claude-sonnet-4-5-20250929",
        help="Claude model to use (default: Claude 4.5 Sonnet)",
    )
    parser.add_argument(
        "--output-dir", default="traces", help="Output directory for traces"
    )
    parser.add_argument(
        "--max-concurrent",
        type=int,
        default=32,
        help="Maximum number of concurrent API calls (default: 32)",
    )
    parser.add_argument(
        "--eval-timeout",
        type=int,
        default=30,
        help="Timeout in seconds for evaluating each solution (default: 30)",
    )

    args = parser.parse_args()

    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    # Check for API key
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Error: ANTHROPIC_API_KEY environment variable not set")
        print("Please set: export ANTHROPIC_API_KEY='your-api-key'")
        sys.exit(1)

    # Create collector
    collector = FrontierCOTraceCollector(
        model=args.model,
        output_dir=args.output_dir,
        max_concurrent=args.max_concurrent,
        eval_timeout=args.eval_timeout,
    )

    # Collect traces asynchronously
    asyncio.run(
        collector.collect_all_traces_async(
            problems=args.problems, max_instances_per_problem=args.max_instances
        )
    )


if __name__ == "__main__":
    main()
