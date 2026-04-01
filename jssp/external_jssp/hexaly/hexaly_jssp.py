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
    hexaly_root = os.environ.get("HEXALY_HOME")
    if not hexaly_root:
        print("Error: Hexaly not found")
        sys.exit(1)

    bin_path = os.path.join(hexaly_root, "bin")
    python_path = os.path.join(bin_path, "python")
    
    sys.path.append(python_path)
    
    if hasattr(os, "add_dll_directory") and os.path.isdir(bin_path):
        os.add_dll_directory(bin_path)
    
    os.environ["PATH"] = bin_path + os.pathsep + os.environ["PATH"]

    try:
        import hexaly.optimizer
    except ImportError as e:
        print(f"Error: Hexaly module could not be imported. Details: {e}")
        sys.exit(1)

def read_instance(filename):
    with open(filename, 'r') as f:
         tokens = f.read().split()
    
    if not tokens: return None
    
    nb_jobs = int(tokens[0])
    nb_machines = int(tokens[1])
    
    
    processing_time = [[0] * nb_machines for _ in range(nb_jobs)]
    machine_order = [[0] * nb_machines for _ in range(nb_jobs)]
    

    is_interleaved = False
    if len(data_tokens) >= 2 * nb_machines:
        machines_sample = [int(data_tokens[i]) for i in range(0, 2 * nb_machines, 2)]
        if all(0 <= m <= nb_machines for m in machines_sample):
             is_interleaved = True

    if is_interleaved:
        for j in range(nb_jobs):
            for k in range(nb_machines):
                m_id = int(data_tokens[j * 2 * nb_machines + k * 2])
                duration = int(data_tokens[j * 2 * nb_machines + k * 2 + 1])
                if m_id >= nb_machines: m_id -= 1
                machine_order[j][k] = m_id
                processing_time[j][m_id] = duration
    else:
        for j in range(nb_jobs):
            for k in range(nb_machines):
                processing_time[j][k] = int(data_tokens[j * nb_machines + k])
        offset = nb_jobs * nb_machines
        for j in range(nb_jobs):
            for k in range(nb_machines):
                m_id = int(data_tokens[offset + j * nb_machines + k])
                pass
        
        max_m = max(int(data_tokens[offset + i]) for i in range(nb_jobs * nb_machines))
        shift = 1 if max_m == nb_machines else 0
        
        for j in range(nb_jobs):
            for k in range(nb_machines):
                m_id = int(data_tokens[offset + j * nb_machines + k]) - shift
                machine_order[j][k] = m_id
                duration = processing_time[j][k]
        actual_processing_time = [[0] * nb_machines for _ in range(nb_jobs)]
        for j in range(nb_jobs):
            for k in range(nb_machines):
                m_id = machine_order[j][k]
                actual_processing_time[j][m_id] = processing_time[j][k]
        processing_time = actual_processing_time

    max_end = sum(sum(row) for row in processing_time) * 2

    return nb_jobs, nb_machines, processing_time, machine_order, max_end

def main(instance_file, output_file, time_limit, log_path=None):
    nb_jobs, nb_machines, processing_time, machine_order, max_end = read_instance(instance_file)

    with hexaly.optimizer.HexalyOptimizer() as optimizer:
        model = optimizer.model
        tasks = [[model.interval(0, max_end) for m in range(nb_machines)]
                 for j in range(nb_jobs)]

        for j in range(nb_jobs):
            for m in range(nb_machines):
                model.constraint(model.length(tasks[j][m]) == processing_time[j][m])

        task_array = model.array(tasks)

        for j in range(nb_jobs):
            for k in range(nb_machines - 1):
                model.constraint(tasks[j][machine_order[j][k]] < tasks[j][machine_order[j][k + 1]])

        jobs_order = [model.list(nb_jobs) for m in range(nb_machines)]
        for m in range(nb_machines):
            sequence = jobs_order[m]
            model.constraint(model.count(sequence) == nb_jobs)
            sequence_lambda = model.lambda_function(
                lambda i: model.at(task_array, sequence[i], m) < model.at(task_array, sequence[i + 1], m))
            model.constraint(model.and_(model.range(0, nb_jobs - 1), sequence_lambda))

        makespan = model.max([model.end(tasks[j][machine_order[j][nb_machines - 1]])
                             for j in range(nb_jobs)])
        model.minimize(makespan)
        model.close()

        optimizer.param.time_limit = int(time_limit)
        optimizer.param.verbosity = 0
        start_time_ns = time.time_ns()
        best_val = float('inf')
        log_file_handle = open(log_path, 'w') if log_path else None

        def log_callback(optimizer, callback_type):
            nonlocal best_val
            status = optimizer.solution.get_status()
            if status != hexaly.optimizer.HxSolutionStatus.FEASIBLE and \
               status != hexaly.optimizer.HxSolutionStatus.OPTIMAL:
                return
                
            val = int(optimizer.solution.get_value(makespan))
            
            if val < best_val:
                best_val = val
                elapsed = time.time_ns() - start_time_ns
                msg = f"{elapsed} {val}"
                print(msg)
                if log_file_handle:
                    log_file_handle.write(msg + "\n")
                    log_file_handle.flush()
        
        optimizer.add_callback(hexaly.optimizer.HxCallbackType.TIME_TICKED, log_callback)
        optimizer.add_callback(hexaly.optimizer.HxCallbackType.ITERATION_TICKED, log_callback)

        optimizer.solve()
        
        if log_file_handle:
            log_file_handle.close()

        if output_file != None:
            sol = optimizer.solution
            if sol.get_status() == hexaly.optimizer.HxSolutionStatus.INCONSISTENT:
                 print("RESULT: 1000000000; 1000000000")
                 return

            final_makespan = int(sol.get_value(makespan))
            start_matrix = [[0] * nb_machines for _ in range(nb_jobs)]
            for j in range(nb_jobs):
                for m in range(nb_machines):
                    interval_val = sol.get_value(tasks[j][m])
                    start_matrix[j][m] = interval_val.start()

            with open(output_file, "w") as f:
                f.write(f"{final_makespan}\n")
                for j in range(nb_jobs):
                     row_starts = []
                     for k in range(nb_machines):
                         m_id = machine_order[j][k]
                         row_starts.append(start_matrix[j][m_id])
                     f.write(" ".join(map(str, row_starts)) + "\n")

            duration_ns = int(optimizer.statistics.running_time * 1e9)
            print(f"RESULT: {final_makespan}; {duration_ns}")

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
    main(args.instance_path, args.output_path, args.time_limit, log_path=args.log)
