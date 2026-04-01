
import sys
import os
import torch
import numpy as np
import time
import argparse
from types import SimpleNamespace
from scipy.spatial.distance import pdist, squareform

current_dir = os.path.dirname(os.path.abspath(__file__))
learning_pfss_path = os.path.join(current_dir, 'learning-pfss')
sys.path.append(learning_pfss_path)
try:
    sys.path.append(os.path.join(current_dir, '..'))
    from solver_logger import SolverLogger
except ImportError:
    print("Warning: SolverLogger not found.")
    SolverLogger = None
from nets.attention_model import AttentionModel
from nets.encoders.gnn_encoder import GNNEncoder
from problems.tsp.problem_tsp import TSPSL

def parse_taillard(instance_path):
    try:
        with open(instance_path, 'r') as f:
            content = f.read()
        
        # Read all integers
        all_nums = list(map(int, content.split()))
        
        if len(all_nums) < 2:
            return None, 0, 0
            
        n_jobs = all_nums[0]
        n_machines = all_nums[1]
        
        data = all_nums[2:]
        
        if len(data) != n_jobs * n_machines:
            if len(data) > n_jobs * n_machines:
                data = data[:n_jobs*n_machines]
            else:
                print(f"Error: fast parse expected {n_jobs*n_machines} ints, got {len(data)}")
                return None, 0, 0
        
        matrix = np.array(data).reshape((n_jobs, n_machines))
        
        
        return matrix, n_jobs, n_machines
        
    except Exception as e:
        print(f"Error parsing instance: {e}")
        return None, 0, 0

def nearest_neighbor_graph(nodes, neighbors, knn_strat):
    num_nodes = len(nodes)
    if knn_strat == 'percentage':
        neighbors = int(num_nodes * neighbors)
    
    if neighbors >= num_nodes-1 or neighbors == -1:
        W = np.zeros((num_nodes, num_nodes))
    else:
        W_val = squareform(pdist(nodes, metric='euclidean'))
        W = np.ones((num_nodes, num_nodes))
        
        knns = np.argpartition(W_val, kth=neighbors, axis=-1)[:, neighbors::-1]
        for idx in range(num_nodes):
            W[idx][knns[idx]] = 0
            
    np.fill_diagonal(W, 1)
    return W

def load_checkpoint(checkpoint_path):
    return torch.load(checkpoint_path, map_location=lambda storage, loc: storage)


def parse_algo_params(algo_name):
    params = {}
    if not algo_name: return params
    
    parts = algo_name.split('_')
    for p in parts:
        if p.startswith('N'): 
            try: params['neighbors'] = float(p[1:])
            except: pass
    return params

def solve(instance_path, output_path, time_limit, model_path, algo_name=None, log_path=None):
    start_time = time.time()
    if SolverLogger:
        logger = SolverLogger(time_limit, log_path) 
    else:
        logger = None

    matrix, n_jobs, n_machines = parse_taillard(instance_path)
    if matrix is None:
        return
    norm_factor = 50.0
    nodes = matrix / norm_factor
    nodes = torch.FloatTensor(nodes).unsqueeze(0) # (1, 20, 5)
    
    neighbors = 0.2
    
    if algo_name:
        params = parse_algo_params(algo_name)
        if 'neighbors' in params:
            neighbors = params['neighbors']
            print(f"[OVERRIDE] Neighbors: {neighbors}")

    knn_strat = 'percentage'
    graph = nearest_neighbor_graph(nodes[0].numpy(), neighbors, knn_strat)
    graph = torch.tensor(graph > 0, dtype=torch.bool).unsqueeze(0) 
    
    if n_machines != 5:
        if logger: logger.log_best(-1)
        print(f"Error: Model trained for 5 machines, instance has {n_machines}. INCOMPATIBLE_DIMENSIONS")
        return
    
    model = AttentionModel(
        problem=TSPSL,
        machine=5, 
        embedding_dim=128,
        encoder_class=GNNEncoder,
        n_encode_layers=3,
        n_heads=8,
        aggregation="max", 
        aggregation_graph="mean",
        normalization="batch", 
        learn_norm=True,
        track_norm=False, 
        gated=True, 
        checkpoint_encoder=False,
        shrink_size=None
    )
    
    # Load weights
    try:
        checkpoint = load_checkpoint(model_path)
        model.load_state_dict(checkpoint['model'])
    except Exception as e:
        print(f"Failed to load model from {model_path}: {e}")
        return

    model.eval()
    model.set_decode_type("greedy")
    
    try:
        with torch.no_grad():
            cost, ll, pi = model(nodes, graph, return_pi=True)
            
        permutation = pi[0].tolist() 

        cmax = calculate_makespan(matrix, permutation)
        
        print(f"Solution found: Cmax={cmax}")
        print(f"Permutation: {permutation}")
        
        if logger:
            logger.log_best(cmax)
            

        best_permutation_0 = permutation.copy()
        best_cmax = cmax
        
        import random
        iters_without_improve = 0
        while logger and not logger.is_time_out():
            new_perm_0 = best_permutation_0.copy()
            idx1, idx2 = random.sample(range(n_jobs), 2)
            new_perm_0[idx1], new_perm_0[idx2] = new_perm_0[idx2], new_perm_0[idx1]
            
            new_cmax = calculate_makespan(matrix, new_perm_0)
            if new_cmax < best_cmax:
                best_cmax = new_cmax
                best_permutation_0 = new_perm_0
                logger.log_best(best_cmax)
                print(f"Refinement found improvement: {best_cmax}")
                iters_without_improve = 0
            else:
                iters_without_improve += 1
                if iters_without_improve > 1000:
                    start = random.randint(0, n_jobs - 5)
                    window = best_permutation_0[start:start+5]
                    random.shuffle(window)
                    best_permutation_0[start:start+5] = window
                    iters_without_improve = 0
            
            if new_cmax == best_cmax:
                best_permutation_0 = new_perm_0
                
        cmax = best_cmax
        permutation = best_permutation_0

        duration_ns = logger.elapsed_ns()
        print(f"RESULT: {cmax}; {duration_ns}")
            
        if output_path:
            with open(output_path, 'w') as f:
                f.write(f"{cmax}\n")
                f.write(" ".join(map(str, permutation)) + "\n")
                
    except Exception as e:
        print(f"Inference error: {e}")
        import traceback
        traceback.print_exc()

def calculate_makespan(processing_times, job_permutation):
    n_jobs = len(job_permutation)
    n_machines = processing_times.shape[1]
    
    machine_completion = np.zeros(n_machines)
    
    for job_idx in job_permutation:
        job_times = processing_times[job_idx]
    
        machine_completion[0] += job_times[0]
        
        for m in range(1, n_machines):
            machine_completion[m] = max(machine_completion[m], machine_completion[m-1]) + job_times[m]
            
    return int(machine_completion[-1])

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('instance_path', help='Path to Taillard instance')
    parser.add_argument('output_path', help='Output file path')
    parser.add_argument('time_limit', type=float, help='Time limit in seconds')
    parser.add_argument('--model_path', default=None, help='Path to .pt checkpoint')
    parser.add_argument('--problem', help='Problem type')
    parser.add_argument('--algo', help='Algorithm name')
    parser.add_argument('--log', help='Log file path')
    
    args = parser.parse_args()
    
    model_path = args.model_path
    if not model_path:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        default_model = os.path.join(base_dir, "learning-pfss", "outputs", "pfss_20", "imitation_learning_20220528T155149", "epoch-54.pt")
        if os.path.exists(default_model):
            model_path = default_model
        else:
            print("Model path must be provided via --model_path. Default not found.")
            sys.exit(1)
        
    log_file = args.log
    if not log_file and args.output_path:
        if args.output_path.endswith("_sol.txt"):
             log_file = args.output_path.replace('_sol.txt', '.log')
        else:
             log_file = args.output_path + ".log"

    solve(args.instance_path, args.output_path, args.time_limit, model_path, algo_name=args.algo, log_path=log_file)


