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

### Head-to-Head Results (Critical Finding)
- **Defensive >> Aggressive** (10-0 at 3×, 8-2 at 1×) — inverts planned RPS
- Defensive's perfect damage avoidance (50:1 dealt:received ratio) beats everything
- Training plan predicted Agg > Def but reality is opposite
- To fix RPS balance:
  - Boost aggressive damage bonus further (0.10 instead of 0.06)
  - OR nerf defensive avoidance by reducing damage penalty
  - OR add "aggressor bonus" — reward for consecutive hits in short window

### Complete Style Comparison (vs 3× scripted opponent)
| Style | Win Rate | Damage Dealt | Damage Recv | Ep Length | Behavior |
|---|---|---|---|---|---|
| Aggressive | 100% | 307 | moderate | 978 | Sustained pressure KO |
| Defensive | 33% | 305 | ~0 | 973 | Perfect avoidance, ring-out risk |
| Counter | 0% | ~200 | ~0 | 1450 | Backs away, never counters |
| Balanced | 0% | 202 | ~0 | 635 | Confused, worst performer |

## 🏆 Final RPS Triangle (Experiment #13)

```
          Counter (0.40)
           /          \
    10-0  /            \  8-2
         /              \
Hyper-Aggressive ←---- Defensive
   (5× dmg)    9-1     (50:1 avoidance)
```

### How it was achieved
- **Hyper-Aggressive**: 5× damage (0.15) + 8× facing — face-hugging berserker
- **Defensive**: 3× damage penalty (-0.06) + 3× ring center — perfect avoidance
- **Counter**: 0.40 counter bonus + low damage penalty — punishes aggressive opponents

### Key lessons
- 1× health opponent: all styles identical (103-tick KO)
- 3× health opponent: reward weights matter, styles differentiate
- RPS requires trade-offs: specialist beats one style, loses to another
- Counter bonus 0.25 = competitive (6-4), 0.40 = decisive (10-0)
