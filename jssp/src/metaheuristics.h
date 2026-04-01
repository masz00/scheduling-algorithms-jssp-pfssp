#ifndef METAHEURISTICS_H
#define METAHEURISTICS_H

#include "jssp_data.h"
#include "solver_logger.h"
#include <string>

struct TabuConfig
{
    double time_limit_sec = 5.0;
    int tabu_tenure = -1;
    int max_neighbors = -1;
};

struct GraspConfig
{
    double time_limit_sec = 5.0;
    int rcl_size = 5;
    std::string base_rule = "MWKR";
};

struct GaConfig
{
    double time_limit_sec = 5.0;
    int population_size = 100;
    double mutation_rate = 0.05;
    double crossover_rate = 0.8;
    double elitism_rate = 0.05;
    int tournament_size = 3;
};

JsspSolution run_tabu_search(
    const JsspInstance &instance,
    JsspSolution initial_solution,
    TabuConfig config,
    unsigned int seed,
    SolverLogger &logger);

JsspSolution run_grasp(
    const JsspInstance &instance,
    GraspConfig config,
    unsigned int seed,
    SolverLogger &logger);

JsspSolution run_genetic_algorithm(
    const JsspInstance &instance,
    JsspSolution initial_solution,
    GaConfig config,
    unsigned int seed,
    SolverLogger &logger);

#endif