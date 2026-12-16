# Home Credit – Credit Risk Model Stability

End-to-end credit default model: PostgreSQL data engineering, stable models
validated forward in time, a FastAPI service and a Power BI dashboard.

**Status:** Phase 0 complete (Docker environment, raw data loaded into PostgreSQL,
validation splits and core metrics with tests).

# Problem Framing & Business Objective

Context: Consumer lenders rely on automated credit scoring to expand loan access to applicants with limited traditional credit history. However, macroeconomic shifts can cause models to degrade months after deployment.

Decision: Predict the probability of loan default at application time (date_decision) to route applicants into auto-approval, manual underwriting, or decline tiers.

Success Criteria: Maximize Gini discrimination while minimizing performance decay and week-to-week volatility over future time windows (WEEK_NUM), subject to asymmetric default vs. approval costs and regulatory explainability.

## Run it
1. Install Docker Desktop and download the Kaggle data into `data/raw/`.
2. `copy .env.example .env` and set a password.
3. `docker compose build` then `docker compose up -d`
4. `docker compose run --rm pipeline python -m src.load_raw`
5. `docker compose run --rm pipeline python -m pytest tests`