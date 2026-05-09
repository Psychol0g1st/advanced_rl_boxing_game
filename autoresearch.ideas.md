## Phase 2 Style Training Insights

### Problem: Scripted opponent too weak
- Basic_v1 model KOs scripted opponent in ~103 ticks (1.7s) consistently
- Style-specific training can't differentiate when opponent dies that fast
- Counter-puncher never lands counters (opponent doesn't get a chance to punch)
- All styles converge to rush-down KO strategy

### Ideas to fix
- **Stronger opponent**: Give scripted opponent higher health/defense stats, or let it start closer
- **Opponent handicap**: Reduce agent's punch damage during Phase 2 training to force longer episodes
- **Dedicated training environments per style**: Counter needs opponent that punches frequently; defensive needs opponent that rushes in
- **Self-play**: Phase 3 approach — train against other style agents, not scripted
- **Curriculum opponents**: Progressively harder scripted opponents (stat boosts)
