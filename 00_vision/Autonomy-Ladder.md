# Autonomy Escalation Ladder

STATE 0: Supervised Burst Mode
- Max steps per run: 5
- Human review required after each batch
- No repo creation without approval

STATE 1: Semi-Autonomous
- Max steps per run: 15
- Auto-PR allowed
- Billing system modifications restricted

STATE 2: Multi-Colony
- Colony spawn allowed if:
    - 3 consecutive sprint completions
    - Test coverage > 80%
    - Error rate < 5%