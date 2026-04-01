#ifndef PFSSP_IO_H
#define PFSSP_IO_H

#include <string>
#include "pfssp_data.h"

PfsspInstance load_pfssp_instance(const std::string &filename);
void save_pfssp_solution(const std::string &filename, const PfsspSolution &solution);

#endif