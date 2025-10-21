#!/bin/bash

# Generate instances for all FrontierCO problem types
# This script creates problem instances for collecting Claude 4.5 Sonnet traces

echo "========================================="
echo "Generating FrontierCO Problem Instances"
echo "========================================="
echo

# Set the base directory
BASE_DIR="$(pwd)"
INSTANCES_DIR="$BASE_DIR/instances"

# Create instances directory if it doesn't exist
mkdir -p "$INSTANCES_DIR"

# Function to print status
print_status() {
    echo "[$1] $2"
}

# 1. CFLP - Capacitated Facility Location Problem
print_status "CFLP" "Generating instances..."
cd "$BASE_DIR/data/CFLP"
uv run python generate_training_instances.py \
    --customers 500 \
    --facilities 5 10 20 50 \
    --instances_per_config 3 \
    --output_dir "$INSTANCES_DIR/CFLP" \
    --seed 42
print_status "CFLP" "✓ Generated 12 instances"
echo

# 2. CPMP - Capacitated P-Median Problem
print_status "CPMP" "Generating instances..."
cd "$BASE_DIR/data/CPMP"
uv run python generate_training_instances.py \
    --n 500 \
    --p 5 10 20 50 \
    --instances 3 \
    --output_dir "$INSTANCES_DIR/CPMP" \
    --seed 42
print_status "CPMP" "✓ Generated instances"
echo

# 3. CVRP - Capacitated Vehicle Routing Problem
print_status "CVRP" "Generating instances..."
cd "$BASE_DIR/data/CVRP"
uv run python generate_training_instances.py \
    --sizes 20 50 100 \
    --instances 3 \
    --capacity 50 \
    --demand_low 1 \
    --demand_high 9 \
    --output "$INSTANCES_DIR/CVRP" \
    --seed 42
print_status "CVRP" "✓ Generated instances"
echo

# 4. FJSP - Flexible Job Shop Scheduling Problem
print_status "FJSP" "Generating instances..."
cd "$BASE_DIR/data/FJSP"
uv run python generate_training_instances.py \
    --n_j 20 \
    --n_m 10 \
    --op_per_job 30 \
    --n_data 5 \
    --data_suffix "mix" \
    --data_dir "$INSTANCES_DIR/FJSP" \
    --seed 42
print_status "FJSP" "✓ Generated instances"
echo

# 5. MDS - Minimum Dominating Set
print_status "MDS" "Generating instances..."
cd "$BASE_DIR/data/MDS"
# Generate small instances
uv run python generate_training_instances.py \
    --dataset_name "small" \
    --instances 3 \
    --output "$INSTANCES_DIR/MDS" \
    --seed 42
# Generate large instances
uv run python generate_training_instances.py \
    --dataset_name "large" \
    --instances 3 \
    --output "$INSTANCES_DIR/MDS" \
    --seed 43
print_status "MDS" "✓ Generated instances"
echo

# 6. MIS - Maximum Independent Set
print_status "MIS" "Generating instances..."
cd "$BASE_DIR/data/MIS"
# Generate small instances
uv run python generate_training_instances.py \
    --num_graph 3 \
    --graph_type small \
    --save_dir "$INSTANCES_DIR/MIS" \
    --seed 42
# Generate large instances
uv run python generate_training_instances.py \
    --num_graph 3 \
    --graph_type large \
    --save_dir "$INSTANCES_DIR/MIS" \
    --seed 43
print_status "MIS" "✓ Generated instances"
echo

# 7. STP - Steiner Tree Problem
print_status "STP" "Generating instances..."
cd "$BASE_DIR/data/STP"
uv run python generate_instances.py \
    --type hypercube \
    --dimensions 6 7 8 \
    --instances_per_config 2 \
    --output_dir "$INSTANCES_DIR/STP" \
    --seed 42
print_status "STP" "✓ Generated instances"
echo

# 8. TSP - Traveling Salesman Problem
print_status "TSP" "Generating instances..."
cd "$BASE_DIR/data/TSP"
uv run python generate_training_instances.py \
    --min_nodes 100 \
    --max_nodes 500 \
    --num_instances 5 \
    --output "$INSTANCES_DIR/TSP" \
    --seed 42
print_status "TSP" "✓ Generated instances"
echo

# Return to base directory
cd "$BASE_DIR"

echo "========================================="
echo "Instance Generation Complete!"
echo "========================================="
echo
echo "Instances saved in: $INSTANCES_DIR"
echo
echo "Problem Type Summary:"
echo "  - CFLP: Capacitated Facility Location Problem"
echo "  - CPMP: Capacitated P-Median Problem"
echo "  - CVRP: Capacitated Vehicle Routing Problem"
echo "  - FJSP: Flexible Job Shop Scheduling Problem"
echo "  - MDS: Minimum Dominating Set"
echo "  - MIS: Maximum Independent Set"
echo "  - STP: Steiner Tree Problem"
echo "  - TSP: Traveling Salesman Problem"
echo
echo "Next step: Run trace collection with Claude 4.5 Sonnet"