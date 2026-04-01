import argparse
import os
import sys
import time
import numpy as np

current_dir = os.path.dirname(os.path.abspath(__file__))
python_src = os.path.join(current_dir, 'per_jsp', 'python')
if os.path.exists(python_src):
    sys.path.append(python_src)
else:
    print(f"Error: Python source not found at {python_src}")

root_path = os.path.join(current_dir, '..')
sys.path.append(root_path)

try:
    from solver_logger import SolverLogger
except ImportError:
    print("Error: SolverLogger not found")
    sys.exit(1)

try:
    from per_jsp.environment.job_shop_environment import JobShopEnvironment
    from per_jsp.environment.job_shop_taillard_generator import TaillardJobShopGenerator
    from per_jsp.algorithms.q_learning import QLearningScheduler
except ImportError as e:
    print(f"Error importing CAIR core: {e}")
    sys.exit(1)

def parse_algo_params(algo_name):
    # Format: cair_A0.1_G0.9_E0.1_I100
    params = {
        'learning_rate': 0.1,
        'discount_factor': 0.9,
        'exploration_rate': 0.1,
        'episodes': 100
    }
    if not algo_name: return params
    
    parts = algo_name.split('_')
    for p in parts:
        if p.startswith('A'):
            try: params['learning_rate'] = float(p[1:])
            except: pass
        elif p.startswith('G'):
            try: params['discount_factor'] = float(p[1:])
            except: pass
        elif p.startswith('E'):
            try: params['exploration_rate'] = float(p[1:])
            except: pass
        elif p.startswith('I') and p[1:].isdigit():
            params['episodes'] = int(p[1:])
            
    return params

def solve(instance_path, output_path, time_limit, log_path=None, algo_name=None):
    logger = SolverLogger(time_limit, log_path)
    
    try:
        jobs, _ = TaillardJobShopGenerator.load_problem(instance_path)
        env = JobShopEnvironment(jobs)
    except Exception as e:
        print(f"Error loading instance: {e}")
        sys.exit(1)

    params = parse_algo_params(algo_name)
    
    solver = QLearningScheduler(
        learning_rate=params['learning_rate'],
        discount_factor=params['discount_factor'],
        exploration_rate=params['exploration_rate'],
        episodes=params['episodes']
    )

    best_cmax = float('inf')
    best_schedule_data = None
    chunk_size = min(10, params['episodes'])
    solver.episodes = chunk_size
    

    while not logger.is_time_out():

        solver.solve(env)
        
        curr_cmax = env.total_time
        if curr_cmax < best_cmax:
            best_cmax = curr_cmax
            logger.log_best(best_cmax)
            best_schedule_data = []
            starts_map = {}
            for entry in env.schedule_entries:
                starts_map[(entry.job, entry.operation)] = entry.start
            
            best_schedule_data = []
            for j in range(len(env.jobs)):
                line = []
                for o in range(len(env.jobs[j].operations)):
                    line.append(str(int(starts_map.get((j, o), 0))))
                best_schedule_data.append(" ".join(line))

    if best_schedule_data:
        output_lines = [str(int(best_cmax))] + best_schedule_data
        with open(output_path, 'w') as f:
            f.write("\n".join(output_lines))
            
    print(f"RESULT: {best_cmax}; {logger.elapsed_ns()}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("instance_path")
    parser.add_argument("output_path")
    parser.add_argument("time_limit", type=float)
    parser.add_argument("--algo")
    parser.add_argument("--log")
    
    parser.add_argument("--limit", help=argparse.SUPPRESS)
    parser.add_argument("--problem", help=argparse.SUPPRESS)
    parser.add_argument("--seed", help=argparse.SUPPRESS)
    
    args = parser.parse_args()
    solve(args.instance_path, args.output_path, args.time_limit, args.log, args.algo)
