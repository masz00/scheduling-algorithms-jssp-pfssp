#include "pfssp_simulator.h"
#include <algorithm>
#include <vector>

int calculate_cmax(const PfsspInstance &instance, const std::vector<int> &permutation)
{
    int n = permutation.size();
    int m = instance.n_machines;

    if (n == 0 || m == 0)
        return 0;

    std::vector<int> machine_times(m, 0);

    for (int i = 0; i < n; ++i)
    {
        int job_id = permutation[i];

        machine_times[0] = machine_times[0] + instance.processing_times[job_id][0];

        for (int j = 1; j < m; ++j)
        {
            int time_prev_job = machine_times[j];
            int time_prev_machine = machine_times[j - 1];

            machine_times[j] = std::max(time_prev_job, time_prev_machine) + instance.processing_times[job_id][j];
        }
    }

    return machine_times[m - 1];
}