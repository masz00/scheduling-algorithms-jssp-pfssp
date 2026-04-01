
#include "pfssp_io.h"
#include <fstream>
#include <sstream>
#include <stdexcept>

PfsspInstance load_pfssp_instance(const std::string &filename)
{
    std::ifstream file(filename);
    if (!file.is_open())
    {
        throw std::runtime_error("Cannot open instance file: " + filename);
    }

    PfsspInstance instance;
    std::string line;
    bool header_read = false;
    int jobs_read = 0;

    while (std::getline(file, line))
    {
        if (line.empty())
            continue;

        if (!header_read)
        {
            std::stringstream ss(line);
            if (!(ss >> instance.n_jobs >> instance.n_machines))
            {
                throw std::runtime_error("Error reading header");
            }
            if (instance.n_jobs <= 0 || instance.n_machines <= 0)
            {
                throw std::runtime_error("Invalid job/machine count");
            }
            instance.processing_times.resize(instance.n_jobs);
            header_read = true;
        }
        else
        {
            if (jobs_read >= instance.n_jobs)
            {
                throw std::runtime_error("More data lines than declared jobs");
            }

            std::stringstream ss(line);
            int duration;
            instance.processing_times[jobs_read].reserve(instance.n_machines);

            while (ss >> duration)
            {
                if (duration < 0)
                {
                    throw std::runtime_error("Negative processing time");
                }
                instance.processing_times[jobs_read].push_back(duration);
            }

            if ((int)instance.processing_times[jobs_read].size() != instance.n_machines)
            {
                throw std::runtime_error("Incorrect number of processing times");
            }
            jobs_read++;
        }
    }

    if (jobs_read != instance.n_jobs)
    {
        throw std::runtime_error("Jobs count mismatch");
    }

    return instance;
}

void save_pfssp_solution(const std::string &filename, const PfsspSolution &solution)
{
    std::ofstream file(filename);
    if (!file.is_open())
    {
        throw std::runtime_error("Cannot open output file: " + filename);
    }

    file << solution.cmax << "\n";
    for (size_t i = 0; i < solution.permutation.size(); ++i)
    {
        file << solution.permutation[i];
        if (i < solution.permutation.size() - 1)
            file << " ";
    }
    file << "\n";
}