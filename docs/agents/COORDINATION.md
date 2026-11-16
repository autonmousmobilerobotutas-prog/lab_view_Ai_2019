# Agent coordination and integration protocol

## Branch and worktree ownership

Lead owns main and shared contracts. The three agents should begin from the same commit SHA. Use git worktree per agent; never share the same working directory or .venv. See START_HERE.md for exact commands.

Each agent writes only to its owned directories (AGENTS.md). The contract/schema and pyproject.toml are frozen and owned by the lead. For a desired shared change, communicate the smallest proposal as a PR comment with:
- old and proposed API signature;
- migration cost to two other agents;
- updated tests and schema version impact;
- reason the current interface cannot support the feature.

## Message protocol between agents

The work is asynchronous from the developers' perspective, so avoid agents waiting on each other. Define fake ports first; never have agent C wait on agent A's live model implementation or agent B's Windows hardware.

Handoff note format:

~~~text
AGENT: A / B / C
BRANCH + COMMIT:
COMPLETED:
EXACT IMPORT / FUNCTION:
TESTS (pass / fail / skipped):
UNVERIFIED:
BREAKING CHANGE PROPOSALS:
NEXT INPUT NEEDED:
~~~

## Integration sequence

1. Ensure all three agents have CI-neutral unit tests passing in their own worktree.
2. Agent A PR first (validating the spec/plan), lead reviews and merges.
3. Agent B PR second (job bridge/mock-only), lead tests with A.
4. Agent C PR third (GUI and fake-port tests), lead integrates with A+B.
5. Lead runs combined off-network Linux tests and Windows smoke test.
6. Native Windows LabVIEW proof remains a separate blocking milestone.

If PR changes conflict, prefer modifying the integration adapter in the owner's directory instead of changing the frozen shared contract.

## Daily short checkpoint

- What was implemented and demonstrated?
- What tests were executed and their actual results?
- What is blocked by Windows/NI or missing data?
- Did the agent touch an unowned file?
- What integration contract was consumed?

## Integration smoke test

A request for "Add two DBL numbers" is planned → type/schema checks performed → UI prompts for approval → on Linux fake bridge produces status mock_only and **no .vi file**. This is the highest-valid honest Linux-only result. Genuine Add_Two_Numbers.vi is the Windows milestone.
