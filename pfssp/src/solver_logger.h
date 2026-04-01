#ifndef SOLVER_LOGGER_H
#define SOLVER_LOGGER_H

#include <vector>
#include <string>
#include <fstream>
#include <chrono>
#include <iostream>
#include <iomanip>

struct LogEntry
{
    long long time_ns;
    int cost;
};

class SolverLogger
{
public:
    SolverLogger(double time_limit_sec) : time_limit_sec_(time_limit_sec)
    {
        start_time_ = std::chrono::high_resolution_clock::now();
    }

    bool is_time_out() const
    {
        return elapsed_sec() >= time_limit_sec_;
    }

    double elapsed_sec() const
    {
        auto now = std::chrono::high_resolution_clock::now();
        return std::chrono::duration<double>(now - start_time_).count();
    }

    long long elapsed_ns() const
    {
        auto now = std::chrono::high_resolution_clock::now();
        return std::chrono::duration_cast<std::chrono::nanoseconds>(now - start_time_).count();
    }

    void log_best(int current_cost)
    {
        long long ns = elapsed_ns();
        if (logs_.empty() || current_cost < logs_.back().cost)
        {
            logs_.push_back({ns, current_cost});
        }
    }

    void save_to_file(const std::string &filepath)
    {
        std::ofstream file(filepath);
        if (file.is_open())
        {
            for (const auto &entry : logs_)
            {
                file << entry.time_ns << " " << entry.cost << "\n";
            }
        }
    }

private:
    double time_limit_sec_;
    std::chrono::time_point<std::chrono::high_resolution_clock> start_time_;
    std::vector<LogEntry> logs_;
};

#endif