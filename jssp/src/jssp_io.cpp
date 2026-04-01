
#include "jssp_io.h"
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <iostream>

JsspInstance load_jssp_instance(const std::string &filename)
{
    std::ifstream file(filename);
    if (!file.is_open())
    {
        throw std::runtime_error("Cannot open instance file: " + filename);
    }

    JsspInstance instance;
    std::string line;
    bool header_read = false;
    int jobs_read_count = 0;

    while (std::getline(file, line))
    {
        if (line.empty())
            continue;

        if (!header_read)
        {
            std::stringstream ss_header(line);
            if (!(ss_header >> instance.n_jobs >> instance.n_machines))
            {
                // case the file instance forrmat is weird
                throw std::runtime_error("Error reading instance - header (n_jobs, n_machines)");
            }
            if (instance.n_jobs <= 0 || instance.n_machines <= 0)
            {
                throw std::runtime_error("Error reading instance - jobs and machines count must be positive");
            }
            instance.jobs_data.resize(instance.n_jobs);
            instance.total_job_durations.resize(instance.n_jobs, 0);
            header_read = true;
        }
        else
        {
            if (jobs_read_count >= instance.n_jobs)
            {
                throw std::runtime_error("Error reading instance - more data lines than declared jobs");
            }

            std::stringstream ss_job(line);
            int machine_id, duration;
            instance.jobs_data[jobs_read_count].reserve(instance.n_machines);
            int current_job_total_duration = 0;

            // reading operations
            while (ss_job >> machine_id >> duration)
            {
                if (machine_id < 0 || machine_id >= instance.n_machines)
                {
                    throw std::runtime_error("Error reading instance - machine ID out of range");
                }
                if (duration < 0)
                {
                    throw std::runtime_error("Error reading instance - negative duration");
                }
                instance.jobs_data[jobs_read_count].push_back({machine_id, duration});
                current_job_total_duration += duration;
            }

            if (instance.jobs_data[jobs_read_count].size() != instance.n_machines)
            {
                throw std::runtime_error("Error reading instance - incorrect number of operations for a job");
            }
            instance.total_job_durations[jobs_read_count] = current_job_total_duration;
            jobs_read_count++;
        }
    }

    if (jobs_read_count != instance.n_jobs)
    {
        throw std::runtime_error("Error reading instance - declared number of jobs != number of read jobs");
    }

    return instance;
}

// saving to file
void save_solution(const std::string &filename, const JsspSolution &solution)
{
    std::ofstream file(filename);
    if (!file.is_open())
    {
        throw std::runtime_error("Cannot open output file: " + filename);
    }

    file << solution.makespan << "\n";
    for (const auto &job_starts : solution.all_start_times)
    {
        for (size_t i = 0; i < job_starts.size(); ++i)
        {
            file << job_starts[i] << (i == job_starts.size() - 1 ? "" : " ");
        }
        file << "\n";
    }
}