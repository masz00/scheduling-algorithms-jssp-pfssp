#ifndef PFSSP_SIMULATOR_H
#define PFSSP_SIMULATOR_H

#include "pfssp_data.h"
#include <vector>

int calculate_cmax(const PfsspInstance &instance, const std::vector<int> &permutation);

#endif