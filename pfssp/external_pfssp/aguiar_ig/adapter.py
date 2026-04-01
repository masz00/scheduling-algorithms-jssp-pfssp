import sys
import os
import time
import numpy as np

current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(current_dir, "src"))

from iterated_greedy import IteratedGreedy
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from solver_logger import SolverLogger

def parse_taillard_pfssp(file_path):
    with open(file_path, 'r') as f:
        # Read all numbers
        lines = f.read().split()
    
    iterator = iter(lines)
    try:
        n_jobs = int(next(iterator))
        n_machines = int(next(iterator))
    except StopIteration:
        return np.array([[]])

    all_vals = []
    for val in iterator:
        all_vals.append(int(val))
    matrix = np.array(all_vals, dtype=np.int32)
    
    if len(matrix) == n_jobs * n_machines:
        matrix = matrix.reshape((n_jobs, n_machines))
    else:
        try:
           matrix = matrix.reshape((n_jobs, n_machines))
        except:
            print(f"Error reshaping: got {len(matrix)}, expected {n_jobs}*{n_machines}")
            raise
            
    return matrix

def parse_algo_params(algo_name):
    params = {}
    if not algo_name: return params
    
    parts = algo_name.split('_')
    for p in parts:
        if p.startswith('T'):
            try: params['temp'] = float(p[1:])
            except: pass
        elif p.startswith('D') and p[1:].isdigit():
            params['destruct'] = int(p[1:])
    return params

def solve_ig(instance_path, output_path, time_limit, log_path, algo_name=None):
    logger = SolverLogger(time_limit, log_path)
    matrix = parse_taillard_pfssp(instance_path)
    
    
    solver = IteratedGreedy(matrix)
    
    if algo_name:
        params = parse_algo_params(algo_name)
        if 'temp' in params:
            solver.temperature_param = params['temp']
            print(f"[OVERRIDE] Temp: {solver.temperature_param}")
        if 'destruct' in params:
            solver.num_jobs_remove = params['destruct']
            print(f"[OVERRIDE] Destruct: {solver.num_jobs_remove}")
    
    start_time = time.time()
    
    solver.run(time_limit * 1000, logger=logger)
    duration_ms = (time.time() - start_time) * 1000
    
    best_cmax = int(solver.best_solution.makespan)
    best_seq = [j-1 for j in solver.best_solution.sequence]
    
    duration_ns = int(duration_ms * 1_000_000)
    logger.log_best(best_cmax)
    print(f"RESULT: {best_cmax}; {duration_ns}")

    with open(output_path, 'w') as f:
        f.write(f"{best_cmax}\n")
        f.write(" ".join(map(str, best_seq)) + "\n")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--problem", default="pfssp")
    parser.add_argument("--algo", default="ig_js_aguiar")
    parser.add_argument("instance_path")
    parser.add_argument("output_path")
    parser.add_argument("time_limit", type=float)
    parser.add_argument("--log")
    parser.add_argument("--seed", type=int)
    
    args = parser.parse_args()
    
    if args.output_path.endswith("_sol.txt"):
        log_path = args.output_path.replace("_sol.txt", ".log")
    else:
        log_path = args.output_path + ".log"
        
    solve_ig(args.instance_path, args.output_path, args.time_limit, log_path, algo_name=args.algo)
