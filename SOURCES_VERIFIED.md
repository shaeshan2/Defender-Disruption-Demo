# Original-source verification (November 5, 2026)

Sources checked online for methodology choice. These establish precedent/definitions, not numerical calibration of our synthetic simulator.

1. Baillie et al. (2020) official arXiv abstract: `https://arxiv.org/abs/2002.10667`. CybORG is a work-in-progress autonomous cyber operations research gym representing red/blue decisions in simulation/emulation.
2. CAGE Challenge 4 official GitHub documentation: `https://github.com/cage-challenge/cage-challenge-4/blob/main/documentation/docs/pages/README.md`. Green agents generate legitimate work; Blue penalties are assigned when work fails, including because of Blue response, with mission-related weights.
3. Watkins & Dayan (1992) journal DOI `10.1007/BF00992698`. Tabular Q-learning is incremental and low-compute in a Markov setting. **Optimal convergence in this partially observed simulator is not guaranteed**.
4. Yurcik (2002) IEEE DOI `10.1109/LCN.2002.1181776`. Crafted packets can selectively trigger Snort IDS alarms; not evidence that any particular commercial autonomous defender necessarily blocks a target.
5. NIST SP 800-61 revision 3, published April 2025, `https://csrc.nist.gov/pubs/sp/800/61/r3/final`. Focus is incident response, impact reduction and recovery.
6. Da Silva (September 2026), `https://www.preprints.org/manuscript/202609.1963`, is a **concept paper, not peer reviewed**. Reversibility and timing are proposals, not established comparison outcomes.
7. Zhang, Goel & Ahmad (2026) `https://doi.org/10.1016/j.eswa.2026.132741`, Expert Systems with Applications 326 article 132741. Their counter-policy is internal to defender's dual-policy control, distinct from an external Red agent optimized for Blue-caused legitimate-service disruption.
8. IEEE Author Center Journals: `https://journals.ieeeauthorcenter.ieee.org/create-your-ieee-journal-article/create-the-text-of-your-article/structure-your-article/`. Methods describe the how and why; Results report observed data; Discussion interprets findings.

The full texts of every paper in the existing reference list were **not** independently audited line by line. In particular the precise '18 identities' numerical detail attributed to Enriquez should be checked against the original full SANS report before retaining it in a final paper. Do not convert this source-check list into a claim that all manuscript assertions were validated.
