import sys
import os
import re
import pandas as pd
import matplotlib.pyplot as plt
import argparse
from pathlib import Path

def collect_data(log_files):
    column_names = ["time", "qual"]
    data_rows = []
    
    for name in log_files:
        if not os.path.exists(name):
            continue
            
        try:
            with open(name, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line or line.lower().startswith("time"): continue
                    parts = line.split()
                    if len(parts) >= 2:
                        try:
                            ti = float(parts[0]) 
                            nh = float(parts[1])
                            data_rows.append({"time": ti, "qual": nh})
                        except ValueError:
                            pass
        except Exception as e:
            print(f"Error reading {name}: {e}")

    if not data_rows:
        return pd.DataFrame(columns=column_names)
        
    return pd.DataFrame(data_rows, columns=column_names)

def compute_pareto(ddf1):
    if ddf1.empty:
        return ddf1
        
    ddf1 = ddf1.sort_values(by=['time', 'qual'])
    ddf1 = ddf1.reset_index(drop=True)
    
    column_names = ["time", "qual"]
    pareto_rows = []
    
    if ddf1.empty:
        return pd.DataFrame(columns=column_names)

    current_best_qual = float('inf')
    
    for i in range(len(ddf1)):
        row = ddf1.iloc[i]
        if row['qual'] < current_best_qual:
            pareto_rows.append(row.to_dict())
            current_best_qual = row['qual']
            
    return pd.DataFrame(pareto_rows, columns=column_names)

def plot_cloud_style(raw_data_dict, pareto_df, output_path, title="", problem_type=None):
    plt.figure(figsize=(10, 6))
    
    try:
        plt.rcParams['font.family'] = 'serif'
        plt.rcParams['font.serif'] = ['Times New Roman'] + plt.rcParams['font.serif']
        plt.rcParams['mathtext.fontset'] = 'cm'
    except:
        pass
    
    colors = ['blue', 'green', 'red', 'cyan', 'orange', 'brown', 'navy', 'purple', 'olive']
    markers = ['o', 's', '^', 'D', 'v', '<', '>', 'p', '*', 'h', '+', 'x', 'd']
    
    for i, (label, df) in enumerate(raw_data_dict.items()):
        if df.empty: continue
        
        df = df.sort_values('time')
        
        c = colors[i % len(colors)]
        m = markers[i % len(markers)]
        
        plt.scatter(df['time'], df['qual'], label=label, color=c, marker=m, s=60, alpha=0.75, edgecolors='black', linewidths=0.5, zorder=2)
        
        plt.scatter(df['time'], df['qual'], color='black', marker='.', s=10, zorder=3)
        
    if not pareto_df.empty:
        plt.step(pareto_df['time'], pareto_df['qual'], where='post', label='best', color='magenta', linewidth=1.0, linestyle='-', zorder=4)

    plt.xscale('log')
    plt.grid(True, which="both", ls="-", color='black', linewidth=0.1, alpha=1.0)
    
    xlabel = 'Time [ns]'
    ylabel = 'Cost'
    
    plt.xlabel(xlabel, fontsize=12, loc='right')
    plt.ylabel(ylabel, fontsize=12, loc='top')
    
    if title:
        plt.title(title)
    
    plt.legend(loc='upper center', bbox_to_anchor=(0.5, -0.15), frameon=True, fancybox=False, edgecolor='black', ncol=3, fontsize='small')
    plt.tight_layout()
    
    plt.savefig(output_path)
    print(f"Plot saved to {output_path}")

def get_algo_from_path(p):
    parts = p.parts
    for i, pt in enumerate(parts):
        if pt.endswith("_results"):
            if i + 1 < len(parts):
                return parts[i+1]
    return p.parent.name

def main():
    parser = argparse.ArgumentParser(description="Universal Solver Performance Plotter")
    parser.add_argument("--dir", required=True, help="Directory containing .log files")
    parser.add_argument("--filter", help="Filter instances by name  (e.g. ta21)")
    parser.add_argument("--output", "-o", default="plot.pdf", help="Output PDF file")
    args = parser.parse_args()

    log_files = list(Path(args.dir).rglob("*.log"))
    
    if args.filter:
        log_files = [f for f in log_files if args.filter in f.name]
        print(f"Filtered to {len(log_files)} logs matching '{args.filter}'")

    if not log_files:
        print(f"No log files found in {args.dir} matching filter")
        return

    ra_dict = {}
    all_dfs = []
    
    for log_path in sorted(log_files, key=lambda p: p.name):
        base_name = log_path.stem
        failed_glob = list(log_path.parent.glob(f"{base_name}*_FAILED.txt"))
        if failed_glob:
            print(f"Skipping {log_path.name} because verification FAILED (found {failed_glob[0].name})")
            continue

        algo_name = get_algo_from_path(log_path)
        
        df = collect_data([str(log_path)])
        
        if not df.empty:
            if algo_name not in ra_dict:
                ra_dict[algo_name] = pd.DataFrame()

            if ra_dict[algo_name].empty:
                ra_dict[algo_name] = df
            else:
                ra_dict[algo_name] = pd.concat([ra_dict[algo_name], df], ignore_index=True)
            
            all_dfs.append(df)
            
    if all_dfs:
        raw_df = pd.concat(all_dfs, ignore_index=True)
    else:
        print("No valid data found in logs")
        return

    pareto_df = compute_pareto(raw_df)

    output_dir = os.path.dirname(args.output)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)

    txt_out = args.output.rsplit('.', 1)[0] + "-pareto.txt"
    with open(txt_out, "w", encoding='utf-8') as f:
        if not pareto_df.empty:
            for i in range(len(pareto_df)-1):
                q_curr = pareto_df.iloc[i]['qual']
                q_curr_str = f"{int(q_curr)}" if q_curr.is_integer() else f"{q_curr:.5f}"
                
                f.write(f"{int(pareto_df.iloc[i]['time'])} {q_curr_str}\n")
                f.write(f"{int(pareto_df.iloc[i+1]['time'])-1} {q_curr_str}\n")
            
            q_last = pareto_df.iloc[-1]['qual']
            q_last_str = f"{int(q_last)}" if q_last.is_integer() else f"{q_last:.5f}"
            f.write(f"{int(pareto_df.iloc[-1]['time'])} {q_last_str}\n")
    print(f"Pareto data saved to {txt_out}")

    title = ""
    if args.filter:
        title = f"Instance: {args.filter}"
    plot_cloud_style(ra_dict, pareto_df, args.output, title=title)

if __name__ == "__main__":
    main()
