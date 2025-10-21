# FrontierCO Problem Descriptions

This document contains natural language descriptions of all 8 combinatorial optimization problems in the FrontierCO benchmark suite.

---

## 1. CFLP - Capacitated Facility Location Problem

**Domain**: Logistics / Operations Research

**Description**:
The Capacitated Facility Location Problem aims to determine which facilities to open and how to allocate portions of customer demands among these facilities in order to minimize total costs. Given a set of potential facility locations, each with a fixed opening cost and capacity limit, and a set of customers with individual demands and associated assignment costs to each facility, the objective is to decide which facilities to open and how to distribute each customer's demand among these open facilities. The allocation must satisfy the constraint that the sum of portions assigned to each customer equals their total demand, and that the total demand allocated to any facility does not exceed its capacity. The optimization seeks to minimize the sum of fixed facility opening costs and the total assignment costs. However, if any solution violates these constraints (i.e., a customer's demand is not fully satisfied or a warehouse's capacity is exceeded), then an infinitely large cost is given.

---

## 2. CPMP - Capacitated P-Median Problem

**Domain**: Facility Location / Network Optimization

**Description**:
The Capacitated P-Median Problem is a facility location optimization problem where the objective is to select exactly p customers as medians (facility locations) and assign each customer to one of these medians to minimize the total cost, defined as the sum of the Euclidean distances between customers and their assigned medians. Each customer has a capacity Q_i and demand q_i. If a customer is selected as the median, the total demand of the customers assigned to it cannot exceed its capacity Q_i. A feasible solution must respect this capacity constraint for all medians. Note that, each customer should be assigned to exactly one median, including the customers which are selected as the median.

---

## 3. CVRP - Capacitated Vehicle Routing Problem

**Domain**: Transportation / Logistics

**Description**:
The Capacitated Vehicle Routing Problem (CVRP) is a classic optimization problem that extends the Traveling Salesman Problem. In the CVRP, a fleet of vehicles with limited capacity must service a set of customers with specific demands, starting and ending at a central depot. Each customer must be visited exactly once by exactly one vehicle, and the total demand of customers on a single vehicle's route cannot exceed the vehicle's capacity. The objective is to minimize the total travel distance while satisfying all customer demands and vehicle capacity constraints.

---

## 4. FJSP - Flexible Job Shop Scheduling Problem

**Domain**: Manufacturing / Production Scheduling

**Description**:
The Flexible Job Shop Scheduling Problem (FJSP) aims to assign operations of jobs to compatible machines and determine their processing sequence to minimize the makespan (total completion time). Given a set of jobs, each consisting of a sequence of operations, and a set of machines, where each operation can be processed on one or more machines with potentially different processing times, the objective is to:
1. Assign each operation to exactly one compatible machine
2. Determine the processing sequence of operations on each machine
3. Minimize the makespan (completion time of the last operation)

The problem has the following constraints:
- Each operation must be processed on exactly one machine from its set of compatible machines
- Operations of the same job must be processed in their predefined order (precedence constraints)
- Each machine can process only one operation at a time
- No preemption is allowed (once an operation starts, it must finish without interruption)
- All jobs are available at time zero

---

## 5. MDS - Minimum Dominating Set

**Domain**: Graph Theory / Network Design

**Description**:
The Minimum Dominant Set (MDS) problem is a fundamental NP-hard optimization problem in graph theory. Given an undirected graph G = (V, E), where V is a set of vertices and E is a set of edges, the goal is to find the smallest subset D ⊆ V such that every vertex in V is either in D or adjacent to at least one vertex in D.

---

## 6. MIS - Maximum Independent Set

**Domain**: Graph Theory / Combinatorial Optimization

**Description**:
The Maximum Independent Set (MIS) problem is a fundamental NP-hard optimization problem in graph theory. Given an undirected graph G = (V, E), where V is a set of vertices and E is a set of edges, the goal is to find the largest subset S ⊆ V such that no two vertices in S are adjacent (i.e., connected by an edge).

---

## 7. STP - Steiner Tree Problem

**Domain**: Network Design / Graph Optimization

**Description**:
The Steiner Tree Problem in Graphs requires finding a minimum-cost subgraph that spans a specified set of terminal vertices. Formally, given an undirected graph defined by its vertex count (n), edge count (m), a mapping of edge pairs to weights (graph_edges), and a list of terminal vertices (terminals), the objective is to select a subset of edges that connects all the terminal vertices while minimizing the sum of the edge weights. The solution must consist solely of edges present in the input graph and form a tree that satisfies connectivity among the terminals, with the total cost of the chosen edges equaling the declared cost. The evaluation metric is the aggregated weight of the selected edges, and the output should provide the declared total cost, the number of edges used, and the list of chosen edges.

---

## 8. TSP - Traveling Salesman Problem

**Domain**: Routing / Combinatorial Optimization

**Description**:
The Traveling Salesman Problem (TSP) is a classic combinatorial optimization problem where, given a set of cities with known pairwise distances, the objective is to find the shortest possible tour that visits each city exactly once and returns to the starting city. More formally, given a complete graph G = (V, E) with vertices V representing cities and edges E with weights representing distances, we seek to find a Hamiltonian cycle (a closed path visiting each vertex exactly once) of minimum total weight.

---

## Summary

These 8 problems span 5 major application domains:
- **Logistics/Transportation**: CFLP, CVRP, TSP
- **Manufacturing/Scheduling**: FJSP
- **Network Design**: MDS, MIS, STP
- **Facility Location**: CPMP
- **Graph Theory**: MDS, MIS, STP

Each problem represents a fundamental challenge in combinatorial optimization with significant real-world applications.