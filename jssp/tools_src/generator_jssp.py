import numpy as np
import sys
from pathlib import Path
from typing import List, Tuple, Dict, Any

class JSSPGenerator:

    def __init__(self, seed: int):
        self.seed = seed
        self.rng = np.random.default_rng(self.seed)

    def generate_processing_times(
        self,
        n_operations: int,
        distribution: str = 'uniform',
        min_time: int = 1,
        max_time: int = 99,
        mean: float = 50.0,
        std: float = 10.0
    ) -> np.ndarray:

        if distribution == 'uniform':
            times_float = self.rng.integers(min_time, max_time + 1, size=n_operations).astype(float)
            times = np.clip(times_float, min_time, max_time).astype(int)

        elif distribution == 'normal':
            times_float = self.rng.normal(mean, std, size=n_operations)
            times = np.clip(times_float, min_time, max_time).astype(int)

        elif distribution == 'lognormal':
            variance = std**2
            safe_mean = max(mean, 1e-6)
            safe_variance = max(variance, 1e-6)
            mu = np.log(safe_mean**2 / np.sqrt(safe_variance + safe_mean**2))
            sigma = np.sqrt(np.log(safe_variance / safe_mean**2 + 1))
            times_float = self.rng.lognormal(mu, sigma, size=n_operations)
            times = np.clip(times_float, a_min=min_time, a_max=None).astype(int)

        else:
            raise ValueError(f"Invalid distribution: {distribution}")
        
        times[times < min_time] = min_time
        return times.astype(int)

    def generate_instance(
        self,
        n_jobs: int,
        n_machines: int,
        dist_config: Dict[str, Any]
    ) -> Tuple[int, int, List[List[Tuple[int, int]]]]:
        jobs = []
        dist_name = dist_config.get('name', 'uniform')
        dist_params = dist_config.get('params', {})

        for _ in range(n_jobs):
            machine_order = self.rng.permutation(n_machines)
            processing_times = self.generate_processing_times(
                n_machines,
                distribution=dist_name,
                **dist_params
            )

            job = [(int(machine_order[i]), int(processing_times[i]))
                   for i in range(n_machines)]
            jobs.append(job)

        return n_jobs, n_machines, jobs

    def save_instance(
        self,
        full_filepath: str,
        n_jobs: int,
        n_machines: int,
        jobs: List[List[Tuple[int, int]]]
    ):

        try:
            with open(full_filepath, 'w') as f:
                f.write(f"{n_jobs} {n_machines}\n")
                for job in jobs:
                    line = ' '.join([f"{machine} {time}" for machine, time in job])
                    f.write(line + '\n')
        except Exception as e:
            print(f"Write error: cannot save file '{full_filepath}': {e}", file=sys.stderr)

def get_dist_prefix(dist_name: str, dist_params: Dict[str, Any]) -> str:
    name = dist_name.lower()
    params = dist_params
    
    if name == 'uniform':
        min_t = params.get('min_time', 1)
        max_t = params.get('max_time', 99)
        return f"un_{min_t}_{max_t}"
    elif name == 'normal':
        m = int(params.get('mean', 50))
        s = int(params.get('std', 15))
        return f"nm_m{m}_s{s}"
    elif name == 'lognormal':
        m = int(params.get('mean', 25))
        s = int(params.get('std', 15))
        return f"ln_m{m}_s{s}"
    else:
        return "unknown"

def run_experiment_batch(
    base_output_dir: str,
    main_seed: int,
    size_matrix: List[Tuple[int, int]],
    distributions: Dict[str, Dict[str, Any]],
    instances_per_config: int
):

    print(f"Output directory: {base_output_dir}")
    print(f"Main Seed: {main_seed}")
    
    seed_generator = np.random.default_rng(main_seed)
    
    total_generated_count = 0
    total_expected_count = 0

    for dist_folder_name, dist_config in distributions.items():
        print(f"\nGenerating for distribution: {dist_folder_name}")
        dist_params = dist_config.get('params', {})
        dist_file_prefix = get_dist_prefix(dist_config.get('name', 'unknown'), dist_params)

        for (n_jobs, n_machines) in size_matrix:
            output_path = Path(base_output_dir) / dist_folder_name / f"j{n_jobs}_m{n_machines}"
            output_path.mkdir(parents=True, exist_ok=True)
            
            print(f"Size {n_jobs}x{n_machines} -> {output_path} ({instances_per_config} instances)")
            total_expected_count += instances_per_config
            
            for i in range(instances_per_config):
                instance_seed = int(seed_generator.integers(0, 2**31 - 1))
                instance_generator = JSSPGenerator(seed=instance_seed)
                n_j, n_m, jobs_data = instance_generator.generate_instance(
                    n_jobs, n_machines, dist_config
                )
                
                instance_filename = f"{dist_file_prefix}_j{n_j}_m{n_m}_{i+1:03d}.txt"
                full_filepath = output_path / instance_filename
                
                instance_generator.save_instance(
                    str(full_filepath), n_j, n_m, jobs_data
                )
                total_generated_count += 1

    if total_generated_count == total_expected_count:
        print(f"Successfully generated a total of {total_generated_count} instances (.txt)")
    else:
        print(f"Expected {total_expected_count}, generated {total_generated_count} instances.")

def main():
    MAIN_SEED = 1
    BASE_OUTPUT_DIR = "jssp_benchmark_set"
    INSTANCES_PER_CONFIG = 100

    SIZES_TO_GENERATE = []
    job_options = [10, 20, 50, 100, 200, 500, 1000]
    machine_options = [10, 20, 50, 100, 200, 500, 1000]

    for n_j in job_options:
        for n_m in machine_options:
            if n_j >= n_m:
                SIZES_TO_GENERATE.append((n_j, n_m))

    print("Planned sizes (Jobs x Machines) to generate:")
    print(SIZES_TO_GENERATE)

    DISTRIBUTIONS_TO_GENERATE = {
        "uniform_1_99": {
            "name": "uniform",
            "params": {"min_time": 1, "max_time": 99}
        },
        "normal_m50_s10": {
            "name": "normal",
            "params": {"min_time": 1, "max_time": 99, "mean": 50, "std": 10}
        },
        "normal_m50_s30": {
            "name": "normal",
            "params": {"min_time": 1, "max_time": 99, "mean": 50, "std": 30}
        },
        "lognormal_m25_s15": {
            "name": "lognormal",
            "params": {"min_time": 1, "mean": 25, "std": 15}
        }

    }

    run_experiment_batch(
        base_output_dir=BASE_OUTPUT_DIR,
        main_seed=MAIN_SEED,
        size_matrix=SIZES_TO_GENERATE,
        distributions=DISTRIBUTIONS_TO_GENERATE,
        instances_per_config=INSTANCES_PER_CONFIG
    )

if __name__ == '__main__':
    main()
