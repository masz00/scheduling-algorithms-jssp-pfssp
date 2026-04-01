
#ifndef SELECTION_STRATEGY_H
#define SELECTION_STRATEGY_H

#include "jssp_data.h"
#include <vector>
#include <memory>

class ISelectionStrategy
{
public:
    virtual ~ISelectionStrategy() = default;

    virtual OperationIdentifier select(
        std::vector<OperationIdentifier> &ready_queue,
        const JsspInstance &instance,
        const std::vector<JobState> &job_states) = 0;
};

#endif