from prediction.form_rules import validate, rules_table
from prediction.lookup import build_prefill
print(rules_table()[["feature", "kind", "min", "max", "required"]].to_string(index=False))
ok = {"grid_position": 3, "grid_front_row": 0, "grid_pitlane_start": 0, "ctx_home_race": 0, "ctx_field_size": 20,
      "ctx_driver_age": 27.5, "ctx_driver_races_before": 80, "stand_driver_points_before": 120, "stand_con_points_before": 200}
not_available = {f for f in ["quali_position","quali_q1_gap_pct","quali_grid_penalty","drv_podium_rate_last10",
    "drv_avg_finish_last10","drv_dnf_rate_last10","con_podium_rate_last10","con_avg_finish_last10","con_dnf_rate_last10",
    "stand_driver_rank_before","stand_con_rank_before"]}
r = validate(ok, not_available=not_available)
assert r["ok"], r["errors"]
front_row_error = validate(dict(ok, grid_position=2), not_available=not_available)
assert front_row_error["errors"].get("grid_front_row") == (
    "Front-row start: choose Yes for grid positions 1 or 2, and No for positions 3 or higher."
), front_row_error["errors"]
bad = dict(ok, grid_position=99, ctx_driver_age=None)
r2 = validate(bad); assert not r2["ok"]; print(r2["errors"])

blank_required = validate(dict(ok, grid_position=None), not_available=not_available)
assert blank_required["errors"].get("grid_position") == "Grid position: a value is required."

penalty_case = dict(ok, grid_position=12, grid_front_row=0, quali_position=11, quali_grid_penalty=0)
default_sources = {f: "default" for f in ("grid_position", "quali_position", "quali_grid_penalty")}
known_sources = {f: "data" for f in ("grid_position", "quali_position", "quali_grid_penalty")}
default_warning = validate(penalty_case, not_available=not_available, feature_sources=default_sources)
known_warning = validate(penalty_case, not_available=not_available, feature_sources=known_sources)
assert not any("Grid penalty" in warning for warning in default_warning["warnings"])
assert any("Grid penalty" in warning for warning in known_warning["warnings"])
print("PASS")