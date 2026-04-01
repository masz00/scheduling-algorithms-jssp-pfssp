import sys
import argparse
import time
from ortools.sat.python import cp_model

class SolutionLogger(cp_model.CpSolverSolutionCallback):
    def __init__(self, log_path):
        cp_model.CpSolverSolutionCallback.__init__(self)
        self.log_path = log_path
        self.start_time_ns = time.time_ns()
        self.best_cmax = float('inf')
        
        if self.log_path:
            with open(self.log_path, 'w') as f:
                pass

    def on_solution_callback(self):
        cmax = int(self.ObjectiveValue())
        
        if cmax < self.best_cmax:
            self.best_cmax = cmax
            ns = time.time_ns() - self.start_time_ns
            if self.log_path:
                with open(self.log_path, 'a') as f:
                    f.write(f"{ns} {cmax}\n")

def load_pfssp_instance(filepath):
    with open(filepath, 'r') as f:
        tokens = f.read().split()
    
    iterator = iter(tokens)
    try:
        n_jobs = int(next(iterator))
        n_machines = int(next(iterator))
        
        all_ints = []
        try:
            while True:
                all_ints.append(int(next(iterator)))
        except StopIteration:
            pass
            
        jobs_data = []
        idx = 0
        for j in range(n_jobs):
            job_times = []
            for m in range(n_machines):
                if idx < len(all_ints):
                    job_times.append(all_ints[idx])
                    idx += 1
                else:
                    job_times.append(0)
            jobs_data.append(job_times)
            
        return n_jobs, n_machines, jobs_data
    except Exception as e:
        raise ValueError(f"Error parsing file: {e}")

def solve_pfssp(instance_path, output_path, time_limit_sec, workers=8, log_path=None):
    try:
        n_jobs, n_machines, processing_times = load_pfssp_instance(instance_path)
    except Exception as e:
        print(f"Error loading instance: {e}")
        return

    model = cp_model.CpModel()
    
    horizon = sum(sum(job) for job in processing_times)
    job_at_rank = [model.NewIntVar(0, n_jobs - 1, f'job_at_rank_{k}') for k in range(n_jobs)]
    model.AddAllDifferent(job_at_rank)

    starts = {}
    ends = {}
    
    machine_times_lookup = [[processing_times[j][m] for j in range(n_jobs)] for m in range(n_machines)]

    for k in range(n_jobs):
        for m in range(n_machines):
            dur = model.NewIntVar(0, horizon, f'dur_{k}_{m}')
            model.AddElement(job_at_rank[k], machine_times_lookup[m], dur)
            
            start = model.NewIntVar(0, horizon, f'start_{k}_{m}')
            end = model.NewIntVar(0, horizon, f'end_{k}_{m}')
            
            model.Add(start + dur == end)
            
            starts[(k, m)] = start
            ends[(k, m)] = end

    #constraints
    for k in range(n_jobs):
        for m in range(n_machines):
            # job constraint
            if m > 0:
                model.Add(ends[(k, m-1)] <= starts[(k, m)])
            
            # machine constraint
            if k > 0:
                model.Add(ends[(k-1, m)] <= starts[(k, m)])

    model.Minimize(ends[(n_jobs - 1, n_machines - 1)])

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_sec
    solver.parameters.num_search_workers = workers 
    

    log_path = output_path.replace("_sol.txt", ".log")
    if log_path == output_path: log_path += ".log"
    logger = SolutionLogger(log_path)

    print(f"Solving {n_jobs}x{n_machines}...")
    t_start = time.time_ns()
    
    status = solver.SolveWithSolutionCallback(model, logger)

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        cmax = int(solver.ObjectiveValue())
        print(f"Result: {cmax}; {time.time_ns() - t_start}")
        
        permutation = []
        for k in range(n_jobs):
            job_id = solver.Value(job_at_rank[k])
            permutation.append(str(job_id))
        
        with open(output_path, 'w') as f:
            f.write(f"{cmax}\n")
            f.write(" ".join(permutation) + "\n")
    else:
        print("No solution found")
        with open(output_path, 'w') as f:
            f.write("-1")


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
            print(f"Workers: {workers}")
            
    solve_pfssp(args.instance, args.output, args.time_limit, workers=workers, log_path=args.log)