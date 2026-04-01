#ifndef JSSP_SIMULATOR_H
#define JSSP_SIMULATOR_H

#include "jssp_data.h"
#include <string>

class ISelectionStrategy;

JsspSolution run_simulation(
    const JsspInstance &instance,
    ISelectionStrategy &strategy);

#endif