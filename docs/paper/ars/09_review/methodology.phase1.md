## Contract Paraphrase

D1 (methodology_rigor): Through a methodology-rigor lens, this is the core question of whether the forecasting design is free of look-ahead information, whether tuning and preprocessing use only past data, whether the significance tests match the structure of each comparison, and whether the analysis could be reproduced from the description. I own this dimension.

D2 (domain_accuracy): This asks whether prior studies and the institutions of the market are described correctly. It matters to methodology because variable definitions depend on what the institutions disclose and when, but the domain seat scores it.

D3 (argumentative_coherence): This asks whether the conclusions follow from the statistics reported for them. From a methods standpoint the usual failures are reading a non-significant difference as equivalence and reading predictive importance as explanation. I share this dimension with the adversarial seat.

D4 (cross_disciplinary_relevance): This asks whether the work is accessible and its adjacent-field claims substantiated. It is outside my scoring remit.

D5 (writing_and_structure): This asks whether the exposition, tables and figures make the work easy to follow. For methods, clear definitions of every metric matter, but the editorial seat scores it.

D6 (venue_fit_and_contribution): This asks whether the contribution is original and fits the readership. It is outside my scoring remit.

## Scoring Plan

### D1: methodology_rigor
dimension_id: D1
what_to_look_for: leakage-free temporal evaluation with preprocessing and tuning fit only on past data; test procedures matched to the comparison structure such as nested versus non-nested models and dependence across forecast errors; uncertainty and sensitivity for headline comparisons; handling of missing data and its interaction with model classes; enough specification to reproduce
what_triggers_block: a core performance or comparison claim rests on an evaluation that uses future information, or on a significance test whose assumptions are violated in a way that could reverse the reported conclusion
what_triggers_warn: a headline comparison is reported without sensitivity to the dependence or variance choices behind its p-value, or a test is used without justification for the comparison structure, while the main conclusions remain plausible
what_triggers_fatal: the evaluation design is contaminated by future information throughout, so no reported out-of-sample result can be taken as a forecast

### D3: argumentative_coherence
dimension_id: D3
what_to_look_for: whether each conclusion follows from the statistics reported for it; whether non-significance is read as absence of difference; whether predictive attribution is kept separate from explanation; whether summary sections restate results without strengthening them
what_triggers_block: a central conclusion is contradicted by the paper's own reported statistics
what_triggers_warn: a conclusion goes beyond what the reported statistics license, such as reading non-significance as equivalence or predictive importance as explanation, without changing the main findings
what_triggers_fatal: the central thesis inverts the evidence, so that the reported analyses support the opposite of the stated claim

criteria_binding_unavailable

[CONTRACT-ACKNOWLEDGED]
