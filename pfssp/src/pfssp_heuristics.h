#ifndef PFSSP_HEURISTICS_H
#define PFSSP_HEURISTICS_H

#include "pfssp_data.h"
#include <vector>
#include <memory>
#include <string>

class PfsspHeuristic
{
public:
    virtual ~PfsspHeuristic() = default;
    virtual PfsspSolution solve(const PfsspInstance &instance) = 0;
};

class PalmerHeuristic : public PfsspHeuristic
{
public:
    PfsspSolution solve(const PfsspInstance &instance) override;
};

class CDSHeuristic : public PfsspHeuristic
{
public:
    PfsspSolution solve(const PfsspInstance &instance) override;
};

class NEHHeuristic : public PfsspHeuristic
{
public:
    PfsspSolution solve(const PfsspInstance &instance) override;
};

class GreedyLPTHeuristic : public PfsspHeuristic
{
public:
    explicit GreedyLPTHeuristic(unsigned int seed = 1) : seed_(seed) {}
    PfsspSolution solve(const PfsspInstance &instance) override;

private:
    unsigned int seed_;
};

std::unique_ptr<PfsspHeuristic> create_heuristic(const std::string &name, unsigned int seed = 1);

#endif