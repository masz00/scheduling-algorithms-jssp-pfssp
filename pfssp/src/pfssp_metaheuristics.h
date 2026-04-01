#ifndef PFSSP_METAHEURISTICS_H
#define PFSSP_METAHEURISTICS_H

#include "pfssp_data.h"
#include "solver_logger.h"
#include <string>
#include <vector>

struct GraspConfig
{
    double time_limit_sec = 5.0;
    int rcl_size = 3;
    std::string base_heuristic = "NEH";
};

struct TabuConfig
{
    double time_limit_sec = 5.0;
    int tabu_tenure = -1;
    int max_neighbors = -1;
    int move_range = 1;
};

struct GaConfig
{
    double time_limit_sec = 5.0;
    int population_size = 100;
    double mutation_rate = 0.05;
    double crossover_rate = 0.8;
};

PfsspSolution run_grasp(const PfsspInstance &instance, const GraspConfig &config, unsigned int seed, SolverLogger &logger);
PfsspSolution run_tabu_search(const PfsspInstance &instance, const TabuConfig &config, unsigned int seed, SolverLogger &logger);
PfsspSolution run_genetic_algorithm(const PfsspInstance &instance, const GaConfig &config, unsigned int seed, SolverLogger &logger);

#endif