#include "jssp_simulator.h"
#include "selection_strategy.h"
#include <queue>
#include <map>
#include <stdexcept>
#include <limits>
#include <algorithm>

namespace
{
    struct SimulationContext
    {
        const JsspInstance &instance;
        ISelectionStrategy &strategy;

        JsspSolution solution;

        int n_jobs;
        int n_machines;
        std::vector<MachineState> machine_states;
        std::vector<JobState> job_states;
        std::map<int, std::vector<OperationIdentifier>> machine_ready_queues;
        std::priority_queue<Event, std::vector<Event>, std::greater<Event>> event_queue;
        int current_time = 0;
        int completed_operations = 0;
        int total_operations;

        SimulationContext(const JsspInstance &inst, ISelectionStrategy &strat)
            : instance(inst), strategy(strat),
              n_jobs(inst.n_jobs), n_machines(inst.n_machines)
        {
            machine_states.resize(n_machines);
            job_states.resize(n_jobs);
            solution.all_start_times.resize(n_jobs, std::vector<int>(n_machines, -1));
            total_operations = n_jobs * n_machines;
        }

        // adds op to machine queue
        void add_to_ready_queue(int job_id, int op_index)
        {
            if (op_index < n_machines)
            {
                const auto &op_data = instance.jobs_data[job_id][op_index];
                machine_ready_queues[op_data.machine_id].push_back({job_id, op_index});
            }
        }

        // try to pick operation if machine is free
        bool try_schedule_from_queue(int machine_id)
        {
            if (machine_states[machine_id].available_at <= current_time && !machine_ready_queues[machine_id].empty())
            {
                // strategy picks which op to run
                OperationIdentifier selected_op_id = strategy.select(
                    machine_ready_queues[machine_id],
                    instance,
                    job_states);

                const auto &op_data = instance.jobs_data[selected_op_id.job_id][selected_op_id.op_index];

                int start_time = std::max(current_time,
                                          std::max(machine_states[machine_id].available_at,
                                                   job_states[selected_op_id.job_id].available_at));

                int end_time = start_time + op_data.duration;

                solution.all_start_times[selected_op_id.job_id][selected_op_id.op_index] = start_time;
                machine_states[machine_id].available_at = end_time;
                job_states[selected_op_id.job_id].completed_duration += op_data.duration;
                job_states[selected_op_id.job_id].next_op_index = selected_op_id.op_index + 1;
                job_states[selected_op_id.job_id].available_at = end_time;

                event_queue.push({end_time, selected_op_id.job_id, selected_op_id.op_index});
                return true;
            }
            return false;
        }

        void run()
        {
            // init first ops
            for (int j = 0; j < n_jobs; ++j)
            {
                add_to_ready_queue(j, 0);
            }
            // initial scheduling attempt
            for (int m = 0; m < n_machines; ++m)
            {
                while (try_schedule_from_queue(m))
                    ;
            }

            // main event loop
            while (completed_operations < total_operations)
            {
                if (event_queue.empty())
                {
                    bool scheduled_something = false;
                    for (int m = 0; m < n_machines; ++m)
                    {
                        while (try_schedule_from_queue(m))
                        {
                            scheduled_something = true;
                        }
                    }

                    // if stuck and nothing scheduled, jump time
                    if (!scheduled_something && completed_operations < total_operations)
                    {
                        int min_next_available_time = std::numeric_limits<int>::max();
                        bool found_waiting_op = false;
                        for (int mid = 0; mid < n_machines; ++mid)
                        {
                            if (!machine_ready_queues[mid].empty())
                            {
                                min_next_available_time = std::min(min_next_available_time, machine_states[mid].available_at);
                                found_waiting_op = true;
                            }
                        }

                        if (found_waiting_op && min_next_available_time > current_time)
                        {
                            current_time = min_next_available_time;
                            for (int m = 0; m < n_machines; ++m)
                            {
                                while (try_schedule_from_queue(m))
                                    ;
                            }
                            if (event_queue.empty() && completed_operations < total_operations)
                            {
                                bool any_ready_after_jump = false;
                                for (const auto &pair : machine_ready_queues)
                                {
                                    if (!pair.second.empty())
                                    {
                                        any_ready_after_jump = true;
                                        break;
                                    }
                                }
                                if (any_ready_after_jump)
                                    throw std::runtime_error("Error, empty event queue even after time jump");
                                else if (completed_operations < total_operations)
                                    throw std::runtime_error("Error, completed operations < total operations");
                            }
                        }
                        else if (!found_waiting_op && completed_operations < total_operations)
                        {
                            throw std::runtime_error("Error, completed operations < total operations and no queue");
                        }
                    }
                    else if (!scheduled_something && completed_operations == total_operations)
                    {
                        break;
                    }
                    if (event_queue.empty() && completed_operations == total_operations)
                        break;
                    if (event_queue.empty() && completed_operations < total_operations)
                        continue;
                }

                // process next event
                Event current_event = event_queue.top();
                event_queue.pop();

                if (current_event.time < current_time)
                {
                    continue;
                }
                current_time = current_event.time;
                completed_operations++;

                int job_id = current_event.job_id;
                int completed_op_index = current_event.op_index;
                int machine_id = instance.jobs_data[job_id][completed_op_index].machine_id;
                int next_op_idx = job_states[job_id].next_op_index;

                if (next_op_idx < n_machines)
                {
                    add_to_ready_queue(job_id, next_op_idx);
                    int next_machine_id = instance.jobs_data[job_id][next_op_idx].machine_id;
                    while (try_schedule_from_queue(next_machine_id))
                        ;
                }
                while (try_schedule_from_queue(machine_id))
                    ;
            }

            // calc final cmax
            int final_cmax = 0;
            for (int j = 0; j < n_jobs; ++j)
            {
                if (!solution.all_start_times[j].empty())
                {
                    int last_op_idx = n_machines - 1;
                    if (solution.all_start_times[j][last_op_idx] != -1)
                    {
                        int duration = instance.jobs_data[j][last_op_idx].duration;
                        final_cmax = std::max(final_cmax, solution.all_start_times[j][last_op_idx] + duration);
                    }
                    else
                    {
                        if (n_machines > 0)
                            throw std::runtime_error("Simulation finished, but the last operation of job " + std::to_string(j) + " was not scheduled (missing start time).");
                    }
                }
            }
            solution.makespan = final_cmax;
        }
    };
}

// entry point for simulation
JsspSolution run_simulation(const JsspInstance &instance, ISelectionStrategy &strategy)
{
    SimulationContext context(instance, strategy);
    context.run();
    return context.solution;
}