#include <iostream>
#include <fstream>
#include <vector>
#include <string>
#include <sstream>
#include <stdexcept>
#include <map>
#include <algorithm>
#include <numeric>

struct OperationData
{
    int machine_id;
    int duration;
};

struct OperationSolution
{
    int job_id;
    int op_index;
    int machine_id;
    int duration;
    int start_time;
    int end_time;

    bool operator<(const OperationSolution &other) const
    {
        return start_time < other.start_time;
    }
};

struct JsspInstance
{
    int n_jobs;
    int n_machines;
    std::vector<std::vector<OperationData>> jobs_data;
};

struct JsspSolution
{
    int cmax_from_file;
    std::vector<std::vector<int>> all_start_times;
};

JsspInstance load_jssp_instance(const std::string &filename)
{
    std::ifstream file(filename);
    if (!file.is_open())
        throw std::runtime_error("Cannot open instance file: " + filename);

    JsspInstance instance;
    std::string line;
    bool header_read = false;
    int jobs_read = 0;
    int line_num = 0;

    while (std::getline(file, line))
    {
        line_num++;
        if (line.empty() || line[0] == '#')
            continue;

        if (!header_read)
        {
            std::stringstream ss(line);
            if (!(ss >> instance.n_jobs >> instance.n_machines))
                throw std::runtime_error("Error reading header at line " + std::to_string(line_num));

            if (instance.n_jobs <= 0 || instance.n_machines <= 0)
                throw std::runtime_error("Invalid dimensions");

            instance.jobs_data.resize(instance.n_jobs);
            header_read = true;
        }
        else
        {
            if (jobs_read >= instance.n_jobs)
                throw std::runtime_error("More jobs than declared at line " + std::to_string(line_num));

            std::stringstream ss(line);
            int machine_id, duration;
            instance.jobs_data[jobs_read].reserve(instance.n_machines);

            while (ss >> machine_id >> duration)
            {
                if (machine_id < 0 || machine_id >= instance.n_machines)
                    throw std::runtime_error("Machine ID out of range at line " + std::to_string(line_num));
                if (duration < 0)
                    throw std::runtime_error("Negative duration at line " + std::to_string(line_num));

                instance.jobs_data[jobs_read].push_back({machine_id, duration});
            }

            if (instance.jobs_data[jobs_read].size() != (size_t)instance.n_machines)
                throw std::runtime_error("Incorrect operation count for job " + std::to_string(jobs_read));

            jobs_read++;
        }
    }

    if (jobs_read != instance.n_jobs)
        throw std::runtime_error("Jobs count mismatch (declared: " + std::to_string(instance.n_jobs) +
                                 ", read: " + std::to_string(jobs_read) + ")");

    return instance;
}

JsspSolution load_jssp_solution(const std::string &filename, int expected_n_jobs, int expected_n_machines)
{
    std::ifstream file(filename);
    if (!file.is_open())
        throw std::runtime_error("Cannot open solution file: " + filename);

    JsspSolution solution;
    std::string line;
    int lines_read = 0;

    // Read Cmax
    while (std::getline(file, line))
    {
        if (!line.empty() && line[0] != '#')
            break;
    }
    if (line.empty())
        throw std::runtime_error("Solution file empty or invalid");

    try
    {
        solution.cmax_from_file = std::stoi(line);
        if (solution.cmax_from_file < 0)
            throw std::runtime_error("Negative Cmax");
    }
    catch (...)
    {
        throw std::runtime_error("Error parsing Cmax");
    }

    solution.all_start_times.resize(expected_n_jobs);
    int current_job = 0;

    while (std::getline(file, line))
    {
        if (line.empty() || line[0] == '#')
            continue;

        if (current_job >= expected_n_jobs)
            throw std::runtime_error("More start time lines than jobs");

        std::stringstream ss(line);
        int start_time;
        solution.all_start_times[current_job].reserve(expected_n_machines);

        while (ss >> start_time)
        {
            if (start_time < 0)
                throw std::runtime_error("Negative start time");
            solution.all_start_times[current_job].push_back(start_time);
        }

        if (solution.all_start_times[current_job].size() != (size_t)expected_n_machines)
            throw std::runtime_error("Incorrect start times count for job " + std::to_string(current_job));

        current_job++;
    }

    if (current_job != expected_n_jobs)
        throw std::runtime_error("Start times count mismatch");

    return solution;
}

bool verify_jssp_solution(const std::string &instance_file, const std::string &solution_file)
{
    try
    {
        JsspInstance instance = load_jssp_instance(instance_file);
        JsspSolution solution = load_jssp_solution(solution_file, instance.n_jobs, instance.n_machines);

        std::vector<OperationSolution> all_operations;
        all_operations.reserve(instance.n_jobs * instance.n_machines);

        for (int j = 0; j < instance.n_jobs; ++j)
        {
            for (int i = 0; i < instance.n_machines; ++i)
            {
                const OperationData &op_data = instance.jobs_data[j][i];
                int start_time = solution.all_start_times[j][i];
                all_operations.push_back({j, i, op_data.machine_id, op_data.duration, start_time, start_time + op_data.duration});
            }
        }

        std::map<int, std::vector<OperationSolution>> machine_schedules;
        for (const auto &op : all_operations)
        {
            machine_schedules[op.machine_id].push_back(op);
        }

        for (auto &pair : machine_schedules)
        {
            std::vector<OperationSolution> &ops = pair.second;
            std::sort(ops.begin(), ops.end());

            for (size_t i = 0; i < ops.size() - 1; ++i)
            {
                if (ops[i].end_time > ops[i + 1].start_time)
                {
                    std::stringstream ss;
                    ss << "Machine overlap on M" << pair.first << ": Job " << ops[i].job_id
                       << " (ends " << ops[i].end_time << ") overlaps Job " << ops[i + 1].job_id
                       << " (starts " << ops[i + 1].start_time << ")";
                    throw std::runtime_error(ss.str());
                }
            }
        }

        // Check job sequence constraints
        int calculated_cmax = 0;
        for (int j = 0; j < instance.n_jobs; ++j)
        {
            for (int i = 0; i < instance.n_machines - 1; ++i)
            {
                int end_prev = solution.all_start_times[j][i] + instance.jobs_data[j][i].duration;
                int start_next = solution.all_start_times[j][i + 1];

                if (end_prev > start_next)
                {
                    throw std::runtime_error("Job sequence violation: Job " + std::to_string(j) +
                                             ", Op " + std::to_string(i) + " ends after Op " + std::to_string(i + 1) + " starts");
                }
            }

            int last_end = solution.all_start_times[j].back() + instance.jobs_data[j].back().duration;
            calculated_cmax = std::max(calculated_cmax, last_end);
        }

        if (solution.cmax_from_file != calculated_cmax)
        {
            std::cout << "Cmax mismatch; Declared: " << solution.cmax_from_file << ", Calculated: " << calculated_cmax << std::endl;
            return false;
        }
        else
        {
            std::cout << "Solution ok; Cmax: " << calculated_cmax << std::endl;
            return true;
        }
    }
    catch (const std::exception &e)
    {
        std::cerr << "Verification Error: " << e.what() << std::endl;
        std::cout << "\n-1" << std::endl;
        return false;
    }
}

int main(int argc, char *argv[])
{
    if (argc != 3)
    {
        std::cerr << "Usage: " << argv[0] << " <instance_file> <solution_file>" << std::endl;
        return 1;
    }

    bool valid = verify_jssp_solution(argv[1], argv[2]);
    return valid ? 0 : 1;
}