import sys
import os
import argparse
import random
import time

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from solver_logger import SolverLogger

sys.path.append(os.path.dirname(__file__))
import planner
import searcher
import scheduler
from operation import Operation
from neighbourhood import generate_neighbour

GLOBAL_PARAMS = {}

def apply_params():
    if 'recency_memory' in GLOBAL_PARAMS:
        searcher.RECENCY_MEMORY = GLOBAL_PARAMS['recency_memory']
    if 'frequency_memory' in GLOBAL_PARAMS:
        searcher.FREQUENCY_MEMORY = GLOBAL_PARAMS['frequency_memory']

_LOGGER = None

def clean_tabu_search(plan):
    schedule = scheduler.realize_plan(plan)
    best_schedule = schedule
    best_time = schedule['time']
    
    if _LOGGER: _LOGGER.log_best(best_time)

    NO_IMPROVE_MAX = GLOBAL_PARAMS.get('no_improve_max', 12)
    jobs = plan['jobs']
    steps = plan['steps']
    
    searcher.RECENCY_MEMORY = GLOBAL_PARAMS.get('recency_memory', plan['machines'] * 0.5)
    searcher.FREQUENCY_MEMORY = GLOBAL_PARAMS.get('frequency_memory', plan['machines'] * 2)
        
    FREQUENCY_INFLUENCE = searcher.FREQUENCY_INFLUENCE
    if FREQUENCY_INFLUENCE == 0:
         FREQUENCY_INFLUENCE = round((0.3 * (jobs * steps)**0.5), 2)

    no_improve = 0
    tabus = {}
    frequencies = {}
    iteration = 0
    machines = plan['machines']

    while no_improve < NO_IMPROVE_MAX:
        if _LOGGER and _LOGGER.is_time_out(): break
        
        candidate_best_time = -1
        candidate_best_sched = None
        candidate_swap = None
        
        for m in range(machines):
            if _LOGGER and _LOGGER.is_time_out(): break
            
            for i in range(len(plan[m])-1):
                neighbourrange = [i+1] if no_improve < 6 else range(i+1, len(plan[m]))
                
                for j in neighbourrange:
                    neighbor_plan = generate_neighbour(plan, m, i, j)
                    if not neighbor_plan: continue
                    
                    sched = scheduler.realize_plan(neighbor_plan)
                    if sched['time'] <= 0: continue
                    
                    penalty = 0
                    if m in frequencies:
                        penalty += len(frequencies[m])
                    penalty *= (FREQUENCY_INFLUENCE + no_improve)
                    
                    cost = sched['time'] + penalty
                    
                    is_tabu = (m in tabus)
                    if is_tabu:
                        if cost >= best_time: continue 
                             
                    if candidate_best_time == -1 or cost < candidate_best_time:
                        candidate_best_time = cost
                        candidate_best_sched = sched
                        candidate_swap = (m, i, j)

        if _LOGGER and _LOGGER.is_time_out(): break
        
        if candidate_best_time == -1: break
            
        plan = generate_neighbour(plan, candidate_swap[0], candidate_swap[1], candidate_swap[2])
        current_time = candidate_best_sched['time']
        
        if current_time < best_time:
            best_time = current_time
            best_schedule = candidate_best_sched
            no_improve = 0
            if _LOGGER: _LOGGER.log_best(best_time)
        else:
            no_improve += 1
            
        machine = candidate_swap[0]
        for m_key in list(tabus):
             if tabus[m_key] > 1: tabus[m_key] -= 1
             else: del tabus[m_key]
             
        tabus[machine] = searcher.RECENCY_MEMORY
        
        iteration += 1
        if machine not in frequencies: frequencies[machine] = []
        frequencies[machine].append(iteration)
        
        for m_key in frequencies:
             while frequencies[m_key] and (iteration - frequencies[m_key][0] > searcher.FREQUENCY_MEMORY):
                 frequencies[m_key].pop(0)

    return best_schedule

def parse_instance(filepath):
    with open(filepath, 'r') as f:
        lines = [l.strip() for l in f.readlines() if l.strip() and not l.startswith("#")]
        
    header = lines[0].split()
    n_jobs = int(header[0])
    n_machines = int(header[1])
    
    plan = {'jobs': n_jobs, 'machines': n_machines, 'steps': n_machines}
    for m in range(n_machines): plan[m] = []
    
    job_lines = lines[1:]
    for j in range(n_jobs):
        parts = list(map(int, job_lines[j].split()))
        for k in range(0, len(parts), 2):
            m_id = parts[k]
            duration = parts[k+1]
            step = k // 2
            plan[m_id].append(Operation(j, step, duration, m_id))
            
    return plan

def parse_args(algo_str):
    params = {}
    if not algo_str: return params
    parts = algo_str.split('_')
    for p in parts:
        if p.startswith('T') and p[1:].isdigit():
            params['recency_memory'] = int(p[1:])
        elif p.startswith('F') and p[1:].isdigit():
            params['frequency_memory'] = int(p[1:])
        elif p.startswith('R') and p[1:].isdigit():
            params['no_improve_max'] = int(p[1:])
    return params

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
    
    GLOBAL_PARAMS.update(parse_args(args.algo))
    random.seed(args.seed)
    
    plan = parse_instance(args.instance_path)
    current_plan = planner.random_plan(plan)
    
    global _LOGGER
    _LOGGER = SolverLogger(args.time_limit, args.log)
    
    best_schedule = clean_tabu_search(current_plan)
    
    cmax = int(best_schedule['time'])
    duration_ns = _LOGGER.elapsed_ns()
    
    job_starts = {}
    
    for m in range(plan['machines']):
        for item in best_schedule[m]:
            op, start, end = item
            if op.job not in job_starts: job_starts[op.job] = {}
            job_starts[op.job][op.step] = int(start)
            
    with open(args.output_path, 'w') as f:
        f.write(f"{cmax}\n")
        for j in range(plan['jobs']):
            starts = [str(job_starts[j][s]) for s in range(plan['machines'])]
            f.write(" ".join(starts) + "\n")
            
    print(f"RESULT: {cmax}; {duration_ns}")

if __name__ == "__main__":
    main()
