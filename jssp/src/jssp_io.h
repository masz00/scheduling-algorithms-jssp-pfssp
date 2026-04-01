#ifndef JSSP_IO_H
#define JSSP_IO_H

#include <string>
#include "jssp_data.h"

JsspInstance load_jssp_instance(const std::string &filename);
void save_solution(const std::string &filename, const JsspSolution &solution);

#endif
