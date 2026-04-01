#include <iostream>
#include <string>
#include <stdexcept>
#include <memory>
#include <random>
#include "pfssp_io.h"
#include "pfssp_heuristics.h"
#include "pfssp_metaheuristics.h"
#include "solver_logger.h"

// parse params for tabu
// parse params for tabu
TabuConfig parse_tabu_config(const std::string &name, double time_limit)
{
    TabuConfig config;
    config.time_limit_sec = time_limit;
    config.tabu_tenure = -1;
    config.max_neighbors = -1;
    config.move_range = 1;

    if (name.find("TABU") == 0)
    {
        // format: TABU_Tx_Ny_Mz
        // Search for parameters preceded by underscore to distinguish from TABU
        size_t t_pos = name.find("_T");
        if (t_pos != std::string::npos)
        {
            size_t start = t_pos + 2;
            size_t end = name.find("_", start);
            try
            {
                if (end == std::string::npos)
                     config.tabu_tenure = std::stoi(name.substr(start));
                else
                     config.tabu_tenure = std::stoi(name.substr(start, end - start));
            }
            catch (...)
            {
            }
        }
        size_t n_pos = name.find("_N");
        if (n_pos != std::string::npos)
        {
            size_t start = n_pos + 2;
            size_t end = name.find("_", start);
            try
            {
                if (end == std::string::npos)
                    config.max_neighbors = std::stoi(name.substr(start));
                else
                    config.max_neighbors = std::stoi(name.substr(start, end - start));
            }
            catch (...)
            {
            }
        }
        size_t m_pos = name.find("_M");
        if (m_pos != std::string::npos)
        {
            size_t start = m_pos + 2;
            size_t end = name.find("_", start);
            try
            {
                 if (end == std::string::npos)
                    config.move_range = std::stoi(name.substr(start));
                 else
                    config.move_range = std::stoi(name.substr(start, end - start));
            }
            catch (...)
            {
            }
        }
    }
    return config;
}

// parsing grasp params
GraspConfig parse_grasp_config(const std::string &name, double time_limit)
{
    GraspConfig config;
    config.time_limit_sec = time_limit;
    config.rcl_size = 3;
    config.base_heuristic = "NEH";

    if (name.rfind("GRASP_", 0) == 0)
    {
        std::string params = name.substr(6);
        size_t last_underscore = params.rfind('_');
        if (last_underscore != std::string::npos)
        {
            config.base_heuristic = params.substr(0, last_underscore);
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

// ga param parser
GaConfig parse_ga_config(const std::string &name, double time_limit)
{
    GaConfig config;
    config.time_limit_sec = time_limit;
    config.population_size = 100;
    config.mutation_rate = 0.05;
    config.crossover_rate = 0.8;

    if (name.find("GA") == 0)
    {
        size_t p_pos = name.find("P");
        if (p_pos != std::string::npos)
        {
            size_t end = name.find_first_of("MC", p_pos + 1);
            try
            {
                config.population_size = std::stoi(name.substr(p_pos + 1, end - p_pos - 1));
            }
            catch (...)
            {
            }
        }
        size_t m_pos = name.find("M");
        if (m_pos != std::string::npos)
        {
            try
            {
                config.mutation_rate = std::stod(name.substr(m_pos + 1));
            }
            catch (...)
            {
            }
        }
    }
    return config;
}


int main(int argc, char *argv[])
{
    if (argc < 4)
    {
        std::cerr << "Usage: " << argv[0] << " <instance> <output> <algorithm> [time_limit] [seed]" << std::endl;
        return 1;
    }
    std::string instance_path = argv[1];
    std::string output_path = argv[2];
    std::string algo_name = argv[3];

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

    std::string log_file = output_path;
    if (log_file.find("_sol.txt") != std::string::npos)
    {
        log_file.replace(log_file.find("_sol.txt"), 8, ".log");
    }
    else
    {
        log_file += ".log";
    }

    try
    {
        PfsspInstance instance = load_pfssp_instance(instance_path);
        SolverLogger logger(time_limit);
        PfsspSolution sol;

        if (algo_name.find("TABU") != std::string::npos)
        {
            TabuConfig config = parse_tabu_config(algo_name, time_limit);
            sol = run_tabu_search(instance, config, seed, logger);
        }
        else if (algo_name.find("GRASP") != std::string::npos)
        {
            GraspConfig config = parse_grasp_config(algo_name, time_limit);
            sol = run_grasp(instance, config, seed, logger);
        }
        else if (algo_name.find("GA") == 0)
        {
            GaConfig config = parse_ga_config(algo_name, time_limit);
            sol = run_genetic_algorithm(instance, config, seed, logger);
        }
        else
        {
            // run heuristic
            auto heur = create_heuristic(algo_name, seed);
            sol = heur->solve(instance);
            logger.log_best(sol.cmax);
        }

        long long total_time = logger.elapsed_ns();
        std::cout << "RESULT: " << sol.cmax << "; " << total_time << std::endl;
        save_pfssp_solution(output_path, sol);
        logger.save_to_file(log_file);
    }
    catch (const std::exception &e)
    {
        std::cerr << "Error: " << e.what() << std::endl;
        return 1;
    }

    return 0;
}