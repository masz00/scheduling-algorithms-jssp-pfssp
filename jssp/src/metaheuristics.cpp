#include "metaheuristics.h"
#include "jssp_simulator.h"
#include "disjunctive_graph.h"
#include "selection_strategy.h"
#include "dispatch_rules.h"
#include <vector>
#include <algorithm>
#include <iostream>
#include <chrono>
#include <random>
#include <limits>
#include <deque>
#include <cmath>
#include <numeric>
#include <set>

// helper struct for ga
struct Individual
{
    std::vector<int> chromosome;
    int makespan;
    bool operator<(const Individual &other) const { return makespan < other.makespan; }
};

// converting permutation to full solution with start times
JsspSolution permutation_to_solution(const JsspInstance &instance, const std::vector<int> &permutation)
{
    JsspSolution solution;
    solution.all_start_times.resize(instance.n_jobs, std::vector<int>(instance.n_machines));
    std::vector<int> job_next_op_idx(instance.n_jobs, 0);
    std::vector<int> job_avail_time(instance.n_jobs, 0);
    std::vector<int> machine_avail_time(instance.n_machines, 0);
    int cmax = 0;

    for (int job_id : permutation)
    {
        int op_idx = job_next_op_idx[job_id];
        const auto &op_data = instance.jobs_data[job_id][op_idx];
        int machine_id = op_data.machine_id;
        int duration = op_data.duration;

        // earliest start time
        int start_time = std::max(job_avail_time[job_id], machine_avail_time[machine_id]);
        int end_time = start_time + duration;

        solution.all_start_times[job_id][op_idx] = start_time;
        job_avail_time[job_id] = end_time;
        machine_avail_time[machine_id] = end_time;
        job_next_op_idx[job_id]++;

        if (end_time > cmax)
            cmax = end_time;
    }
    solution.makespan = cmax;
    return solution;
}

// quicker
int evaluate_permutation(const JsspInstance &instance, const std::vector<int> &permutation)
{
    std::vector<int> job_next_op_idx(instance.n_jobs, 0);
    std::vector<int> job_avail_time(instance.n_jobs, 0);
    std::vector<int> machine_avail_time(instance.n_machines, 0);
    int cmax = 0;
    for (int job_id : permutation)
    {
        int op_idx = job_next_op_idx[job_id];
        const auto &op_data = instance.jobs_data[job_id][op_idx];
        int machine_id = op_data.machine_id;
        // logic same as above just simpler
        int start_time = std::max(job_avail_time[job_id], machine_avail_time[machine_id]);
        int end_time = start_time + op_data.duration;

        job_avail_time[job_id] = end_time;
        machine_avail_time[machine_id] = end_time;
        job_next_op_idx[job_id]++;
        if (end_time > cmax)
            cmax = end_time;
    }
    return cmax;
}

// reverse of above
std::vector<int> solution_to_permutation(const JsspInstance &instance, const JsspSolution &sol)
{
    struct Op
    {
        int job;
        int start_time;
    };
    std::vector<Op> ops;
    ops.reserve(instance.n_jobs * instance.n_machines);

    for (int j = 0; j < instance.n_jobs; ++j)
        for (int m = 0; m < instance.n_machines; ++m)
            ops.push_back({j, sol.all_start_times[j][m]});

    // sort based on start times
    std::sort(ops.begin(), ops.end(), [](const Op &a, const Op &b)
              {
        if (a.start_time != b.start_time) return a.start_time < b.start_time;
        return a.job < b.job; });

    std::vector<int> perm;
    perm.reserve(ops.size());
    for (const auto &op : ops)
        perm.push_back(op.job);
    return perm;
}

// main tabu search loop
JsspSolution run_tabu_search(const JsspInstance &instance, JsspSolution initial_solution, TabuConfig config, unsigned int seed, SolverLogger &logger)
{
    JsspSolution global_best_solution = initial_solution;
    int global_best_cmax = initial_solution.makespan;
    logger.log_best(global_best_cmax);

    std::mt19937 rng(seed);

    // elite solutions for backtracking
    std::vector<JsspSolution> elite_solutions;
    elite_solutions.push_back(initial_solution);

    // tabu length
    int tabu_tenure = (config.tabu_tenure > 0) ? config.tabu_tenure : (8 + (instance.n_jobs / 10));
    int max_no_improve = 3000;

    while (!logger.is_time_out())
    {

        JsspSolution current_solution;
        if (!elite_solutions.empty())
        {
            // taking last elite
            current_solution = elite_solutions.back();
            elite_solutions.pop_back();

            // kick
            DisjunctiveGraph g(instance);
            g.set_machine_edges(current_solution, instance);
            auto [cmax, cp] = g.calculate_makespan_and_path();
            
            if (!cp.empty()) {
                 std::uniform_int_distribution<size_t> dist(0, cp.size() - 2);
                 int k = dist(rng);
                 // try specific swaps on critical path
                 for(int tries=0; tries<10; ++tries) {
                     int u = cp[k];
                     int v = cp[k+1];
                     if(g.on_same_machine(u, v, instance)) {
                         g.swap_edges_fast(u, v);
                         current_solution = g.to_solution();
                         break;
                     }
                     k = dist(rng);
                 }
            }
        }
        else
        {
            //random restart if elite empty
            std::vector<int> random_perm;
            random_perm.reserve(instance.n_jobs * instance.n_machines);
            for (int j = 0; j < instance.n_jobs; ++j)
                for (int m = 0; m < instance.n_machines; ++m)
                    random_perm.push_back(j);
            std::shuffle(random_perm.begin(), random_perm.end(), rng);
            current_solution = permutation_to_solution(instance, random_perm);
        }

        DisjunctiveGraph graph(instance);
        graph.set_machine_edges(current_solution, instance);
        auto [current_cmax, critical_path] = graph.calculate_makespan_and_path();

        // struct for tabu list
        struct TabuEntry { int u, v, expire_iter; };
        std::deque<TabuEntry> tabu_list;
        
        int iteration = 0;
        int no_improve_iter = 0;
        int trajectory_best_cmax = current_cmax;

        while (no_improve_iter < max_no_improve && !logger.is_time_out())
        {
            iteration++;
            int best_neighbor_cmax = std::numeric_limits<int>::max();
            int best_u = -1;
            int best_v = -1;

            // neighbor generation on critical path
            std::vector<int> neighbor_indices(critical_path.size() - 1);
            std::iota(neighbor_indices.begin(), neighbor_indices.end(), 0);

            // if too many neighbors, sample random ones
            if (config.max_neighbors > 0 && (size_t)config.max_neighbors < neighbor_indices.size())
            {
                std::shuffle(neighbor_indices.begin(), neighbor_indices.end(), rng);
                neighbor_indices.resize(config.max_neighbors);
            }

            for (int i : neighbor_indices)
            {
                if (i % 50 == 0 && logger.is_time_out()) break;

                int u = critical_path[i];
                int v = critical_path[i + 1];
                // must be on same machine to swap
                if (!graph.on_same_machine(u, v, instance)) continue;

                // block property check
                int pred_u = (i > 0) ? critical_path[i - 1] : -1;
                int succ_v = (i + 2 < critical_path.size()) ? critical_path[i + 2] : -1;
                
                bool u_is_internal = (pred_u != -1 && graph.on_same_machine(pred_u, u, instance));
                bool v_is_internal = (succ_v != -1 && graph.on_same_machine(v, succ_v, instance));
                if (u_is_internal && v_is_internal) continue;

                // fast estimation
                int predicted = graph.estimate_swap_move(u, v);
                
                // check tabu status
                bool is_tabu = false;
                for (const auto &entry : tabu_list) {
                    if (entry.u == v && entry.v == u && entry.expire_iter > iteration) {
                        is_tabu = true;
                        break;
                    }
                }
                
                // aspiration criteria
                if (is_tabu && predicted < global_best_cmax) is_tabu = false;

                if (is_tabu) continue;

                if (predicted < best_neighbor_cmax) {
                    best_neighbor_cmax = predicted;
                    best_u = u;
                    best_v = v;
                }
            }

            if (logger.is_time_out()) break;

            if (best_u != -1)
            {
                // update tabu list
                if (tabu_list.size() > (size_t)tabu_tenure) tabu_list.pop_front();
                tabu_list.push_back({best_u, best_v, iteration + tabu_tenure});

                // apply move
                graph.swap_edges_fast(best_u, best_v);
                auto [real_cmax, real_path] = graph.calculate_makespan_and_path();

                if (real_cmax != std::numeric_limits<int>::max())
                {
                    critical_path = real_path;
                    current_cmax = real_cmax;

                    if (real_cmax < global_best_cmax)
                    {
                        global_best_cmax = real_cmax;
                        global_best_solution = graph.to_solution();
                        logger.log_best(global_best_cmax);
                        elite_solutions.push_back(global_best_solution);
                        no_improve_iter = 0; 
                    }
                    else if (real_cmax < trajectory_best_cmax)
                    {
                        trajectory_best_cmax = real_cmax;

                         elite_solutions.push_back(graph.to_solution());
                        no_improve_iter = 0;
                    }
                    else
                    {
                        no_improve_iter++;
                    }
                }
                else
                {
                    // cycle; revert
                    graph.swap_edges_fast(best_v, best_u);
                    graph.calculate_makespan_and_path();
                }
            }
            else
            {
                break;
            }
        }
    }

    return global_best_solution;
}

JsspSolution run_grasp(const JsspInstance &instance, GraspConfig config, unsigned int seed, SolverLogger &logger)
{
    std::mt19937 rng(seed);
    std::string strategy_name = "GRASP_" + config.base_rule + "_" + std::to_string(config.rcl_size);
    auto strategy = create_strategy(strategy_name, rng);

    JsspSolution best_solution;
    best_solution.makespan = std::numeric_limits<int>::max();

    while (!logger.is_time_out())
    {
        JsspSolution current_solution = run_simulation(instance, *strategy);
        if (current_solution.makespan < best_solution.makespan)
        {
            best_solution = current_solution;
            logger.log_best(best_solution.makespan);
        }
    }
    // safety check if grasp failed; should not happen
    if (best_solution.makespan == std::numeric_limits<int>::max()) 
    {
        auto fallback = create_strategy("MWKR", rng);
        return run_simulation(instance, *fallback);
    }
    return best_solution;
}

// ipox crossover for ga
void crossover_ipox(const Individual &p1, const Individual &p2, Individual &child1, Individual &child2, int n_jobs, std::mt19937 &rng)
{
    std::vector<int> jobs_indices(n_jobs);
    std::iota(jobs_indices.begin(), jobs_indices.end(), 0);
    std::shuffle(jobs_indices.begin(), jobs_indices.end(), rng);

    std::uniform_int_distribution<int> dist(1, n_jobs - 1);
    int split_point = dist(rng);

    std::vector<bool> in_set_j1(n_jobs, false);
    for (int i = 0; i < split_point; ++i)
        in_set_j1[jobs_indices[i]] = true;

    child1.chromosome.resize(p1.chromosome.size());
    child2.chromosome.resize(p1.chromosome.size());

    int p2_idx = 0;
    for (size_t i = 0; i < p1.chromosome.size(); ++i)
    {
        int job = p1.chromosome[i];
        if (in_set_j1[job])
        {
            child1.chromosome[i] = job;
        }
        else
        {
            // fill from p2 preserving order
            while (in_set_j1[p2.chromosome[p2_idx]])
                p2_idx++;
            child1.chromosome[i] = p2.chromosome[p2_idx];
            p2_idx++;
        }
    }

    int p1_idx = 0;
    for (size_t i = 0; i < p2.chromosome.size(); ++i)
    {
        int job = p2.chromosome[i];
        if (in_set_j1[job])
        {
            child2.chromosome[i] = job;
        }
        else
        {
            // fill from p1
            while (in_set_j1[p1.chromosome[p1_idx]])
                p1_idx++;
            child2.chromosome[i] = p1.chromosome[p1_idx];
            p1_idx++;
        }
    }
}

void mutate_swap(Individual &ind, std::mt19937 &rng)
{
    std::uniform_int_distribution<size_t> dist(0, ind.chromosome.size() - 1);
    size_t idx1 = dist(rng);
    size_t idx2 = dist(rng);
    if (idx1 != idx2)
        std::swap(ind.chromosome[idx1], ind.chromosome[idx2]);
}

// memetic local search on critical path
void improve_individual_critical(Individual &ind, const JsspInstance &instance, SolverLogger &logger)
{
    if (logger.is_time_out())
        return;

    int max_steps = 50;
    int steps = 0;
    bool improved = true;

    while (improved && steps < max_steps)
    {
        if (logger.is_time_out())
            break;
        improved = false;
        steps++;

        JsspSolution sol = permutation_to_solution(instance, ind.chromosome);
        DisjunctiveGraph graph(instance);
        graph.set_machine_edges(sol, instance);
        auto [cmax, critical_path] = graph.calculate_makespan_and_path();
        ind.makespan = cmax;

        if (critical_path.empty())
            break;

        for (size_t i = 0; i < critical_path.size() - 1; ++i)
        {
            if (i % 20 == 0 && logger.is_time_out())
                return;

            int u = critical_path[i];
            int v = critical_path[i + 1];

            if (!graph.on_same_machine(u, v, instance))
                continue;

            auto op_u = graph.get_op_from_id(u);
            auto op_v = graph.get_op_from_id(v);
            int job_u = op_u.first;
            int job_v = op_v.first;

            int pos_u = -1, pos_v = -1;
            // find pos in chromosome
            for (size_t k = 0; k < ind.chromosome.size(); ++k)
            {
                if (ind.chromosome[k] == job_u && pos_u == -1)
                    pos_u = k;
                if (ind.chromosome[k] == job_v && pos_v == -1)
                    pos_v = k;
            }

            if (pos_u != -1 && pos_v != -1)
            {
                // try swap
                std::swap(ind.chromosome[pos_u], ind.chromosome[pos_v]);
                int new_cmax = evaluate_permutation(instance, ind.chromosome);

                if (new_cmax < ind.makespan)
                {
                    ind.makespan = new_cmax;
                    improved = true;
                    break;
                }
                else
                {
                    // revert
                    std::swap(ind.chromosome[pos_u], ind.chromosome[pos_v]);
                }
            }
        }
    }
}

// main ga loop
JsspSolution run_genetic_algorithm(const JsspInstance &instance, JsspSolution initial_solution, GaConfig config, unsigned int seed, SolverLogger &logger)
{
    std::mt19937 rng(seed);
    std::vector<Individual> population;
    population.reserve(config.population_size);

    // seeding with mwkr solution  
    //TODO make it not mwkr but parse from argv
    std::vector<int> mwkr_perm = solution_to_permutation(instance, initial_solution);
    Individual mwkr_ind;
    mwkr_ind.chromosome = mwkr_perm;
    mwkr_ind.makespan = evaluate_permutation(instance, mwkr_perm);
    population.push_back(mwkr_ind);

    logger.log_best(mwkr_ind.makespan);

    std::vector<int> base_perm = mwkr_perm;


    // fill population with randoms
    for (int i = 1; i < config.population_size; ++i)
    {
        if (logger.is_time_out())
        {
            // if timeout just fill copies
            while (population.size() < (size_t)config.population_size)
                population.push_back(population.back());
            break;
        }

        Individual ind;
        ind.chromosome = base_perm;
        std::shuffle(ind.chromosome.begin(), ind.chromosome.end(), rng);
        ind.makespan = evaluate_permutation(instance, ind.chromosome);

        // initial improvement
        improve_individual_critical(ind, instance, logger);

        population.push_back(ind);
    }

    std::sort(population.begin(), population.end());
    Individual best_global = population[0];
    logger.log_best(best_global.makespan);

    std::uniform_real_distribution<double> dist_real(0.0, 1.0);
    std::uniform_int_distribution<int> dist_pop(0, config.population_size - 1);

    while (!logger.is_time_out())
    {
        std::vector<Individual> new_population;
        new_population.reserve(config.population_size);

        // elitism
        int elites = std::max(1, (int)(config.population_size * config.elitism_rate));
        for (int i = 0; i < elites; ++i)
            new_population.push_back(population[i]);

        while (new_population.size() < (size_t)config.population_size)
        {
            if (logger.is_time_out())
                break;

            // tournament selection helper
            auto tournament = [&](int k) -> const Individual& {
                int best_idx = dist_pop(rng);
                for(int j=1; j<k; ++j) {
                    int idx = dist_pop(rng);
                    if(population[idx] < population[best_idx])
                        best_idx = idx;
                }
                return population[best_idx];
            };

            const Individual &parent1 = tournament(config.tournament_size);
            const Individual &parent2 = tournament(config.tournament_size);

            Individual child1, child2;

            if (dist_real(rng) < config.crossover_rate)
                crossover_ipox(parent1, parent2, child1, child2, instance.n_jobs, rng);
            else
            {
                child1 = parent1;
                child2 = parent2;
            }

            if (dist_real(rng) < config.mutation_rate)
                mutate_swap(child1, rng);
            if (dist_real(rng) < config.mutation_rate)
                mutate_swap(child2, rng);

            // evaluate
            child1.makespan = evaluate_permutation(instance, child1.chromosome);
            child2.makespan = evaluate_permutation(instance, child2.chromosome);

            // local improvement
            //TODO make it more configurable
            improve_individual_critical(child1, instance, logger);
            improve_individual_critical(child2, instance, logger);

            new_population.push_back(child1);
            if (new_population.size() < (size_t)config.population_size)
                new_population.push_back(child2);
        }

        if (new_population.size() < (size_t)config.population_size)
        {
            while (new_population.size() < (size_t)config.population_size)
                new_population.push_back(population[0]); // safety fill ?
        }

        population = new_population;
        std::sort(population.begin(), population.end());

        if (population[0].makespan < best_global.makespan)
        {
            best_global = population[0];
            logger.log_best(best_global.makespan);
        }
    }

    return permutation_to_solution(instance, best_global.chromosome);
}