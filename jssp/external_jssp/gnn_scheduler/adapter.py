import os
import sys
import time
import torch
import argparse
from pathlib import Path

current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(current_dir, '..'))

from solver_logger import SolverLogger

sys.path.append(current_dir)

try:
    from gnn_scheduler.model import ResidualSchedulingGNN
    from gnn_scheduler.configs.experiment_configs import DEFAULT_CONFIG, EXPERIMENT_42 # Example config
    from gnn_scheduler.solve_jssp import solve_job_shop_with_gnn
    from job_shop_lib import JobShopInstance, Task, Operation, Machine
    from job_shop_lib.dispatching import Schedule
except ImportError as e:
    print(f"Error importing dependencies: {e}")
    sys.exit(1)

def parse_args():
    parser = argparse.ArgumentParser(description="GNN Scheduler JSSP Adapter")
    parser.add_argument("instance_path", type=str, help="Path to the JSSP instance file")
    parser.add_argument("solution_path", type=str, help="Path to save the solution file")
    parser.add_argument("time_limit", type=float, help="Time limit in seconds")
    parser.add_argument("--algo", type=str, default="gnn_scheduler", help="Algorithm name")
    parser.add_argument("--log", type=str, default="solver.log", help="Path to the log file")
    return parser.parse_args()

def load_taillard_instance(path: str) -> JobShopInstance:
    with open(path, "r") as f:
        lines = f.readlines()
    
    first_line = lines[0].strip().split()
    if not first_line:
        lines = lines[1:]
        first_line = lines[0].strip().split()
        
    num_jobs, num_machines = map(int, first_line)
    
    jobs_data = []
    for i in range(1, num_jobs + 1):
        line = lines[i].strip().split()
        row = []
        for j in range(0, len(line), 2):
            machine_id = int(line[j])
            duration = int(line[j+1])
            row.append((machine_id, duration))
        jobs_data.append(row)
        
    instance = JobShopInstance(name=os.path.basename(path))
    for j_id, job_row in enumerate(jobs_data):
        ops = []
        for o_id, (m_id, dur) in enumerate(job_row):
            ops.append(Operation(duration=dur, machine_id=m_id, job_id=j_id, operation_id=o_id))
        instance.add_job(ops)
    
    return instance

def main():
    args = parse_args()
    logger = SolverLogger(args.log, args.time_limit)
    
    os.environ["PROJECT_PATH"] = current_dir

    try:
        instance = load_taillard_instance(args.instance_path)
    except Exception as e:
        print(f"Failed to load instance: {e}")
        sys.exit(1)

    checkpoint_dir = Path(current_dir) / "checkpoints"
    model_path = None
    
    if checkpoint_dir.exists():
        pth_files = list(checkpoint_dir.glob("**/best_model.pth"))
        if not pth_files:
             pth_files = list(checkpoint_dir.glob("**/*.pth"))
        
        if pth_files:
            model_path = pth_files[0]
            print(f"[GNN] Found model: {model_path}")

    if not model_path:
        print("[GNN] WARNING: No weights found in checkpoints directory.")
        sys.exit(1)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    config = EXPERIMENT_42 
    
    model = ResidualSchedulingGNN(**config.model_config.to_dict())
    state_dict = torch.load(model_path, map_location=device)
    if isinstance(state_dict, dict) and "model_state_dict" in state_dict:
        model.load_state_dict(state_dict["model_state_dict"])
    else:
        model.load_state_dict(state_dict)
    model.to(device)
    model.eval()

    start_time_ns = time.time_ns()
    
    try:
        schedule = solve_job_shop_with_gnn(
            instance,
            model=model,
            allow_operation_reservation=config.allow_operation_reservation
        )
        makespan = schedule.makespan()
        elapsed_ns = time.time_ns() - start_time_ns
        
        logger.log_best_solution(makespan, elapsed_ns)

        with open(args.solution_path, "w") as f:
            for machine_id, machine_tasks in schedule.items():
                for task in machine_tasks:
                    f.write(f"{machine_id} {task.job_id} {task.start_time}; ")
            f.write("\n")
            
        print(f"RESULT: {makespan}; {elapsed_ns}")
        
    except Exception as e:
        print(f"Solver failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
