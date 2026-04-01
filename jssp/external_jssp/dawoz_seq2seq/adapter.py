
import sys
import os
import argparse
import subprocess
import time
import pickle
import torch
import numpy as np

current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

from problem import JSSDataset

def parse_instance(instance_path):
    with open(instance_path, 'r') as f:
        lines = [l.strip() for l in f.readlines() if l.strip()]
    
    header = lines[0].split()
    if len(header) >= 2:
        num_jobs = int(header[0])
        num_machines = int(header[1])
    else:

        for i, l in enumerate(lines):
            parts = l.split()
            if len(parts) == 2 and parts[0].isdigit():
                num_jobs = int(parts[0])
                num_machines = int(parts[1])
                lines = lines[i:]
                break

    
    data = []
    for j in range(num_jobs):
        line = lines[j+1].split()
        pairs = zip(line[0::2], line[1::2])
        for op_idx, (m, d) in enumerate(pairs):
            data.append([j, op_idx, int(m), int(d)])
            
    data_tensor = torch.tensor(data, dtype=torch.float32)
    return num_jobs, num_machines, data_tensor

try:
    from solver_logger import SolverLogger
except ImportError:
    sys.path.append(os.path.join(current_dir, '..'))
    from solver_logger import SolverLogger

def ensure_model(num_jobs, num_machines):
    search_paths = [
        os.path.join(current_dir, "outputs"),
        os.path.join(current_dir, "cache"),
    ]
    
    pattern = f"jss_{num_jobs}_{num_machines}"
    for base in search_paths:
        if os.path.exists(base):
            for root, dirs, files in os.walk(base):
                if pattern in root and "epoch-0.pt" in files:
                    p = os.path.join(root, "epoch-0.pt")
                    return p
    
    print(f"WARNING: No model found for {num_jobs}x{num_machines}")
    return None

def parse_algo_params(algo_name):

    params = {}
    if not algo_name: return params
    
    parts = algo_name.split('_')
    for p in parts:
        if p.startswith('BS') and p[2:].isdigit():
            params['batch_size'] = int(p[2:])
        elif p.startswith('ES') and p[2:].isdigit():
            params['epoch_size'] = int(p[2:])
        elif p.startswith('TRAIN'):
            params['train'] = True
            
    return params

def train_model(num_jobs, num_machines, time_limit, batch_size, epoch_size):
    print(f"[Dawoz Adapter] Training model for {num_jobs}x{num_machines}...")
    train_script = os.path.join(current_dir, "train.py")
    
    
    cmd = [
        sys.executable, train_script,
        "--num_jobs", str(num_jobs),
        "--num_machines", str(num_machines),
        "--batch_size", str(batch_size),
        "--epoch_size", str(epoch_size),
        "--num_epochs", "1", 
        "--no_wandb",
        "--no_progress_bar",
        "--run_name", "benchmark_train"
    ]
    
    
    try:
        subprocess.run(cmd, check=True, cwd=current_dir)
        print("[Dawoz Adapter] Training complete.")
    except subprocess.CalledProcessError as e:
        print(f"[Dawoz Adapter] Training failed: {e}")


def adapter_main(instance_path, output_path, time_limit, algo_name=None, log_path=None):
    logger = SolverLogger(time_limit, log_path)
    start_time = time.time()

    num_jobs, num_machines, data_tensor = parse_instance(instance_path)

    batch_size = 128
    epoch_size = 128
    allow_train = False
    
    if algo_name:
        params = parse_algo_params(algo_name)
        if 'batch_size' in params:
            batch_size = params['batch_size']
        if 'epoch_size' in params:
            epoch_size = params['epoch_size']
        if 'train' in params and params['train']:
            allow_train = True

    model_path = ensure_model(num_jobs, num_machines)
    if not model_path:
        if allow_train:
            train_model(num_jobs, num_machines, time_limit, batch_size, epoch_size)

            model_path = ensure_model(num_jobs, num_machines)
            if not model_path:
                sys.exit(1)
        else:
            sys.exit(1)
    
    dataset = JSSDataset.from_data(num_jobs, num_machines, data_tensor.unsqueeze(0))
    
    temp_dataset_path = os.path.join(current_dir, f"temp_dataset_{int(time.time())}_{num_jobs}_{num_machines}.pkl")
    with open(temp_dataset_path, 'wb') as f:
        pickle.dump(dataset, f)

    batch_size = 128
    epoch_size = 128
    
    if algo_name:
        params = parse_algo_params(algo_name)
        if 'batch_size' in params:
            batch_size = params['batch_size']
            print(f"[OVERRIDE] Batch Size: {batch_size}")
        if 'epoch_size' in params:
            epoch_size = params['epoch_size']
            print(f"[OVERRIDE] Epoch Size: {epoch_size}")

    active_search_script = os.path.join(current_dir, "active_search.py")
    cmd = [
        sys.executable, active_search_script,
        "--dataset", temp_dataset_path,
        "--model", model_path,
        "--num_jobs", str(num_jobs),
        "--num_machines", str(num_machines),
        "--num_epochs", "100000",
        "--epoch_size", str(epoch_size), 
        "--batch_size", str(batch_size),
        "--time_limit", str(time_limit),
        "--output_path", output_path,
        "--no_wandb",
        "--no_progress_bar"
    ]
    
    try:

        subprocess.run(cmd, check=True, cwd=current_dir)

        cost = 0.0
        if os.path.exists(output_path):
            with open(output_path, 'r') as f:
                content = f.read()
                import re
                for line in content.splitlines():
                    if "Average cost:" in line:
                         parts = line.split("Average cost:")
                         val_part = parts[1].strip().split()[0]
                         try:
                             cost = float(val_part)
                             break
                         except:
                             pass

        duration_ns = logger.elapsed_ns()
        print(f"RESULT: {cost}; {duration_ns}")
        logger.log_best(cost)

    finally:
        if os.path.exists(temp_dataset_path):
            os.remove(temp_dataset_path)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--log")
    parser.add_argument("--algo")
    parser.add_argument("--problem")
    parser.add_argument("instance_path")
    parser.add_argument("output_path")
    parser.add_argument("time_limit", type=float)
    
    args = parser.parse_args()
    
    log_path = args.log
    if not log_path:
        log_path = args.output_path.replace("_sol.txt", ".log") if args.output_path.endswith("_sol.txt") else args.output_path + ".log"
    
    adapter_main(args.instance_path, args.output_path, args.time_limit, algo_name=args.algo, log_path=log_path)
