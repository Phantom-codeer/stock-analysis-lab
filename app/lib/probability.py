"""Chance that a stock is higher after N trading days - estimated two ways, and tested honestly.

1. Direction model (machine learning)
   Features describe today's setup (returns, distance from moving averages, RSI, MACD, volatility,
   volume, ADX, 52-week position, Nifty's trend, India VIX). Target: is the close N days later
   higher than today (by more than `threshold`)? Two models are averaged - a logistic regression
   (simple, explainable) and a small gradient-boosted tree model (catches non-linear patterns).

   Walk-forward testing: the model is trained only on the past and tested on the following
   period, five times, with a gap of N days so overlapping targets cannot leak the answer.
   Its out-of-sample accuracy, AUC and Brier score are compared with the "base rate" - simply
   predicting how often the stock went up historically.

   Skill-weighted probability: if the model did no better than the base rate in testing, its
   prediction is pulled back to the base rate; the more skill it showed, the more of its own
   view it keeps. That stops a lucky-looking 70% from being shown when the model has no edge.

2. Similar setups (nearest neighbours)
   Find the past days whose setup looked most like today and see what happened next.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from lib import indicators as ind

FEATURE_NAMES = {
    "ret_1": "1-day return", "ret_5": "1-week return", "ret_10": "2-week return",
    "ret_20": "1-month return", "ret_60": "3-month return",
    "dist_sma20": "distance from 20-day avg", "dist_sma50": "distance from 50-day avg",
    "dist_sma200": "distance from 200-day avg", "rsi14": "RSI (14)", "macd_hist": "MACD histogram",
    "bb_pctb": "position in Bollinger band", "atr_pct": "daily range (ATR %)", "vol20": "1-month volatility",
    "vol_ratio": "volatility now vs 3 months", "volume_ratio": "volume vs 20-day avg", "adx": "trend strength (ADX)",
    "di_diff": "trend direction (+DI minus -DI)", "pos_52w": "position in 52-week range",
    "mkt_ret_5": "Nifty 1-week return", "mkt_ret_20": "Nifty 1-month return",
    "mkt_dist_sma200": "Nifty vs its 200-day avg", "rel_strength_20": "1-month return vs Nifty",
    "vix": "India VIX level", "vix_chg_5": "India VIX 1-week change",
}

SIMILARITY_FEATURES = ["ret_20", "ret_60", "dist_sma50", "dist_sma200", "rsi14", "vol20", "pos_52w", "di_diff"]


def build_features(df: pd.DataFrame, market: pd.DataFrame | None = None,
                   vix: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per day describing that day's setup. Uses only information known at that close."""
    d = df if "sma200" in df.columns else ind.add_all(df)
    c = d["Close"]
    f = pd.DataFrame(index=d.index)
    for n in (1, 5, 10, 20, 60):
        f[f"ret_{n}"] = c.pct_change(n)
    for n in (20, 50, 200):
        f[f"dist_sma{n}"] = c / d[f"sma{n}"] - 1
    f["rsi14"] = d["rsi14"] / 100
    f["macd_hist"] = d["hist"] / c
    f["bb_pctb"] = d["bb_pctb"]
    f["atr_pct"] = d["atr14"] / c
    f["vol20"] = d["vol20"]
    f["vol_ratio"] = d["vol20"] / ind.realized_vol(c, 60)
    if (d["Volume"] > 0).mean() > 0.9:
        f["volume_ratio"] = np.log((d["Volume"] + 1) / (d["avg_vol20"] + 1))
    f["adx"] = d["adx"] / 100
    f["di_diff"] = (d["plus_di"] - d["minus_di"]) / 100
    f["pos_52w"] = (c - d["low_252"]) / (d["high_252"] - d["low_252"])
    if market is not None and not market.empty:
        m = market["Close"].reindex(d.index).ffill()
        f["mkt_ret_5"], f["mkt_ret_20"] = m.pct_change(5), m.pct_change(20)
        f["mkt_dist_sma200"] = m / m.rolling(200, min_periods=200).mean() - 1
        f["rel_strength_20"] = f["ret_20"] - f["mkt_ret_20"]
    if vix is not None and not vix.empty:
        v = vix["Close"].reindex(d.index).ffill()
        if v.notna().mean() > 0.8:
            f["vix"], f["vix_chg_5"] = v / 100, v.pct_change(5)
    return f.replace([np.inf, -np.inf], np.nan)


def forward_return(close: pd.Series, horizon: int) -> pd.Series:
    return close.shift(-horizon) / close - 1


def _make_models():
    """Deliberately small, heavily regularised models. Tested on 5 symbols x 3 horizons, bigger
    models ranked no better (AUC ~0.50-0.58 either way) but were far more over-confident."""
    lr = make_pipeline(StandardScaler(), LogisticRegression(C=0.02, max_iter=2000))
    gb = HistGradientBoostingClassifier(max_depth=2, learning_rate=0.03, max_iter=80, min_samples_leaf=150,
                                        l2_regularization=5.0, random_state=0)
    return lr, gb


def _fit_predict(X_tr, y_tr, X_te) -> tuple[np.ndarray, object]:
    lr, gb = _make_models()
    if len(np.unique(y_tr)) < 2:
        p = np.full(len(X_te), float(y_tr.mean()))
        return p, None
    lr.fit(X_tr, y_tr)
    gb.fit(X_tr, y_tr)
    p = 0.5 * lr.predict_proba(X_te)[:, 1] + 0.5 * gb.predict_proba(X_te)[:, 1]
    return p, lr


@dataclass
class ModelReport:
    horizon: int
    threshold: float
    ok: bool = True
    message: str = ""
    p_model: float = float("nan")
    p_final: float = float("nan")
    base_rate: float = float("nan")
    skill_weight: float = 0.0
    accuracy: float = float("nan")
    baseline_accuracy: float = float("nan")
    auc: float = float("nan")
    brier: float = float("nan")
    brier_baseline: float = float("nan")
    confident_accuracy: float = float("nan")
    confident_share: float = float("nan")
    n_train_rows: int = 0
    n_test_rows: int = 0
    test_start: pd.Timestamp | None = None
    calibration: pd.DataFrame = field(default_factory=pd.DataFrame)
    drivers: pd.DataFrame = field(default_factory=pd.DataFrame)
    oos: pd.DataFrame = field(default_factory=pd.DataFrame)
    verdict: str = ""


def skill_weight(auc: float, brier: float, brier_baseline: float) -> float:
    """0 = no edge shown in testing (use the base rate), 1 = clear edge (use the model's number).

    AUC 0.50 is a coin flip; 0.60 is about as good as daily price models get, so that maps to 1.
    If the model's probabilities were also less accurate than the base rate (higher Brier score),
    its weight is halved.
    """
    if not np.isfinite(auc):
        return 0.0
    w = float(np.clip((auc - 0.5) / 0.10, 0, 1))
    if np.isfinite(brier) and np.isfinite(brier_baseline) and brier >= brier_baseline:
        w *= 0.5
    return w


def direction_probability(df: pd.DataFrame, horizon: int = 5, threshold: float = 0.0,
                          market: pd.DataFrame | None = None, vix: pd.DataFrame | None = None,
                          n_splits: int = 5) -> ModelReport:
    """Probability that close[t+horizon] / close[t] - 1 > threshold, with a walk-forward backtest."""
    rep = ModelReport(horizon=horizon, threshold=threshold)
    feats = build_features(df, market, vix)
    fwd = forward_return(df["Close"], horizon)
    usable = feats.dropna(axis=1, thresh=int(len(feats) * 0.7))
    data = usable.join(fwd.rename("fwd")).dropna(subset=list(usable.columns))
    labelled = data.dropna(subset=["fwd"])
    if len(labelled) < 400 or data.empty:
        rep.ok, rep.message = False, "Needs at least ~2.5 years of daily history to train and test fairly."
        return rep
    current = data.iloc[[-1]][usable.columns]
    X, y = labelled[usable.columns].to_numpy(), (labelled["fwd"] > threshold).astype(int).to_numpy()
    n = len(X)

    test_start = max(300, int(n * 0.5))
    fold = (n - test_start) // n_splits
    preds, truth, bases, dates = [], [], [], []
    for k in range(n_splits):
        lo = test_start + k * fold
        hi = n if k == n_splits - 1 else lo + fold
        train_hi = lo - horizon  # gap: training targets must end before the test period starts
        p, _ = _fit_predict(X[:train_hi], y[:train_hi], X[lo:hi])
        preds.append(p)
        truth.append(y[lo:hi])
        bases.append(np.full(hi - lo, y[:train_hi].mean()))
        dates.append(labelled.index[lo:hi])
    p_oos, y_oos, base_oos = np.concatenate(preds), np.concatenate(truth), np.concatenate(bases)

    rep.accuracy = float(((p_oos > 0.5) == y_oos).mean())
    rep.baseline_accuracy = float(((base_oos > 0.5) == y_oos).mean())
    rep.auc = float(roc_auc_score(y_oos, p_oos)) if len(np.unique(y_oos)) == 2 else float("nan")
    rep.brier = float(((p_oos - y_oos) ** 2).mean())
    rep.brier_baseline = float(((base_oos - y_oos) ** 2).mean())
    confident = np.abs(p_oos - 0.5) >= 0.05
    rep.confident_share = float(confident.mean())
    rep.confident_accuracy = float(((p_oos[confident] > 0.5) == y_oos[confident]).mean()) if confident.any() else float("nan")
    rep.n_test_rows, rep.n_train_rows = len(y_oos), n
    rep.test_start = labelled.index[test_start]
    rep.oos = pd.DataFrame({"date": np.concatenate(dates), "p_up": p_oos, "went_up": y_oos})

    bins = pd.qcut(p_oos, q=5, duplicates="drop")
    cal = pd.DataFrame({"pred": p_oos, "actual": y_oos, "bin": bins}).groupby("bin", observed=True)
    rep.calibration = cal.agg(predicted=("pred", "mean"), actual=("actual", "mean"), days=("pred", "size")).reset_index(drop=True)

    p_now, lr = _fit_predict(X, y, current.to_numpy())
    rep.p_model = float(p_now[0])
    rep.base_rate = float(y.mean())
    rep.skill_weight = skill_weight(rep.auc, rep.brier, rep.brier_baseline)
    rep.p_final = rep.base_rate + rep.skill_weight * (rep.p_model - rep.base_rate)

    if lr is not None:
        scaler, logit = lr.named_steps["standardscaler"], lr.named_steps["logisticregression"]
        z = (current.to_numpy()[0] - scaler.mean_) / scaler.scale_
        contrib = logit.coef_[0] * z
        rep.drivers = (pd.DataFrame({"feature": usable.columns, "value": current.to_numpy()[0], "contribution": contrib})
                       .assign(name=lambda t: t["feature"].map(FEATURE_NAMES).fillna(t["feature"]))
                       .reindex(columns=["name", "feature", "value", "contribution"])
                       .sort_values("contribution", key=np.abs, ascending=False).reset_index(drop=True))
    rep.verdict = _verdict(rep)
    return rep


def _verdict(rep: ModelReport) -> str:
    if not np.isfinite(rep.auc) or rep.auc < 0.52:
        return ("No reliable edge: in testing the model did about as well as a coin flip, so the number shown "
                "is essentially the stock's historical base rate.")
    if np.isfinite(rep.brier) and rep.brier >= rep.brier_baseline:
        return ("Mixed: the model ranked up-days slightly better than chance, but its probabilities were less "
                "accurate than simply using the base rate, so it gets little weight. Treat the number as roughly "
                "the base rate.")
    if rep.auc < 0.56:
        return ("Weak edge: the model beat chance slightly in testing. Treat the probability as a small tilt, "
                "not a forecast.")
    return ("Some edge: the model ranked up-days above down-days noticeably better than chance in testing. "
            "Still, markets change - keep position sizes small and use a stop-loss.")


def similar_setups(df: pd.DataFrame, horizon: int, k: int = 40, market: pd.DataFrame | None = None) -> dict:
    """Past days that looked most like today (nearest neighbours) and their returns `horizon` days later.

    Picks are spaced at least `horizon` days apart so one long episode does not fill the sample.
    """
    feats = build_features(df, market)
    cols = [c for c in SIMILARITY_FEATURES if c in feats.columns]
    fwd = forward_return(df["Close"], horizon)
    data = feats[cols].dropna()
    if len(data) < 300:
        return {"ok": False}
    z = (data - data.mean()) / data.std(ddof=0)
    today = z.iloc[-1].to_numpy()
    pool = z.loc[fwd.reindex(z.index).notna()]
    dist = np.sqrt(((pool.to_numpy() - today) ** 2).sum(axis=1))
    order = np.argsort(dist)
    chosen: list[int] = []
    positions = np.array([data.index.get_loc(i) for i in pool.index])
    for i in order:
        if all(abs(positions[i] - positions[j]) >= horizon for j in chosen):
            chosen.append(i)
        if len(chosen) == k:
            break
    picked = pool.index[chosen]
    rets = fwd.reindex(picked).to_numpy() * 100
    all_rets = fwd.reindex(pool.index).dropna().to_numpy() * 100
    return {
        "ok": True, "dates": picked, "returns": rets, "distance": dist[chosen], "n": len(rets),
        "pct_up": float((rets > 0).mean() * 100), "median": float(np.median(rets)), "mean": float(rets.mean()),
        "p10": float(np.percentile(rets, 10)), "p90": float(np.percentile(rets, 90)),
        "all_pct_up": float((all_rets > 0).mean() * 100), "all_median": float(np.median(all_rets)),
        "features": cols,
    }
