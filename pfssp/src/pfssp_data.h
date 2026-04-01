#ifndef PFSSP_DATA_H
#define PFSSP_DATA_H

#include <vector>

struct PfsspInstance
{
    int n_jobs;
    int n_machines;
    std::vector<std::vector<int>> processing_times;
};

struct PfsspSolution
{
    int cmax = 0;
    std::vector<int> permutation;
};

#endif