#include <iostream>
#include <string>
#include <vector>
#include <random>
#include <memory>
#include <limits>
#include <chrono>
#include <iomanip>
#include "jssp_io.h"
#include "jssp_simulator.h"
#include "jssp_data.h"
#include "selection_strategy.h"
#include "dispatch_rules.h"
#include "metaheuristics.h"
#include "solver_logger.h"

// parser for tabu search config from string like TABU_T10_N50
TabuConfig parse_tabu_config(const std::string &name, double time_limit)
{
    TabuConfig config;
    config.time_limit_sec = time_limit;
    config.tabu_tenure = -1;
    config.max_neighbors = -1;

    if (name.find("TABU_") == 0)
    {
        std::string params = name.substr(5);
        size_t t_pos = params.find("T");
        if (t_pos != std::string::npos)
        {
            size_t end = params.find_first_of("N", t_pos + 1);
            try
            {
                config.tabu_tenure = std::stoi(params.substr(t_pos + 1, end - t_pos - 1));
            }
            catch (...)
            {
            }
        }
        size_t n_pos = params.find("N");
        if (n_pos != std::string::npos)
        {
            try
            {
                config.max_neighbors = std::stoi(params.substr(n_pos + 1));
            }
            catch (...)
            {
            }
        }
    }
    return config;
}

// parsing grasp config
GraspConfig parse_grasp_config(const std::string &name, double time_limit)
{
    GraspConfig config;
    config.time_limit_sec = time_limit;
    config.base_rule = "MWKR";
    config.rcl_size = 3;

    if (name.rfind("GRASP_", 0) == 0)
    {
        std::string params = name.substr(6);
        size_t last_underscore = params.rfind('_');
        if (last_underscore != std::string::npos)
        {
            config.base_rule = params.substr(0, last_underscore);
            try
            {
                config.rcl_size = std::stoi(params.substr(last_underscore + 1));
            }
            catch (...)
            {
            }
        }
    }
    return config;
}

// parsing ga config
GaConfig parse_ga_config(const std::string &name, double time_limit)
{
    GaConfig config;
    config.time_limit_sec = time_limit;
    config.population_size = 100;
    config.mutation_rate = 0.05;
    config.crossover_rate = 0.8;
    config.elitism_rate = 0.05;
    config.tournament_size = 3;

    if (name.find("GA") == 0)
    {
        // Parse Population (P)
        size_t pos = name.find("P");
        if (pos != std::string::npos)
        {
            size_t end = name.find_first_of("MCTE", pos + 1); // look for next param char
            try { config.population_size = std::stoi(name.substr(pos + 1, end - pos - 1)); } catch (...) {}
        }
        // Parse Mutation (M)
        pos = name.find("M");
        if (pos != std::string::npos)
        {
            size_t end = name.find_first_of("PCTE", pos + 1);
            try { config.mutation_rate = std::stod(name.substr(pos + 1, end - pos - 1)); } catch (...) {}
        }
        // Parse Crossover (C)
        pos = name.find("C");
        if (pos != std::string::npos)
        {
            size_t end = name.find_first_of("PMTE", pos + 1);
            try { config.crossover_rate = std::stod(name.substr(pos + 1, end - pos - 1)); } catch (...) {}
        }
        // Parse Elitism (E)
        pos = name.find("E");
        if (pos != std::string::npos)
        {
            size_t end = name.find_first_of("PMTC", pos + 1);
            try { config.elitism_rate = std::stod(name.substr(pos + 1, end - pos - 1)); } catch (...) {}
        }
        // Parse Tournament (T)
        pos = name.find("T");
        if (pos != std::string::npos)
        {
            size_t end = name.find_first_of("PMCE", pos + 1);
            try { config.tournament_size = std::stoi(name.substr(pos + 1, end - pos - 1)); } catch (...) {}
        }
    }
    return config;
}

int main(int argc, char *argv[])
{
    if (argc < 4)
        return 1;

    std::string instance_file = argv[1];
    std::string solution_file = argv[2];
    std::string rule_name = argv[3];

    double time_limit = 5.0;
    if (argc > 4)
        try
        {
            time_limit = std::stod(argv[4]);
        }
        catch (...)
        {
        }

    unsigned int seed = 1;
    if (argc > 5)
        try
        {
            seed = std::stoul(argv[5]);
        }
        catch (...)
        {
        }

    std::string log_file = solution_file;
    if (log_file.find("_sol.txt") != std::string::npos)
    {
        log_file.replace(log_file.find("_sol.txt"), 8, ".log");
    }
    else
    {
        log_file += ".log";
    }

    std::mt19937 rng(seed);

    JsspInstance instance;
    try
    {
        instance = load_jssp_instance(instance_file);
    }
    catch (const std::exception &e)
    {
        std::cerr << "Error loading instance: " << e.what() << std::endl;
        return 1;
    }
    SolverLogger logger(time_limit);

    JsspSolution final_solution;

    // run algorithm based on name
    if (rule_name.find("TABU") != std::string::npos)
    {
        TabuConfig config = parse_tabu_config(rule_name, time_limit);
        auto init_strategy = create_strategy("MWKR", rng);
        JsspSolution init_sol = run_simulation(instance, *init_strategy);
        final_solution = run_tabu_search(instance, init_sol, config, seed, logger);
    }
    else if (rule_name.rfind("GRASP", 0) == 0)
    {
        GraspConfig config = parse_grasp_config(rule_name, time_limit);
        final_solution = run_grasp(instance, config, seed, logger);
    }
    else if (rule_name.find("GA") == 0)
    {
        GaConfig config = parse_ga_config(rule_name, time_limit);
        auto init_strategy = create_strategy("MWKR", rng);
        JsspSolution init_sol = run_simulation(instance, *init_strategy);
        final_solution = run_genetic_algorithm(instance, init_sol, config, seed, logger);
    }
    else
    {
        // just single pass rule
        auto strategy = create_strategy(rule_name, rng);
        final_solution = run_simulation(instance, *strategy);
        logger.log_best(final_solution.makespan);
    }

    long long total_time = logger.elapsed_ns();
    std::cout << "RESULT: " << final_solution.makespan << "; " << total_time << std::endl;

    save_solution(solution_file, final_solution);
    logger.save_to_file(log_file);

    return 0;
}