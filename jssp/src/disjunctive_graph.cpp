#include "disjunctive_graph.h"
#include <algorithm>
#include <queue>
#include <limits>
#include <iostream>
#include <stdexcept>
#include <vector>

// constructor, builds the basic graph structure
// node 0 = source, last = sink
DisjunctiveGraph::DisjunctiveGraph(const JsspInstance &instance)
    : n_jobs(instance.n_jobs), n_machines(instance.n_machines)
{
    // total size = jobs*machines + 2 dummy nodes
    num_nodes = (n_jobs * n_machines) + 2;
    source_id = 0;
    sink_id = num_nodes - 1;

    // resize everything
    durations.resize(num_nodes, 0);
    adj.resize(num_nodes);
    rev_adj.resize(num_nodes);

    // markers for list of ops
    machine_next.assign(num_nodes, -1);
    machine_pred.assign(num_nodes, -1);
    
    job_next.assign(num_nodes, -1);
    job_pred.assign(num_nodes, -1);

    // arrays for longest paths
    heads.resize(num_nodes, 0); 
    tails.resize(num_nodes, 0); 

    // filling valid edges (fixed order in job)
    for (int j = 0; j < n_jobs; ++j)
    {
        for (int i = 0; i < n_machines; ++i)
        {
            int u = get_node_id(j, i);
            durations[u] = instance.jobs_data[j][i].duration;

            // if first op, connect from source
            if (i == 0)
            {
                adj[source_id].push_back(u);
                rev_adj[u].push_back(source_id);
            }
            else
            {
                // connect from prev op
                int prev = get_node_id(j, i - 1);
                adj[prev].push_back(u);
                rev_adj[u].push_back(prev);
                
                job_next[prev] = u;
                job_pred[u] = prev;
            }

            // if last op, connect to sink
            if (i == n_machines - 1)
            {
                adj[u].push_back(sink_id);
                rev_adj[sink_id].push_back(u);
            }
        }
    }
}

// helper to get id from job and op index
int DisjunctiveGraph::get_node_id(int job, int op_index) const
{
    return 1 + job * n_machines + op_index;
}

// helper to get back job info from node
std::pair<int, int> DisjunctiveGraph::get_op_from_id(int node_id) const
{
    if (node_id <= 0 || node_id >= num_nodes - 1)
        return {-1, -1};
    
    int adjusted = node_id - 1;
    return {adjusted / n_machines, adjusted % n_machines};
}

// set edges based on current machine schedule
void DisjunctiveGraph::set_machine_edges(const JsspSolution &solution, const JsspInstance &instance)
{
    // grouping ops by machine
    std::vector<std::vector<std::pair<int, int>>> machine_ops(n_machines);
    for (int j = 0; j < n_jobs; ++j)
    {
        for (int i = 0; i < n_machines; ++i)
        {
            int m_id = instance.jobs_data[j][i].machine_id;
            int start_t = solution.all_start_times[j][i];
            machine_ops[m_id].push_back({start_t, get_node_id(j, i)});
        }
    }

    // linking them
    for (int m = 0; m < n_machines; ++m)
    {
        // sort by start time
        std::sort(machine_ops[m].begin(), machine_ops[m].end());

        for (size_t k = 0; k < machine_ops[m].size() - 1; ++k)
        {
            int u = machine_ops[m][k].second;
            int v = machine_ops[m][k + 1].second;

            // u is before v
            adj[u].push_back(v);
            rev_adj[v].push_back(u);

            machine_next[u] = v;
            machine_pred[v] = u;
        }
    }
}

// calculate longest path (makespan) using kahn algorithm
std::pair<int, std::vector<int>> DisjunctiveGraph::calculate_makespan_and_path()
{
    // count in degrees
    std::vector<int> in_degree(num_nodes, 0);
    for (int u = 0; u < num_nodes; ++u)
    {
        for (int v : adj[u])
        {
            in_degree[v]++;
        }
    }

    // queue for topo sort
    std::queue<int> q;
    q.push(source_id);
    
    // push other 0 degree nodes
    for (int i = 1; i < num_nodes; ++i)
    {
        if (in_degree[i] == 0) q.push(i);
    }

    std::vector<int> topo_order;
    topo_order.reserve(num_nodes);

    // reset heads (longest path from source)
    std::fill(heads.begin(), heads.end(), 0);

    while (!q.empty())
    {
        int u = q.front();
        q.pop();
        topo_order.push_back(u);

        int completion_u = heads[u] + durations[u];

        for (int v : adj[u])
        {
            // update head if longer path found
            if (completion_u > heads[v])
            {
                heads[v] = completion_u;
            }
            
            in_degree[v]--;
            if (in_degree[v] == 0)
            {
                q.push(v);
            }
        }
    }

    // cycle verification
    if (topo_order.size() < (size_t)num_nodes)
    {
        // infinite cost if cycle detected
        return {std::numeric_limits<int>::max(), {}};
    }

    int cmax = heads[sink_id];

    // reverse for tails (longest path to sink)
    std::fill(tails.begin(), tails.end(), 0);
    
    for (int i = num_nodes - 1; i >= 0; --i)
    {
        int u = topo_order[i];
        if (u == sink_id) continue;

        for (int v : adj[u])
        {
            // calculate potential tail
            int path_via_v = durations[v] + tails[v];
            if (path_via_v > tails[u])
            {
                tails[u] = path_via_v;
            }
        }
    }

    // reconstruction of critical path
    // basically checking if heads[u] + dur + tails[v] matches cmax
    
    std::vector<int> path;
    int curr = source_id;
    while (curr != sink_id)
    {
        path.push_back(curr);
        int best_next = -1;
        
        for (int v : adj[curr])
        {
            // critical condition check
            if (heads[curr] + durations[curr] + durations[v] + tails[v] == cmax)
            {
                best_next = v;
                break; 
            }
        }
        
        if (best_next != -1)
        {
            curr = best_next;
        }
        else
        {
            break; 
        }
    }
    path.push_back(sink_id);

    std::vector<int> real_path;
    real_path.reserve(path.size());
    for (int u : path)
    {
        if (u != source_id && u != sink_id)
        {
            real_path.push_back(u);
        }
    }

    return {cmax, real_path};
}

// function to swap two nodes u,v
// assumes u is before v
void DisjunctiveGraph::swap_edges_fast(int u, int v)
{
    int pred = machine_pred[u]; 
    int succ = machine_next[v]; 

    // remove u->v
    auto &u_neighbors = adj[u];
    u_neighbors.erase(std::remove(u_neighbors.begin(), u_neighbors.end(), v), u_neighbors.end());

    auto &v_rev = rev_adj[v];
    v_rev.erase(std::remove(v_rev.begin(), v_rev.end(), u), v_rev.end());

    // add v->u
    adj[v].push_back(u);
    rev_adj[u].push_back(v);

    // fix predecessors
    if (pred != -1)
    {
        auto &p_adj = adj[pred];
        p_adj.erase(std::remove(p_adj.begin(), p_adj.end(), u), p_adj.end());

        auto &u_rev_list = rev_adj[u];
        u_rev_list.erase(std::remove(u_rev_list.begin(), u_rev_list.end(), pred), u_rev_list.end());

        adj[pred].push_back(v);
        rev_adj[v].push_back(pred);
    }

    // fix successors
    if (succ != -1)
    {
        auto &v_adj = adj[v];
        v_adj.erase(std::remove(v_adj.begin(), v_adj.end(), succ), v_adj.end());

        auto &s_rev_list = rev_adj[succ];
        s_rev_list.erase(std::remove(s_rev_list.begin(), s_rev_list.end(), v), s_rev_list.end());

        adj[u].push_back(succ);
        rev_adj[succ].push_back(u);
    }

    // update pointers
    if (pred != -1) machine_next[pred] = v;
    if (succ != -1) machine_pred[succ] = u;

    machine_pred[v] = pred;
    machine_next[v] = u;

    machine_pred[u] = v;
    machine_next[u] = succ;
}

bool DisjunctiveGraph::on_same_machine(int u, int v, const JsspInstance &inst) const
{
    if (u <= 0 || v <= 0 || u >= num_nodes - 1 || v >= num_nodes - 1) return false;
    
    auto op_u = get_op_from_id(u);
    auto op_v = get_op_from_id(v);
    
    if (op_u.first == -1 || op_v.first == -1) return false;
    
    return inst.jobs_data[op_u.first][op_u.second].machine_id ==
           inst.jobs_data[op_v.first][op_v.second].machine_id;
}

// nowicki estimation what happens if we swap u and v
// this allows O(1) verify
int DisjunctiveGraph::estimate_swap_move(int u, int v) const
{
    // props of U
    int p_u = durations[u];
    int pm_u = machine_pred[u]; 
    int pj_u = job_pred[u];     
    int sj_u = job_next[u];     

    // props of V
    int p_v = durations[v];
    int sm_v = machine_next[v]; 
    int pj_v = job_pred[v];     
    int sj_v = job_next[v];     

    // new head V
    int head_pm_u = (pm_u != -1) ? (heads[pm_u] + durations[pm_u]) : 0;
    int head_pj_v = (pj_v != -1) ? (heads[pj_v] + durations[pj_v]) : 0;
    int r_v_prime = std::max(head_pm_u, head_pj_v);

    int c_v_prime = r_v_prime + p_v; 

    // new head U
    int head_pj_u = (pj_u != -1) ? (heads[pj_u] + durations[pj_u]) : 0;
    int r_u_prime = std::max(c_v_prime, head_pj_u); 

    int c_u_prime = r_u_prime + p_u;

    // new tail U
    int tail_sm_v = (sm_v != -1) ? tails[sm_v] : 0;
    int tail_sj_u = (sj_u != -1) ? tails[sj_u] : 0;
    int q_u_prime = std::max(tail_sm_v, tail_sj_u);

    // new tail V
    int tail_sj_v = (sj_v != -1) ? tails[sj_v] : 0;
    int q_v_prime = std::max(q_u_prime + p_u, tail_sj_v);

    // max cost path
    return std::max(r_v_prime + p_v + q_v_prime, r_u_prime + p_u + q_u_prime);
}

JsspSolution DisjunctiveGraph::to_solution()
{
    JsspSolution sol;
    sol.makespan = heads[sink_id];
    sol.all_start_times.resize(n_jobs, std::vector<int>(n_machines));
    
    for (int j = 0; j < n_jobs; ++j)
    {
        for (int i = 0; i < n_machines; ++i)
        {
            int u = get_node_id(j, i);
            sol.all_start_times[j][i] = heads[u];
        }
    }
    return sol;
}
