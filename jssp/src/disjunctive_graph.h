#ifndef DISJUNCTIVE_GRAPH_H
#define DISJUNCTIVE_GRAPH_H

#include "jssp_data.h"
#include <vector>
#include <utility>

class DisjunctiveGraph
{
public:
    DisjunctiveGraph(const JsspInstance &instance);

    void set_machine_edges(const JsspSolution &solution, const JsspInstance &instance);

    std::pair<int, std::vector<int>> calculate_makespan_and_path();

    void swap_edges_fast(int u, int v);

    JsspSolution to_solution();

    int estimate_swap_move(int u, int v) const;

    bool on_same_machine(int u, int v, const JsspInstance &inst) const;

    int get_node_id(int job, int op_index) const;
    std::pair<int, int> get_op_from_id(int node_id) const;

private:
    int n_jobs;
    int n_machines;
    int num_nodes;
    int source_id;
    int sink_id;

    std::vector<int> durations;

    std::vector<std::vector<int>> adj;
    std::vector<std::vector<int>> rev_adj;

    std::vector<int> machine_next;
    std::vector<int> machine_pred;
    std::vector<int> job_next;
    std::vector<int> job_pred;

    std::vector<int> heads;
    std::vector<int> tails;
};

#endif