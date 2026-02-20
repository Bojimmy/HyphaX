# Governance Rules Engine

RULE 1:
IF token_usage > threshold
THEN halt_subagent AND log_event

RULE 2:
IF hallucination_score > 0.6
THEN revert_to_last_stable_commit

RULE 3:
IF 3 consecutive sprint failures
THEN downgrade autonomy_level