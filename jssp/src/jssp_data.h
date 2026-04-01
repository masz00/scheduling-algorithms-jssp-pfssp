#ifndef JSSP_DATA_H
#define JSSP_DATA_H

#include <vector>
#include <string>

struct OperationData
{
    int machine_id;
    int duration;
};

struct JsspInstance
{
    int n_jobs;
    int n_machines;
    std::vector<std::vector<OperationData>> jobs_data;
    std::vector<int> total_job_durations;
};

struct JsspSolution
{
    int makespan = 0;
    std::vector<std::vector<int>> all_start_times;
};

struct Event
{
    int time;
    int job_id;
    int op_index;

    bool operator>(const Event &other) const
    {
        if (time == other.time)
        {
            if (job_id == other.job_id)
            {
                return op_index > other.op_index;
            }
            return job_id > other.job_id;
        }
        return time > other.time;
    }
};

struct MachineState
{
    int available_at = 0;
};

struct JobState
{
    int next_op_index = 0;
    int available_at = 0;
    int completed_duration = 0;
};

struct OperationIdentifier
{
    int job_id;
    int op_index;

    bool operator==(const OperationIdentifier &other) const
    {
        return job_id == other.job_id && op_index == other.op_index;
    }
};

#endif