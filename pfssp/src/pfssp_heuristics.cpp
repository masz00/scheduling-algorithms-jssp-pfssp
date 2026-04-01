#include "pfssp_heuristics.h"
#include "pfssp_simulator.h"
#include <algorithm>
#include <numeric>
#include <climits>
#include <stdexcept>
#include <vector>

// palmer heuristic calculation based on slopes
PfsspSolution PalmerHeuristic::solve(const PfsspInstance &instance)
{
    int n = instance.n_jobs;
    int m = instance.n_machines;

    std::vector<std::pair<double, int>> slopes;
    slopes.reserve(n);

    for (int i = 0; i < n; ++i)
    {
        double slope = 0.0;
        for (int j = 0; j < m; ++j)
        {
            // weighting machines
            slope += static_cast<double>(m - j) * instance.processing_times[i][j];
        }
        slopes.push_back({slope, i});
    }

    std::sort(slopes.rbegin(), slopes.rend());

    PfsspSolution solution;
    solution.permutation.reserve(n);
    for (const auto &p : slopes)
    {
        solution.permutation.push_back(p.second);
    }
    solution.cmax = calculate_cmax(instance, solution.permutation);

    return solution;
}

// campbell dudek smith - running johnson's algo for pairs of machines
PfsspSolution CDSHeuristic::solve(const PfsspInstance &instance)
{
    int n = instance.n_jobs;
    int m = instance.n_machines;

    int best_cmax = INT_MAX;
    std::vector<int> best_perm;

    for (int stage = 1; stage < m; ++stage)
    {
        std::vector<std::pair<int, int>> pseudo_jobs(n);

        // aggregating times
        for (int i = 0; i < n; ++i)
        {
            int sum1 = 0, sum2 = 0;
            for (int j = 0; j < stage; ++j)
            {
                sum1 += instance.processing_times[i][j];
            }
            for (int j = stage; j < m; ++j)
            {
                sum2 += instance.processing_times[i][j];
            }
            pseudo_jobs[i] = {sum1, sum2};
        }

        // johnson algorithm logic
        std::vector<std::pair<int, int>> order;
        for (int i = 0; i < n; ++i)
        {
            order.push_back({std::min(pseudo_jobs[i].first, pseudo_jobs[i].second), i});
        }
        std::sort(order.begin(), order.end());

        std::vector<int> perm;
        for (const auto &p : order)
        {
            perm.push_back(p.second);
        }

        int cmax = calculate_cmax(instance, perm);
        if (cmax < best_cmax)
        {
            best_cmax = cmax;
            best_perm = perm;
        }
    }

    return {best_cmax, best_perm};
}

// nawaz enscore ham
PfsspSolution NEHHeuristic::solve(const PfsspInstance &instance)
{
    int n = instance.n_jobs;
    int m = instance.n_machines;

    std::vector<std::pair<long, int>> job_times;
    job_times.reserve(n);
    for (int i = 0; i < n; ++i)
    {
        long total = 0;
        for (int j = 0; j < m; ++j)
            total += instance.processing_times[i][j];
        job_times.push_back({total, i});
    }
    // sorting by total flow time descending
    std::sort(job_times.rbegin(), job_times.rend());

    std::vector<int> current_perm;
    current_perm.reserve(n);
    current_perm.push_back(job_times[0].second);

    // taillard acceleration matrices
    static std::vector<std::vector<int>> E;
    static std::vector<std::vector<int>> Q;
    static std::vector<std::vector<int>> F;

    if (E.size() < (size_t)n + 2)
    {
        E.resize(n + 2, std::vector<int>(m));
        Q.resize(n + 2, std::vector<int>(m));
        F.resize(n + 2, std::vector<int>(m));
    }

    for (int k = 1; k < n; ++k)
    {
        int job_to_insert = job_times[k].second;

        // calc heads E
        for (int j = 0; j < m; ++j)
            E[0][j] = 0;

        for (int i = 0; i < k; ++i)
        {
            int p_job = current_perm[i];
            E[i + 1][0] = E[i][0] + instance.processing_times[p_job][0];
            for (int j = 1; j < m; ++j)
            {
                E[i + 1][j] = std::max(E[i + 1][j - 1], E[i][j]) + instance.processing_times[p_job][j];
            }
        }
        
        // calc tails Q
        for (int j = 0; j < m; ++j)
            Q[k + 1][j] = 0;

        for (int i = k; i >= 1; --i)
        {
            int p_job = current_perm[i - 1];
            Q[i][m - 1] = Q[i + 1][m - 1] + instance.processing_times[p_job][m - 1];
            for (int j = m - 2; j >= 0; --j)
            {
                Q[i][j] = std::max(Q[i][j + 1], Q[i + 1][j]) + instance.processing_times[p_job][j];
            }
        }
        
        // calc relative completion times F for the inserted job
        int insert_job_times[m];
        for (int j = 0; j < m; ++j)
            insert_job_times[j] = instance.processing_times[job_to_insert][j];
        F[0][0] = insert_job_times[0];
        for (int j = 1; j < m; ++j)
            F[0][j] = F[0][j - 1] + insert_job_times[j];
            
        for (int pos = 1; pos <= k; ++pos)
        {

            F[pos][0] = E[pos][0] + insert_job_times[0];
            for (int j = 1; j < m; ++j)
            {
                F[pos][j] = std::max(E[pos][j], F[pos][j - 1]) + insert_job_times[j];
            }
        }
        
        int best_pos = -1;
        int min_makespan = INT_MAX;

        // trying all positions
        for (int pos = 0; pos <= k; ++pos)
        {
            int current_max = 0;
            for (int j = 0; j < m; ++j)
            {
                int val = F[pos][j] + Q[pos + 1][j];
                if (val > current_max)
                    current_max = val;
            }

            if (current_max < min_makespan)
            {
                min_makespan = current_max;
                best_pos = pos;
            }
        }

        current_perm.insert(current_perm.begin() + best_pos, job_to_insert);
    }

    return {calculate_cmax(instance, current_perm), current_perm};
}

// heuristic that sorts jobs by total processing time
PfsspSolution GreedyLPTHeuristic::solve(const PfsspInstance &instance)
{
    int n = instance.n_jobs;

    std::vector<std::pair<int, int>> job_times;
    for (int i = 0; i < n; ++i)
    {
        int total = 0;
        for (int j = 0; j < instance.n_machines; ++j)
        {
            total += instance.processing_times[i][j];
        }
        job_times.push_back({total, i});
    }

    std::sort(job_times.rbegin(), job_times.rend());

    std::vector<int> perm;
    for (const auto &p : job_times)
    {
        perm.push_back(p.second);
    }

    int cmax = calculate_cmax(instance, perm);
    return {cmax, perm};
}

// factory
std::unique_ptr<PfsspHeuristic> create_heuristic(const std::string &name, unsigned int seed)
{
    if (name == "PALMER")
    {
        return std::make_unique<PalmerHeuristic>();
    }
    else if (name == "CDS")
    {
        return std::make_unique<CDSHeuristic>();
    }
    else if (name == "NEH")
    {
        return std::make_unique<NEHHeuristic>();
    }
    else if (name == "GREEDY_LPT")
    {
        return std::make_unique<GreedyLPTHeuristic>(seed);
    }
    else
    {
        throw std::invalid_argument("Unknown heuristic: " + name);
    }
}