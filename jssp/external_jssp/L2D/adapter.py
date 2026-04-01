import argparse
import os
import sys
import time
import torch
import numpy as np
import copy
import re

current_dir = os.path.dirname(os.path.abspath(__file__))
original_argv = sys.argv
sys.argv = ['adapter.py']
sys.path.append(current_dir)

try:
    from Params import configs
    configs.device = 'cpu'
except Exception as e:
    print(f"Error loading Params: {e}")

sys.argv = original_argv

root_path = os.path.join(current_dir, '..')
sys.path.append(root_path)

try:
    from solver_logger import SolverLogger
except ImportError:
    print("Error: SolverLogger not found.")
    sys.exit(1)

# L2D Core Imports
from JSSP_Env import SJSSP
from PPO_jssp_multiInstances import PPO
from mb_agg import g_pool_cal
from agent_utils import greedy_select_action, sample_select_action

def parse_algo_params(algo_name):
    params = {}
    if not algo_name: return params
    parts = algo_name.split('_')
    for p in parts:
        if p.startswith('S') and p[1:].isdigit():
            params['samples'] = int(p[1:])
    return params

def parse_taillard(instance_path):
    with open(instance_path, 'r') as f:
        lines = [l.strip() for l in f.readlines() if l.strip() and not l.startswith('#') and not l.startswith('+')]
    
    header = lines[0].split()
    n_jobs = int(header[0])
    n_machines = int(header[1])
    
    times = []
    machines = []
    
    first_data_line = list(map(int, lines[1].split()))
    if len(first_data_line) == 2 * n_machines:
        for i in range(1, n_jobs + 1):
            row = list(map(int, lines[i].split()))
            times.append(row[1::2])
            machines.append([m+1 for m in row[0::2]])
    else:
        for i in range(1, n_jobs + 1):
            times.append(list(map(int, lines[i].split())))
        for i in range(n_jobs + 1, 2 * n_jobs + 1):
            machines.append([m+1 for m in list(map(int, lines[i].split()))])
            
    return n_jobs, n_machines, np.array(times), np.array(machines)

def find_best_model(n_j, n_m):
    models_dir = os.path.join(current_dir, "SavedNetwork")
    if not os.path.exists(models_dir):
        return None
    
    model_files = [f for f in os.listdir(models_dir) if f.endswith(".pth")]
    if not model_files:
        return None
        
    best_file = None
    min_dist = float('inf')
    
    for f in model_files:
        parts = f.split('_')
        try:
            mj = int(parts[0])
            mm = int(parts[1])
            dist = abs(mj - n_j) + abs(mm - n_m)
            if dist < min_dist:
                min_dist = dist
                best_file = f
        except: continue
        
    return os.path.join(models_dir, best_file) if best_file else None

def solve(instance_path, output_path, time_limit, log_path=None, algo_name=None):
    n_j, n_m, times, machines = parse_taillard(instance_path)
    
    logger = SolverLogger(time_limit, log_path)
    
    model_path = find_best_model(n_j, n_m)
    if not model_path:
        print("Error: No pre-trained models found in SavedNetwork")
        sys.exit(1)
        
    print(f"Using model: {os.path.basename(model_path)}")
    
    device = torch.device('cpu')
    ppo = PPO(configs.lr, configs.gamma, configs.k_epochs, configs.eps_clip,
              n_j, n_m, configs.num_layers, configs.neighbor_pooling_type,
              configs.input_dim, configs.hidden_dim,
              configs.num_mlp_layers_feature_extract, configs.num_mlp_layers_actor,
              configs.hidden_dim_actor, configs.num_mlp_layers_critic,
              configs.hidden_dim_critic)
    
    try:
        ppo.policy.load_state_dict(torch.load(model_path, map_location='cpu'))
    except Exception as e:
        print(f"Error loading model weights: {e}")
        sys.exit(1)
        
    env = SJSSP(n_j, n_m)
    g_pool_step = g_pool_cal(configs.graph_pool_type, torch.Size([1]), n_j * n_m, device)
    
    params = parse_algo_params(algo_name)
    samples = params.get('samples', 1)

    best_cmax = float('inf')
    best_solution_starts = None
    
    for i in range(samples):
        if logger.is_time_out(): break
        
        adj, fea, candidate, mask = env.reset((times, machines))
        use_greedy = (i == 0)
        
        while True:
            fea_tensor = torch.from_numpy(np.copy(fea)).to(device)
            adj_tensor = torch.from_numpy(np.copy(adj)).to(device).to_sparse()
            candidate_tensor = torch.from_numpy(np.copy(candidate)).to(device)
            mask_tensor = torch.from_numpy(np.copy(mask)).to(device)
            
            with torch.no_grad():
                pi, _ = ppo.policy(x=fea_tensor,
                                   graph_pool=g_pool_step,
                                   padded_nei=None,
                                   adj=adj_tensor,
                                   candidate=candidate_tensor.unsqueeze(0),
                                   mask=mask_tensor.unsqueeze(0))
                
                if use_greedy:
                    action = greedy_select_action(pi, candidate)
                else:
                    action = sample_select_action(pi, candidate)
                
            adj, fea, reward, done, candidate, mask = env.step(action)
            if done: break
            if logger.is_time_out(): break
            
        cmax = int(env.LBs.max())
        if done and cmax < best_cmax:
            best_cmax = cmax
            logger.log_best(best_cmax)
            
            starts = np.zeros((n_j, n_m), dtype=int)
            for m in range(n_m):
                for pos in range(n_j):
                    action_id = env.opIDsOnMchs[m][pos]
                    if action_id >= 0:
                        job_idx = action_id // n_m
                        op_idx = action_id % n_m
                        starts[job_idx][op_idx] = int(env.mchsStartTimes[m][pos])
            best_solution_starts = starts
            
    if best_solution_starts is not None:
        lines = [str(best_cmax)]
        for j in range(n_j):
            lines.append(" ".join(map(str, best_solution_starts[j])))
        with open(output_path, 'w') as f:
            f.write("\n".join(lines))
            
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
