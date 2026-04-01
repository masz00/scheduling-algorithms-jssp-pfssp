#include <iostream>
#include <fstream>
#include <vector>
#include <string>
#include <sstream>
#include <stdexcept>
#include <algorithm>
#include <numeric>
#include <set>

struct PfsspInstance
{
    int n_jobs;
    int n_machines;
    std::vector<std::vector<int>> processing_times;
};

struct PfsspSolution
{
    int cmax_from_file;
    std::vector<int> permutation;
};

PfsspInstance load_pfssp_instance(const std::string &filename)
{
    std::ifstream file(filename);
    if (!file.is_open())
        throw std::runtime_error("Cannot open instance file: " + filename);

    PfsspInstance instance;
    std::string line;
    int line_num = 0;
    bool header_read = false;
    int jobs_read = 0;

    while (std::getline(file, line))
    {
        line_num++;
        if (line.empty() || line[0] == '#' || line.find_first_not_of(" \t\r\n") == std::string::npos)
            continue;

        std::stringstream ss(line);

        if (!header_read)
        {
            if (!(ss >> instance.n_jobs >> instance.n_machines))
                throw std::runtime_error("Error reading header (n_jobs, n_machines) at line " + std::to_string(line_num));

            if (instance.n_jobs <= 0 || instance.n_machines <= 0)
                throw std::runtime_error("Jobs and machines count must be positive");

            instance.processing_times.resize(instance.n_jobs);
            header_read = true;
        }
        else
        {
            if (jobs_read >= instance.n_jobs)
                break; // Wczytano już wszystkie

            int duration;
            instance.processing_times[jobs_read].reserve(instance.n_machines);

            while (ss >> duration)
            {
                if (duration < 0)
                    throw std::runtime_error("Negative processing time at line " + std::to_string(line_num));
                instance.processing_times[jobs_read].push_back(duration);
            }

            if (instance.processing_times[jobs_read].size() != (size_t)instance.n_machines)
            {
                throw std::runtime_error("Mismatch in machine count for job " + std::to_string(jobs_read) +
                                         " (expected " + std::to_string(instance.n_machines) +
                                         ", got " + std::to_string(instance.processing_times[jobs_read].size()) + ")");
            }
            jobs_read++;
        }
    }

    if (jobs_read != instance.n_jobs)
    {
        throw std::runtime_error("Declared jobs count (" + std::to_string(instance.n_jobs) +
                                 ") != read jobs (" + std::to_string(jobs_read) + ")");
    }

    return instance;
}

PfsspSolution load_pfssp_solution(const std::string &filename, int expected_n_jobs)
{
    std::ifstream file(filename);
    if (!file.is_open())
        throw std::runtime_error("Cannot open solution file: " + filename);

    PfsspSolution solution;
    std::string line;

    bool cmax_read = false;
    while (std::getline(file, line))
    {
        if (line.empty() || line[0] == '#')
            continue;
        try
        {
            solution.cmax_from_file = std::stoi(line);
            if (solution.cmax_from_file < 0)
                throw std::runtime_error("Negative Cmax");
            cmax_read = true;
            break;
        }
        catch (...)
        {
            throw std::runtime_error("Error parsing Cmax from line: " + line);
        }
    }
    if (!cmax_read)
        throw std::runtime_error("File empty or missing Cmax");

    bool perm_read = false;
    while (std::getline(file, line))
    {
        if (line.empty() || line[0] == '#')
            continue;

        std::stringstream ss(line);
        int job_id;
        while (ss >> job_id)
        {
            if (job_id < 0 || job_id >= expected_n_jobs)
                throw std::runtime_error("Invalid job ID in permutation: " + std::to_string(job_id));
            solution.permutation.push_back(job_id);
        }
        perm_read = true;
        break;
    }
    if (!perm_read)
        throw std::runtime_error("Missing permutation line");

    if (solution.permutation.size() != (size_t)expected_n_jobs)
    {
        throw std::runtime_error("Permutation size mismatch (expected " + std::to_string(expected_n_jobs) +
                                 ", got " + std::to_string(solution.permutation.size()) + ")");
    }

    std::vector<int> sorted_perm = solution.permutation;
    std::sort(sorted_perm.begin(), sorted_perm.end());
    for (int i = 0; i < expected_n_jobs; ++i)
    {
        if (sorted_perm[i] != i)
            throw std::runtime_error("Invalid permutation (duplicates or missing jobs)");
    }

    return solution;
}

int calculate_pfssp_cmax(const PfsspInstance &instance, const std::vector<int> &permutation)
{
    if (instance.n_jobs == 0 || instance.n_machines == 0)
        return 0;

    std::vector<int> machine_completion(instance.n_machines, 0);

    for (int job_idx : permutation)
    {
        machine_completion[0] += instance.processing_times[job_idx][0];

        for (int m = 1; m < instance.n_machines; ++m)
        {
            int time_available = std::max(machine_completion[m], machine_completion[m - 1]);
            machine_completion[m] = time_available + instance.processing_times[job_idx][m];
        }
    }

    return machine_completion.back();
}

int main(int argc, char *argv[])
{
    if (argc != 3)
    {
        std::cerr << "Usage: " << argv[0] << " <instance_file> <solution_file>" << std::endl;
        return 1;
    }

    try
    {
        PfsspInstance instance = load_pfssp_instance(argv[1]);
        PfsspSolution solution = load_pfssp_solution(argv[2], instance.n_jobs);

        int calculated_cmax = calculate_pfssp_cmax(instance, solution.permutation);

        if (solution.cmax_from_file != calculated_cmax)
        {
            std::cout << "Cmax mismatch; Declared: " << solution.cmax_from_file
                      << ", Calculated: " << calculated_cmax;
            return 1;
        }
        else
        {
            std::cout << "Solution OK. Cmax: " << calculated_cmax;
            return 0;
        }
    }
    catch (const std::exception &e)
    {
        std::cout << "Validation Error: " << e.what();
        return 1;
    }
}