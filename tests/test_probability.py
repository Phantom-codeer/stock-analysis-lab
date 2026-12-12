import numpy as np
import pytest

from lib import montecarlo as mc
from lib import probability as prob


def test_features_use_no_future_data(random_walk):
    full = prob.build_features(random_walk)
    cut = prob.build_features(random_walk.iloc[:1500])
    common = cut.dropna().index
    assert np.allclose(full.loc[common].to_numpy(), cut.loc[common].to_numpy(), equal_nan=True)


def test_random_walk_model_shows_no_edge(random_walk):
    rep = prob.direction_probability(random_walk, horizon=5)
    assert rep.ok
    assert 0.4 < rep.auc < 0.6
    assert rep.skill_weight < 1
    assert abs(rep.p_final - rep.base_rate) <= abs(rep.p_model - rep.base_rate) + 1e-12
    assert rep.calibration["days"].sum() == rep.n_test_rows


def test_skill_weight_rules():
    assert prob.skill_weight(0.50, 0.25, 0.25) == 0
    assert prob.skill_weight(0.60, 0.24, 0.25) == pytest.approx(1)
    assert prob.skill_weight(0.60, 0.26, 0.25) == pytest.approx(0.5)
    assert prob.skill_weight(float("nan"), 0.2, 0.25) == 0


def test_short_history_is_refused(random_walk):
    assert not prob.direction_probability(random_walk.iloc[:300], horizon=5).ok


def test_similar_setups(random_walk):
    out = prob.similar_setups(random_walk, horizon=20, k=30)
    assert out["ok"] and out["n"] == 30
    days = sorted(random_walk.index.get_indexer(out["dates"]))
    assert min(np.diff(days)) >= 20


def test_simulation_zero_drift_keeps_expected_price(random_walk):
    sim = mc.simulate(random_walk["Close"], 63, n_paths=20000)
    assert sim.paths.shape == (20000, 64)
    assert abs(sim.paths[:, -1].mean() / sim.start_price - 1) < 0.02


def test_touch_probabilities_are_consistent(random_walk):
    sim = mc.simulate(random_walk["Close"], 126)
    t = mc.target_table(sim, [10, 30, -10])
    assert (t["p_touch"] >= t["p_end_beyond"]).all()
    assert t.loc[t.move_pct == 10, "p_touch"].iloc[0] > t.loc[t.move_pct == 30, "p_touch"].iloc[0]
    res = mc.target_before_stop(sim, sim.start_price * 1.1, sim.start_price * 0.9)
    assert abs(res["p_target_first"] + res["p_stop_first"] + res["p_neither"] - 100) < 1e-9


def test_analytic_touch_matches_symmetric_case():
    up = mc.analytic_touch(10, 0.25, 126)
    assert 0 < up < 100
    assert mc.analytic_touch(20, 0.25, 126) < up
    assert mc.analytic_touch(10, 0.25, 252) > up


def test_horizon_volatility_sits_between_now_and_long_run(random_walk):
    sim = mc.simulate(random_walk["Close"], 126)
    lo, hi = sorted([sim.sigma_now_annual, sim.sigma_longrun_annual])
    assert lo - 1e-12 <= sim.sigma_horizon_annual <= hi + 1e-12
    realised = np.log(sim.paths[:, 1:] / sim.paths[:, :-1]).std() * np.sqrt(252)
    assert abs(realised - sim.sigma_horizon_annual) / sim.sigma_horizon_annual < 0.1
