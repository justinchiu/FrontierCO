# FrontierCO Claude 4.5 Sonnet Trace Collection System

This system generates problem instances from the FrontierCO benchmark and collects solution traces using Claude 4.5 Sonnet.

## Overview

The FrontierCO benchmark includes 8 combinatorial optimization problems:
1. **CFLP** - Capacitated Facility Location Problem
2. **CPMP** - Capacitated P-Median Problem
3. **CVRP** - Capacitated Vehicle Routing Problem
4. **FJSP** - Flexible Job Shop Scheduling Problem
5. **MDS** - Minimum Dominating Set
6. **MIS** - Maximum Independent Set
7. **STP** - Steiner Tree Problem
8. **TSP** - Traveling Salesman Problem

## Setup

### 1. Install Dependencies

```bash
# Install required Python packages
uv add numpy scipy networkx anthropic
```

### 2. Set API Key

```bash
export ANTHROPIC_API_KEY='your-api-key-here'
```

## Usage

### Generate All Problem Instances

Run the consolidated bash script to generate instances for all 8 problem types:

```bash
bash generate_all_instances.sh
```

This creates instances in the `instances/` directory with appropriate parameters for each problem type.

### Collect Claude Traces

#### Test with a Single Problem (Recommended First)

```bash
# Collect traces for CFLP with just 2 instances
uv run python collect_claude_traces.py --problems CFLP --max-instances 2
```

#### Collect Traces for Specific Problems

```bash
# Collect traces for multiple specific problems
uv run python collect_claude_traces.py --problems CFLP CPMP TSP
```

#### Collect Traces for All Problems

```bash
# Collect traces for all 8 problem types
uv run python collect_claude_traces.py
```

#### Specify Different Claude Model

```bash
# Claude 4.5 Sonnet is the default, but you can specify it explicitly:
uv run python collect_claude_traces.py --model claude-sonnet-4-5-20250929
```

### Test the System

Run the test script to verify everything is set up correctly:

```bash
uv run python test_system.py
```

## Output Structure

Traces are saved in the `traces/` directory:

```
traces/
├── CFLP_instance1_trace.json      # Individual instance traces
├── CFLP_instance2_trace.json
├── CFLP_all_traces.json           # All traces for CFLP
├── CPMP_all_traces.json           # All traces for CPMP
├── ...
├── all_traces.json                # Complete collection
└── collection_summary.json        # Summary with costs and statistics
```

## Trace Format

Each trace contains:
- **problem**: Problem type (e.g., "CFLP")
- **instance**: Instance filename
- **instance_data**: The actual problem data
- **prompt**: The prompt sent to Claude
- **response**: Claude's response including:
  - Generated Python code
  - Token usage (input/output)
  - Success/error status
  - Timestamp
- **timestamp**: When the trace was collected

## Cost Estimation

The system tracks token usage and estimates costs based on current Claude pricing:
- Input tokens: $3 per million tokens
- Output tokens: $15 per million tokens

Check `traces/collection_summary.json` for total cost estimates.

## Problem Descriptions

See `PROBLEM_DESCRIPTIONS.md` for detailed natural language descriptions of each problem type.

## Scripts and Files

- **generate_all_instances.sh** - Bash script to generate all problem instances
- **collect_claude_traces.py** - Main trace collection script
- **test_system.py** - System verification script
- **extract_descriptions.py** - Extract problem descriptions
- **check_models.py** - Check available Claude models
- **PROBLEM_DESCRIPTIONS.md** - Natural language problem descriptions

## Troubleshooting

1. **No instances found**: Run `bash generate_all_instances.sh` first
2. **API key error**: Ensure `ANTHROPIC_API_KEY` is set
3. **Model not found**: Check available models with `uv run python check_models.py`
4. **Import errors**: Run `uv add anthropic numpy scipy networkx`

## Next Steps

After collecting traces, you can:
1. Analyze the generated solutions for quality
2. Compare different approaches across problems
3. Use traces for training or evaluation
4. Extract patterns from successful solutions