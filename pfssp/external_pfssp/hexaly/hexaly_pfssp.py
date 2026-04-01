import sys
import os
import argparse
import time

current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(current_dir))))
d = current_dir
while d != os.path.dirname(d):
    env_path = os.path.join(d, ".env")
    if os.path.isfile(env_path):
        with open(env_path, "r") as f:
            for line in f:
                if line.strip().startswith("HEXALY_HOME="):
                    os.environ["HEXALY_HOME"] = line.strip().split("=", 1)[1].strip()
        break
    d = os.path.dirname(d)

try:
    import hexaly.optimizer
except ImportError:
    import os
    if "HEXALY_HOME" in os.environ:
        sys.path.append(os.path.join(os.environ["HEXALY_HOME"], "bin", "python"))
        os.add_dll_directory(os.path.join(os.environ["HEXALY_HOME"], "bin"))
    import hexaly.optimizer

def load_pfssp_instance_robust(instance_path):
    with open(instance_path, 'r') as f:
        content = f.read()
        
    tokens = content.split()
    iterator = iter(tokens)
    
    def next_int():
        while True:
            t = next(iterator)
            if t.lower() in ['job', 'machine', 'processing', 'times', 'number', 'of', 'instances', 'seed', 'upper', 'lower', 'bound']:
                continue
            if t.replace('.', '', 1).isdigit() or (t.startswith('-') and t[1:].isdigit()):
                return int(float(t))
    
    try:
        n_jobs = next_int()
        n_machines = next_int()
        
        processing_times = []
        for j in range(n_jobs):
            job_row = []
            for m in range(n_machines):
                job_row.append(next_int())
            processing_times.append(job_row)
            
        return n_jobs, n_machines, processing_times
        
    except StopIteration:
        raise ValueError("Unexpected end of file during parsing")
    except Exception as e:
        raise ValueError(f"Parsing error: {e}")

def solve_pfssp(instance_path, output_path, time_limit, log_path=None):
    try:
        n_jobs, n_machines, jobs_times = load_pfssp_instance_robust(instance_path)
    except Exception as e:
        print(f"Error loading instance: {e}")
        return

    with hexaly.optimizer.HexalyOptimizer() as optimizer:
        model = optimizer.model

        jobs = model.list(n_jobs)
        model.constraint(model.count(jobs) == n_jobs)

        T_arrays = []
        for m in range(n_machines):
            col = [jobs_times[j][m] for j in range(n_jobs)]
            T_arrays.append(model.array(col))

        C = [[None] * n_machines for _ in range(n_jobs)]
        
        job_idx_0 = model.at(jobs, 0)
        C[0][0] = model.at(T_arrays[0], job_idx_0)
        
        for m in range(1, n_machines):
            C[0][m] = C[0][m-1] + model.at(T_arrays[m], job_idx_0)
            
        for k in range(1, n_jobs):
            job_idx_k = model.at(jobs, k)
            C[k][0] = C[k-1][0] + model.at(T_arrays[0], job_idx_k)
            for m in range(1, n_machines):
                start_time = model.max(C[k-1][m], C[k][m-1])
                C[k][m] = start_time + model.at(T_arrays[m], job_idx_k)
        
        cmax_expr = C[n_jobs-1][n_machines-1]
        
        model.minimize(cmax_expr)
        model.close()
        
        optimizer.param.time_limit = int(time_limit)
        optimizer.param.verbosity = 0

        start_time_ns = time.time_ns()
        best_val = float('inf')
        
        def log_callback(optimizer, callback_type):
            nonlocal best_val
            if optimizer.solution.get_status() == hexaly.optimizer.HxSolutionStatus.INCONSISTENT:
                return
            
            val = int(optimizer.solution.get_value(cmax_expr))
            
            if val < best_val:
                best_val = val
                current_time = time.time_ns()
                elapsed = current_time - start_time_ns
                print(f"{elapsed} {val}")

        optimizer.add_callback(hexaly.optimizer.HxCallbackType.TIME_TICKED, log_callback)
        optimizer.add_callback(hexaly.optimizer.HxCallbackType.ITERATION_TICKED, log_callback)

        optimizer.solve()
        
        sol = optimizer.solution
        if sol.get_status() == hexaly.optimizer.HxSolutionStatus.INCONSISTENT:
             print("RESULT: 1000000000; 1000000000")
             return

        best_cmax = sol.get_value(cmax_expr)
        job_seq_collection = sol.get_value(jobs)
        perm = list(job_seq_collection)
        
        with open(output_path, 'w') as f:
            f.write(f"{int(best_cmax)}\n")
            f.write(" ".join(map(str, perm)) + "\n")
            
        duration_ns = int(optimizer.statistics.running_time * 1e9)
        print(f"RESULT: {int(best_cmax)}; {duration_ns}")

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('instance_path')
    parser.add_argument('output_path')
    parser.add_argument('time_limit', type=float)
    parser.add_argument('--log', default=None)
    parser.add_argument('--algo', help=argparse.SUPPRESS)
    parser.add_argument('--seed', help=argparse.SUPPRESS)
    parser.add_argument('--problem', help=argparse.SUPPRESS)
    parser.add_argument('--limit', help=argparse.SUPPRESS)
    
    args = parser.parse_args()
    solve_pfssp(args.instance_path, args.output_path, args.time_limit, args.log)
