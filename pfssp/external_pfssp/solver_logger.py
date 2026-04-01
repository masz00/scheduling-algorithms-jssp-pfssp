import time
import os

class SolverLogger:
    def __init__(self, time_limit_sec, log_path=None):
        self.time_limit_ns = int(time_limit_sec * 1_000_000_000)
        self.log_path = log_path
        self.start_time_ns = time.time_ns()
        self.last_logged_cost = float('inf')
        if self.log_path:
            with open(self.log_path, 'w') as f:
                pass

    def is_time_out(self):
        return self.elapsed_ns() >= self.time_limit_ns

    def elapsed_ns(self):
        return time.time_ns() - self.start_time_ns

    def log_best(self, current_cost):
        if current_cost < self.last_logged_cost:
            self.last_logged_cost = current_cost
            if self.log_path:
                ns = self.elapsed_ns()
                with open(self.log_path, 'a') as f:
                    f.write(f"{ns} {int(current_cost)}\n")
