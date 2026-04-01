#include "dispatch_rules.h"
#include <stdexcept>
#include <algorithm>
#include <map>

OperationIdentifier FifoStrategy::select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states)
{
    if (ready_queue.empty())
        throw std::logic_error("FIFO: Empty queue");

    auto earliest_it = std::min_element(ready_queue.begin(), ready_queue.end(),
                                        [&](const OperationIdentifier &a, const OperationIdentifier &b)
                                        {
                                            int time_a = job_states[a.job_id].available_at;
                                            int time_b = job_states[b.job_id].available_at;
                                            if (time_a == time_b)
                                                return a.job_id < b.job_id;
                                            return time_a < time_b;
                                        });
    OperationIdentifier selected_op = *earliest_it;
    ready_queue.erase(earliest_it);
    return selected_op;
}

OperationIdentifier LifoStrategy::select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states)
{
    if (ready_queue.empty())
        throw std::logic_error("LIFO: Empty queue");

    auto latest_it = std::max_element(ready_queue.begin(), ready_queue.end(),
                                      [&](const OperationIdentifier &a, const OperationIdentifier &b)
                                      {
                                          int time_a = job_states[a.job_id].available_at;
                                          int time_b = job_states[b.job_id].available_at;
                                          if (time_a == time_b)
                                              return a.job_id < b.job_id;
                                          return time_a < time_b;
                                      });
    OperationIdentifier selected_op = *latest_it;
    ready_queue.erase(latest_it);
    return selected_op;
}

OperationIdentifier SptStrategy::select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states)
{
    if (ready_queue.empty())
        throw std::logic_error("SPT: Empty queue");

    auto shortest_it = std::min_element(ready_queue.begin(), ready_queue.end(),
                                        [&](const OperationIdentifier &a, const OperationIdentifier &b)
                                        {
                                            int duration_a = instance.jobs_data[a.job_id][a.op_index].duration;
                                            int duration_b = instance.jobs_data[b.job_id][b.op_index].duration;
                                            if (duration_a == duration_b)
                                                return a.job_id < b.job_id;
                                            return duration_a < duration_b;
                                        });
    OperationIdentifier selected_op = *shortest_it;
    ready_queue.erase(shortest_it);
    return selected_op;
}

OperationIdentifier LptStrategy::select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states)
{
    if (ready_queue.empty())
        throw std::logic_error("LPT: Empty queue");

    auto longest_it = std::max_element(ready_queue.begin(), ready_queue.end(),
                                       [&](const OperationIdentifier &a, const OperationIdentifier &b)
                                       {
                                           int duration_a = instance.jobs_data[a.job_id][a.op_index].duration;
                                           int duration_b = instance.jobs_data[b.job_id][b.op_index].duration;
                                           if (duration_a == duration_b)
                                               return a.job_id < b.job_id;
                                           return duration_a < duration_b;
                                       });
    OperationIdentifier selected_op = *longest_it;
    ready_queue.erase(longest_it);
    return selected_op;
}

OperationIdentifier MoprStrategy::select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states)
{
    if (ready_queue.empty())
        throw std::logic_error("MOPR: Empty queue");

    auto most_ops_it = std::max_element(ready_queue.begin(), ready_queue.end(),
                                        [&](const OperationIdentifier &a, const OperationIdentifier &b)
                                        {
                                            int remaining_ops_a = instance.n_machines - a.op_index;
                                            int remaining_ops_b = instance.n_machines - b.op_index;
                                            if (remaining_ops_a == remaining_ops_b)
                                                return a.job_id < b.job_id;
                                            return remaining_ops_a < remaining_ops_b;
                                        });
    OperationIdentifier selected_op = *most_ops_it;
    ready_queue.erase(most_ops_it);
    return selected_op;
}

OperationIdentifier MwkrStrategy::select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states)
{
    if (ready_queue.empty())
        throw std::logic_error("MWKR: Empty queue");

    auto most_work_it = std::max_element(ready_queue.begin(), ready_queue.end(),
                                         [&](const OperationIdentifier &a, const OperationIdentifier &b)
                                         {
                                             int remaining_work_a = instance.total_job_durations[a.job_id] - job_states[a.job_id].completed_duration;
                                             int remaining_work_b = instance.total_job_durations[b.job_id] - job_states[b.job_id].completed_duration;
                                             if (remaining_work_a == remaining_work_b)
                                                 return a.job_id < b.job_id;
                                             return remaining_work_a < remaining_work_b;
                                         });
    OperationIdentifier selected_op = *most_work_it;
    ready_queue.erase(most_work_it);
    return selected_op;
}

OperationIdentifier LwkrStrategy::select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states)
{
    if (ready_queue.empty())
        throw std::logic_error("LWKR: Empty queue");

    auto least_work_it = std::min_element(ready_queue.begin(), ready_queue.end(),
                                          [&](const OperationIdentifier &a, const OperationIdentifier &b)
                                          {
                                              int remaining_work_a = instance.total_job_durations[a.job_id] - job_states[a.job_id].completed_duration;
                                              int remaining_work_b = instance.total_job_durations[b.job_id] - job_states[b.job_id].completed_duration;
                                              if (remaining_work_a == remaining_work_b)
                                                  return a.job_id < b.job_id;
                                              return remaining_work_a < remaining_work_b;
                                          });
    OperationIdentifier selected_op = *least_work_it;
    ready_queue.erase(least_work_it);
    return selected_op;
}

OperationIdentifier RandomStrategy::select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states)
{
    if (ready_queue.empty())
        throw std::logic_error("Random: Empty queue");

    std::uniform_int_distribution<size_t> dist(0, ready_queue.size() - 1);
    size_t random_index = dist(rng_);
    OperationIdentifier selected_op = ready_queue[random_index];
    ready_queue.erase(ready_queue.begin() + random_index);
    return selected_op;
}

GraspStrategy::GraspStrategy(const std::string &base_heuristic_name, int rcl_size, std::mt19937 &rng)
    : base_heuristic_name_(base_heuristic_name), rcl_size_(rcl_size), rng_(rng)
{
    if (rcl_size <= 0)
        throw std::invalid_argument("GRASP rcl_size must be > 0");
}

int GraspStrategy::evaluate(const OperationIdentifier &op, const JsspInstance &instance, const std::vector<JobState> &job_states, bool &out_minimize)
{
    if (base_heuristic_name_ == "FIFO")
    {
        out_minimize = true;
        return job_states[op.job_id].available_at;
    }
    if (base_heuristic_name_ == "LIFO")
    {
        out_minimize = false;
        return job_states[op.job_id].available_at;
    }
    if (base_heuristic_name_ == "SPT")
    {
        out_minimize = true;
        return instance.jobs_data[op.job_id][op.op_index].duration;
    }
    if (base_heuristic_name_ == "LPT")
    {
        out_minimize = false;
        return instance.jobs_data[op.job_id][op.op_index].duration;
    }
    if (base_heuristic_name_ == "MOPR")
    {
        out_minimize = false;
        return instance.n_machines - op.op_index;
    }
    if (base_heuristic_name_ == "MWKR")
    {
        out_minimize = false;
        return instance.total_job_durations[op.job_id] - job_states[op.job_id].completed_duration;
    }
    if (base_heuristic_name_ == "LWKR")
    {
        out_minimize = true;
        return instance.total_job_durations[op.job_id] - job_states[op.job_id].completed_duration;
    }
    if (base_heuristic_name_ == "Random") 
    {
        out_minimize = true;
        return 1;
    }

    throw std::invalid_argument("Unknown base heuristic for GRASP: " + base_heuristic_name_);
}

OperationIdentifier GraspStrategy::select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states)
{
    if (ready_queue.empty())
        throw std::logic_error("GRASP: Empty queue");

    std::vector<EvaluatedOperation> candidates;
    candidates.reserve(ready_queue.size());
    bool minimize = true;

    for (const auto &op : ready_queue)
    {
        int score = evaluate(op, instance, job_states, minimize);
        candidates.push_back({op, score, op.job_id});
    }

    if (minimize)
        std::sort(candidates.begin(), candidates.end());
    else
        std::sort(candidates.begin(), candidates.end(), std::greater<EvaluatedOperation>());

    int rcl_actual_size = std::min((int)candidates.size(), rcl_size_);
    std::uniform_int_distribution<int> dist(0, rcl_actual_size - 1);
    int chosen_index = dist(rng_);

    OperationIdentifier selected_op = candidates[chosen_index].op;

    auto it_to_remove = std::find(ready_queue.begin(), ready_queue.end(), selected_op);
    ready_queue.erase(it_to_remove);

    return selected_op;
}

const static std::map<std::string, bool> VALID_BASE_HEURISTICS = {
    {"FIFO", true}, {"LIFO", true}, {"SPT", true}, {"LPT", true}, {"MOPR", true}, {"MWKR", true}, {"LWKR", true}, {"Random", true}};

std::unique_ptr<ISelectionStrategy> create_strategy(const std::string &rule_name, std::mt19937 &rng)
{
    if (rule_name == "FIFO")
        return std::make_unique<FifoStrategy>();
    if (rule_name == "LIFO")
        return std::make_unique<LifoStrategy>();
    if (rule_name == "SPT")
        return std::make_unique<SptStrategy>();
    if (rule_name == "LPT")
        return std::make_unique<LptStrategy>();
    if (rule_name == "MOPR")
        return std::make_unique<MoprStrategy>();
    if (rule_name == "MWKR")
        return std::make_unique<MwkrStrategy>();
    if (rule_name == "LWKR")
        return std::make_unique<LwkrStrategy>();
    if (rule_name == "Random") 
        return std::make_unique<RandomStrategy>(rng);

    if (rule_name.rfind("GRASP_", 0) == 0)
    {
        std::string params = rule_name.substr(6); 
        size_t last_underscore = params.rfind('_');

        if (last_underscore == std::string::npos)
            throw std::invalid_argument("Invalid GRASP format. Expected GRASP_RULE_RCL (e.g. GRASP_SPT_3), got: " + rule_name);

        std::string base_heuristic = params.substr(0, last_underscore);
        std::string rcl_size_str = params.substr(last_underscore + 1);

        if (VALID_BASE_HEURISTICS.find(base_heuristic) == VALID_BASE_HEURISTICS.end())
            throw std::invalid_argument("Unknown base heuristic for GRASP: " + base_heuristic);

        int rcl_size = std::stoi(rcl_size_str);
        return std::make_unique<GraspStrategy>(base_heuristic, rcl_size, rng);
    }

    throw std::invalid_argument("Unknown dispatch rule: " + rule_name);
}