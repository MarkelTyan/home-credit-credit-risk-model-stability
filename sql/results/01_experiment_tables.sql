-- Tables for splits and experiment results.
-- Safe to re-run: CREATE TABLE IF NOT EXISTS never touches existing tables or data.
-- To change a table's definition later, DROP it first.
-- No semicolons inside comments: the notebook splits this file on them.

-- Which fold scores each case. Fully determined by src/validation.py.
CREATE TABLE IF NOT EXISTS results.split_assignment (
    case_id       bigint   PRIMARY KEY,
    week_num      smallint NOT NULL,
    sample        text     NOT NULL CHECK (sample IN ('development', 'holdout')),
    forward_block text,      -- forward fold that scores this case, e.g. forward_39_48 (NULL for weeks 0-38 and the holdout)
    grouped_fold  smallint   -- grouped fold that scores this case, 0-4 (NULL for the holdout)
);

-- One row per experiment (model + feature set), with its summary scores.
CREATE TABLE IF NOT EXISTS results.experiment_runs (
    run_id                   text PRIMARY KEY,      -- e.g. p2_depth0_lgbm
    phase                    smallint NOT NULL,
    feature_set              text NOT NULL,         -- e.g. depth0
    model                    text NOT NULL,         -- logreg, lgbm, xgb
    params                   jsonb,                 -- hyperparameters, as JSON
    n_features               integer,
    gini_mean                double precision,      -- mean of the 4 forward-fold Ginis
    ks_mean                  double precision,
    weekly_gini_mean         double precision,      -- weeks 39-78, each scored by the fold that predicted it
    weekly_gini_slope        double precision,
    weekly_gini_residual_std double precision,
    notes                    text,
    created_at               timestamptz NOT NULL DEFAULT now()
);

-- Scores per forward fold.
CREATE TABLE IF NOT EXISTS results.cv_fold_metrics (
    run_id         text REFERENCES results.experiment_runs ON DELETE CASCADE,
    fold           text,
    n_valid        integer,
    n_defaults     integer,
    gini           double precision,
    ks             double precision,
    pr_auc         double precision,
    best_iteration integer,            -- tree models only
    train_seconds  double precision,
    PRIMARY KEY (run_id, fold)
);

-- Gini per validation week (the stability view).
CREATE TABLE IF NOT EXISTS results.cv_weekly_gini (
    run_id     text REFERENCES results.experiment_runs ON DELETE CASCADE,
    week_num   smallint,
    fold       text NOT NULL,
    n_cases    integer,
    n_defaults integer,
    gini       double precision,
    used       boolean,                -- counted in trend statistics (at least 50 defaults)
    PRIMARY KEY (run_id, week_num)
);

-- Out-of-fold scores: one row per validation case per run.
CREATE TABLE IF NOT EXISTS results.cv_predictions (
    run_id  text REFERENCES results.experiment_runs ON DELETE CASCADE,
    case_id bigint,
    fold    text NOT NULL,
    score   real NOT NULL,
    PRIMARY KEY (run_id, case_id)
);

-- Holdout scores per case and model version: raw score, calibrated PD and decision band (Phase 6, Power BI).
CREATE TABLE IF NOT EXISTS results.holdout_scores (
    version text,
    case_id bigint,
    score   real,
    pd      real,
    band    text CHECK (band IN ('approve', 'review', 'decline')),
    PRIMARY KEY (version, case_id)
);

-- Top reasons (up to 4) per referred or declined holdout case: reason code and summed SHAP (log-odds).
CREATE TABLE IF NOT EXISTS results.holdout_reasons (
    version      text,
    case_id      bigint,
    band         text,
    rank         smallint,
    reason_code  text,
    contribution real,
    PRIMARY KEY (version, case_id, rank)
);
-- Group metrics by gender on the holdout (gender is not a model input).
CREATE TABLE IF NOT EXISTS results.fairness_holdout (
    version text,
    grp     text,
    metric  text,
    value   double precision,
    PRIMARY KEY (version, grp, metric)
);