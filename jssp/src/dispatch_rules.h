#ifndef DISPATCH_RULES_H
#define DISPATCH_RULES_H

#include "selection_strategy.h"
#include <string>
#include <memory>
#include <random>

class FifoStrategy : public ISelectionStrategy
{
public:
    OperationIdentifier select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states) override;
};

class LifoStrategy : public ISelectionStrategy
{
public:
    OperationIdentifier select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states) override;
};

class SptStrategy : public ISelectionStrategy
{
public:
    OperationIdentifier select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states) override;
};

class LptStrategy : public ISelectionStrategy
{
public:
    OperationIdentifier select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states) override;
};

class MoprStrategy : public ISelectionStrategy
{
public:
    OperationIdentifier select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states) override;
};

class MwkrStrategy : public ISelectionStrategy
{
public:
    OperationIdentifier select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states) override;
};

class LwkrStrategy : public ISelectionStrategy
{
public:
    OperationIdentifier select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states) override;
};

class RandomStrategy : public ISelectionStrategy
{
private:
    std::mt19937 &rng_;

public:
    RandomStrategy(std::mt19937 &rng) : rng_(rng) {}
    OperationIdentifier select(std::vector<OperationIdentifier> &ready_queue, const JsspInstance &instance, const std::vector<JobState> &job_states) override;
};

class GraspStrategy : public ISelectionStrategy
{
public:
    GraspStrategy(const std::string &base_heuristic_name, int rcl_size, std::mt19937 &rng);

    OperationIdentifier select(
        std::vector<OperationIdentifier> &ready_queue,
        const JsspInstance &instance,
        const std::vector<JobState> &job_states) override;

private:
    struct EvaluatedOperation
    {
        OperationIdentifier op;
        int score;
        int job_id_tiebreak;

        bool operator<(const EvaluatedOperation &other) const
        {
            if (score == other.score)
            {
                return job_id_tiebreak < other.job_id_tiebreak;
            }
            return score < other.score;
        }

        bool operator>(const EvaluatedOperation &other) const
        {
            if (score == other.score)
            {

                return job_id_tiebreak > other.job_id_tiebreak;
            }
            return score > other.score;
        }
    };

    int evaluate(
        const OperationIdentifier &op,
        const JsspInstance &instance,
        const std::vector<JobState> &job_states,
        bool &out_minimize);

    std::string base_heuristic_name_;
    int rcl_size_;
    std::mt19937 &rng_;
};

std::unique_ptr<ISelectionStrategy> create_strategy(
    const std::string &rule_name,
    std::mt19937 &rng);

#endif