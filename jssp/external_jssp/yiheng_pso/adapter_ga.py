import sys
import os
import argparse
import time
import numpy as np

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from solver_logger import SolverLogger

sys.path.append(os.path.dirname(__file__))
from ga_solver import GASolver

def parse_algo_params(algo_name):
    params = {}
    if not algo_name: return params
    
    parts = algo_name.split('_')
    for p in parts:
        if p.startswith('P') and p[1:].isdigit():
            params['population'] = int(p[1:])
        elif p.startswith('C') and p[1:].replace('.','').isdigit():
             try: params['crossover'] = float(p[1:])
             except: pass
        elif p.startswith('M') and p[1:].replace('.','').isdigit():
             try: params['mutation'] = float(p[1:])
             except: pass
        elif p.startswith('S') and p[1:].replace('.','').isdigit():
             try: params['selection'] = float(p[1:])
             except: pass
            
    return params

def parse_taillard_to_yiheng_json(instance_path):
    with open(instance_path, 'r') as f:
        lines = [l.strip() for l in f.readlines() if l.strip() and not l.startswith('#')]
        
    header = lines[0].split()
    n_jobs = int(header[0])
    n_machines = int(header[1])
    
    data = {"partnum": n_jobs, "machinenum": n_machines}
    
    first_line_nums = list(map(int, lines[1].split()))
    jobs_ops = []
    
    if len(first_line_nums) == 2 * n_machines:
        for i in range(n_jobs):
            line_idx = i + 1
            row = list(map(int, lines[line_idx].split()))
            ops = []
            for k in range(0, len(row), 2):
                ops.append([[row[k], row[k+1]]])
            jobs_ops.append(ops)
    else:
        times = []
        machines = []
        for i in range(1, n_jobs + 1):
            times.append(list(map(int, lines[i].split())))
        for i in range(n_jobs + 1, 2 * n_jobs + 1):
            machines.append(list(map(int, lines[i].split())))
            
        for i in range(n_jobs):
            ops = []
            for j in range(n_machines):
                ops.append([[machines[i][j], times[i][j]]])
            jobs_ops.append(ops)
            
    for j_idx, ops in enumerate(jobs_ops):
        job_dict = {}
        for op_idx, options in enumerate(ops):
            job_dict[str(op_idx)] = options
        data[str(j_idx)] = job_dict
            
    return data

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("instance_path")
    parser.add_argument("output_path")
    parser.add_argument("time_limit", type=float)
    parser.add_argument("--algo")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--log")
    
    parser.add_argument("--problem", help=argparse.SUPPRESS)
    parser.add_argument("--limit", help=argparse.SUPPRESS)
    
    args = parser.parse_args()
    
    data = parse_taillard_to_yiheng_json(args.instance_path)
    n_jobs = int(data['partnum'])
    n_machines = int(data['machinenum'])
    
    solver_args = {
        'jobnum': n_jobs,
        'machinenum': n_machines,
        'use_critical_path': True,
        'population': 30,
        'crossover': 0.8,
        'mutation': 0.1,
        'selection': 0.2,
        'iteration': 200000
    }
    
    if args.algo:
        solver_args.update(parse_algo_params(args.algo))
        
    np.random.seed(args.seed)
    
    logger = SolverLogger(args.time_limit, args.log)
    solver = GASolver(**solver_args)
    
    best_pos, best_cmax, best_operations = solver.solve(data, logger=logger)
    
    if best_operations is None:
        best_operations = {}
    
    duration_ns = logger.elapsed_ns()
    cmax = int(best_cmax) if best_cmax else 99999999
    

    start_times = {} 
    for m_id, ops in best_operations.items():
        for op in ops:
            j_id, p_id, s_time, e_time = op
            if j_id not in start_times: start_times[j_id] = {}
            start_times[j_id][p_id] = int(s_time)

    with open(args.output_path, 'w') as f:
        f.write(f"{cmax}\n")
        for j in range(n_jobs):
            row = []
            j_ops = start_times.get(j, {})
            for m in range(n_machines):
                row.append(str(j_ops.get(m, 0)))
            f.write(" ".join(row) + "\n")
            
    print(f"RESULT: {cmax}; {duration_ns}")

if __name__ == "__main__":
    main()
