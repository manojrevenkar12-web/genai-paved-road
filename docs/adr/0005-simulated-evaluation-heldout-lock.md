# 5. Evaluate on a simulated company, with a held-out lock

**Context.** The claims here would need months of real traffic to measure. A simulation can compare designs on identical traffic and luck, but it invites tuning until the numbers look good.

**Decision.** The world's truth lives in `config/world.yaml`, and the platform never reads it. Designs are the same platform with parts switched off. Dev seeds were used for tuning. Held-out seeds have new attack families, new name origins and different outages, and ran once. Their report and the decision code are hashed in `reports/heldout.lock`, which CI checks.

**Consequences.**
- The numbers are as good as the assumptions in `world.yaml`, and the README says so.
- A held-out result that looks worse than dev (screen catch rate, personal data to vendors) stays in the README.
