from pydantic import BaseModel


class PolicyMetrics(BaseModel):
    simulated_net_recovered_inr: float
    simulated_recovery_rate: float
    incremental_recovery_vs_baseline: float
    intervention_cost_inr: float
    net_simulated_value_inr: float
    ci_lower_95: float
    ci_upper_95: float


class MetricsComparisonResponse(BaseModel):
    retry_ledger: PolicyMetrics
    baseline: PolicyMetrics
    note: str = "All figures are SIMULATED under the documented BankSimulator and do not represent real production revenue."