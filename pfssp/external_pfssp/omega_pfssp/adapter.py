import sys
import os
import time
import argparse
import numpy as np

# Add shared logger to path
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(current_dir, '..'))
from solver_logger import SolverLogger
print(f"DEBUG: Imported SolverLogger from {SolverLogger.__module__}")
import inspect
print(f"DEBUG: SolverLogger file: {inspect.getfile(SolverLogger)}")

from flowshop import Flowshop

def parse_taillard_pfssp(filename):
    with open(filename, 'r') as f:
        lines = f.read().splitlines()
    
    data = [l.strip() for l in lines if l.strip() and not l.startswith('number')]
    
    if not data: return None
    
    header = data[0].split()
    nb_jobs = int(header[0])
    nb_machines = int(header[1])

    
    times = []
    for i in range(1, len(data)):
        row = list(map(int, data[i].split()))
        if len(row) == nb_machines:
            times.append(row)
            
    if len(times) != nb_jobs:
        # Fallback if the format is different (e.g. all values in one block)
        all_vals = []
        for d in data[1:]:
            all_vals.extend(list(map(int, d.split())))
        
        if len(all_vals) >= nb_jobs * nb_machines:
            # Reshape
            arr = np.array(all_vals[:nb_jobs * nb_machines]).reshape(nb_jobs, nb_machines)
            times = arr.tolist()
        else:
            return None

    # Flowshop class expects data as (nb_machines x nb_jobs)
    times_matrix = np.array(times).T.tolist()
    
    return times_matrix, nb_jobs, nb_machines


def parse_algo_params(algo_name):
    params = {}
    if not algo_name: return params
    
    parts = algo_name.split('_')
    for p in parts:
        # GA Params
        if p.startswith('P') and p[1:].isdigit():
            params['pop_size'] = int(p[1:])
        elif p.startswith('I') and p[1:].isdigit():
            params['iters'] = int(p[1:])
        elif p.startswith('PC'):
            try: params['p_crossover'] = float(p[2:])
            except: pass
        elif p.startswith('PM'):
            try: params['p_mutation'] = float(p[2:])
            except: pass
            
        # SA Params
        elif p.startswith('TI'):
            try: params['temp_init'] = float(p[2:])
            except: pass
        elif p.startswith('TF'):
            try: params['temp_final'] = float(p[2:])
            except: pass
        elif p.startswith('A'):
            try: params['alpha'] = float(p[1:])
            except: pass
            
    return params

def solve(instance_path, output_path, time_limit, algorithm_name, log_path=None):

    start_time = time.time()
    logger = SolverLogger(time_limit, log_path)

    parsed = parse_taillard_pfssp(instance_path)
    if not parsed:
        print("Error parsing instance.")
        return
    
    data, n_jobs, n_machines = parsed
    
    fs = Flowshop(data, n_machines, n_jobs)
    
    ga_params = {'population_number': 50, 'it_number': 100000, 'p_crossover': 1.0, 'p_mutation': 1.0}
    sa_params = {'Ti': 1000, 'Tf': 1, 'alpha': 0.9999} 
    params = parse_algo_params(algorithm_name)
    if params:
        if 'pop_size' in params: ga_params['population_number'] = params['pop_size']
        if 'iters' in params: ga_params['it_number'] = params['iters']
        if 'p_crossover' in params: ga_params['p_crossover'] = params['p_crossover']
        if 'p_mutation' in params: ga_params['p_mutation'] = params['p_mutation']
        
        if 'temp_init' in params: sa_params['Ti'] = params['temp_init']
        if 'temp_final' in params: sa_params['Tf'] = params['temp_final']
        if 'alpha' in params: sa_params['alpha'] = params['alpha']
        
        print(f"[OVERRIDE] Params: {params}")
    
    seq = []
    cmax = float('inf')
    
    if "omega_neh" in algorithm_name:
        seq, schedules, cmax, t_t = fs.neh_heuristic()
        logger.log_best(cmax)
        
    elif "omega_ga" in algorithm_name:
        seq, schedules, cmax, t_t = fs.genetic_algorithm(
            population_number=ga_params['population_number'], 
            it_number=ga_params['it_number'],
            p_crossover=ga_params['p_crossover'],
            p_mutation=ga_params['p_mutation'],
            nograph=True,
            logger=logger
        )
        logger.log_best(cmax)
        
    elif "omega_sa" in algorithm_name:
        seq, schedules, cmax, t_t = fs.simulated_annealing(
            Ti=sa_params['Ti'], 
            Tf=sa_params['Tf'], 
            alpha=sa_params['alpha'],
            logger=logger
        )
        logger.log_best(cmax)
        
    else:
        print(f"Unknown algorithm: {algorithm_name}")
        return

    duration_ns = logger.elapsed_ns()
    print(f"RESULT: {cmax}; {duration_ns}")

    with open(output_path, 'w') as f:
        f.write(f"{int(cmax)}\n")
        f.write(" ".join(map(lambda x: str(x), seq)) + "\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--problem", help="Problem type")
    parser.add_argument("--algo", help="Algorithm name")
    parser.add_argument("instance_path")
    parser.add_argument("output_path")
    parser.add_argument("time_limit", type=float)
    parser.add_argument("--log")
    parser.add_argument("--seed", type=int, help="Random seed")
    
    args = parser.parse_args()
    
    if args.output_path.endswith("_sol.txt"):
        log_path = args.output_path.replace("_sol.txt", ".log")
    else:
        log_path = args.output_path + ".log"
        
    if args.seed is not None:
        import random
        random.seed(args.seed)
        np.random.seed(args.seed)
    
    try:
        solve(args.instance_path, args.output_path, args.time_limit, args.algo, log_path)
    except Exception as e:
        print(f"Exception: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
