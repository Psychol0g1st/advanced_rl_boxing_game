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

### Counter-Puncher vs 3x health findings
- With 3× opponent health, counter-puncher loses by ring_out 3/3 (1200-1700 ticks)
- Still 0 counter hits — agent backs away, never engages in counter range
- Counter strategy needs: a) more timesteps (millions), b) dedicated training env with punching opponent
- Sparse reward problem: counter bonus rare relative to survival penalties

### Next best hypothesis: Aggressive vs 3× health
- Aggressive rewards close-range damage (2×) with half damage penalty
- Should engage and deal sustained damage, not back away
- More likely to succeed at 500K steps than counter
