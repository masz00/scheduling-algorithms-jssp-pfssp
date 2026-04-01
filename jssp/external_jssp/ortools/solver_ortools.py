import sys
import argparse
import time
import os
from ortools.sat.python import cp_model
from pathlib import Path

class SolutionLogger(cp_model.CpSolverSolutionCallback):
    def __init__(self, log_path):
        cp_model.CpSolverSolutionCallback.__init__(self)
        self.log_path = log_path
        self.start_time_ns = time.time_ns()
        self.solutions = []
        
        with open(self.log_path, 'w') as f:
             pass

    def on_solution_callback(self):
        current_time = time.time_ns()
        cost = int(self.ObjectiveValue())
        time_ns = current_time - self.start_time_ns
        self.solutions.append((time_ns, cost))
        
        # log
        with open(self.log_path, 'a') as f:
            f.write(f"{time_ns} {cost}\n")

def load_jssp_instance(filepath):
    with open(filepath, 'r') as f:
        tokens = f.read().split()
    
    iterator = iter(tokens)
    try:
        n_jobs = int(next(iterator))
        n_machines = int(next(iterator))
        jobs_data = []
        for _ in range(n_jobs):
            current_job = []
            for _ in range(n_machines):
                m = int(next(iterator))
                t = int(next(iterator))
                current_job.append((m, t))
            jobs_data.append(current_job)
        return n_jobs, n_machines, jobs_data
    except StopIteration:
        raise ValueError("File error")

def solve_jssp(instance_path, output_path, time_limit_sec, workers=8, log_path=None):
    print(f"OR-Tools jssp solver")
    
    try:
        n_jobs, n_machines, jobs_data = load_jssp_instance(instance_path)
    except Exception as e:
        print(f"Error: {e}")
        return

    model = cp_model.CpModel()
    horizon = sum(task[1] for job in jobs_data for task in job)

    all_tasks = {}
    machine_to_intervals = [[] for _ in range(n_machines)]

    for job_id, job in enumerate(jobs_data):
        for op_id, (machine, duration) in enumerate(job):
            suffix = f'_{job_id}_{op_id}'
            start_var = model.NewIntVar(0, horizon, 'start' + suffix)
            end_var = model.NewIntVar(0, horizon, 'end' + suffix)
            interval_var = model.NewIntervalVar(start_var, duration, end_var, 'interval' + suffix)
            
            all_tasks[job_id, op_id] = (start_var, end_var)
            machine_to_intervals[machine].append(interval_var)

    # disjunctive constraint
    for machine in range(n_machines):
        model.AddNoOverlap(machine_to_intervals[machine])

    # precedence constraint
    for job_id, job in enumerate(jobs_data):
        for op_id in range(len(job) - 1):
            model.Add(all_tasks[job_id, op_id][1] <= all_tasks[job_id, op_id + 1][0])

    makespan = model.NewIntVar(0, horizon, 'makespan')
    for job_id in range(n_jobs):
        model.Add(makespan >= all_tasks[job_id, len(jobs_data[job_id]) - 1][1])
    
    model.Minimize(makespan)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_sec
    solver.parameters.num_search_workers = workers 

    if log_path is None:
        log_path = output_path.replace("_sol.txt", ".log")
        if log_path == output_path: log_path += ".log"
        
    logger_callback = SolutionLogger(log_path)

    t_start = time.time_ns()
    status = solver.SolveWithSolutionCallback(model, logger_callback)
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        cmax = int(solver.ObjectiveValue())
        print(f"Result: {cmax}; {time.time_ns() - t_start}")
        
        output_lines = [str(cmax)]
        for job_id in range(n_jobs):
            starts = []
            for op_id in range(n_machines):
                s = solver.Value(all_tasks[job_id, op_id][0])
                starts.append(str(s))
            output_lines.append(" ".join(starts))

            safe_output = Path(output_path)
            safe_output.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, 'w') as f:
                f.write("\n".join(output_lines))
    else:
        print("No solution found")
        safe_output = Path(output_path)
        safe_output.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w') as f:
            f.write("999999")


def parse_algo_params(algo_name):
    params = {}
    if not algo_name: return params
    parts = algo_name.split('_')
    for p in parts:
        if p.startswith('W') and p[1:].isdigit():
            params['workers'] = int(p[1:])
    return params

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("instance")
    parser.add_argument("output")
    parser.add_argument("time_limit", type=float)
    parser.add_argument("--problem", help="Ignored")
    parser.add_argument("--algo", help="Algorithm parameters")
    parser.add_argument("--log", help="Path to log file")
    parser.add_argument("algo_ignored", nargs='?') 
    parser.add_argument("seed_ignored", nargs='?')

    args = parser.parse_args()
    

    workers = 8
    
    if args.algo:
        params = parse_algo_params(args.algo)
        if 'workers' in params:
            workers = params['workers']
            
    solve_jssp(args.instance, args.output, args.time_limit, workers=workers, log_path=args.log)