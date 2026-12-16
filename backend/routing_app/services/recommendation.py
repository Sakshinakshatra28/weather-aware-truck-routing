"""
Route recommendation service.

Strictly compares routes in the required priority order:
  1. Safe routes (0 No Travel checkpoints) always outrank unsafe routes.
  2. Fewest Severe miles.
  3. Fewest High-risk miles.
  4. Lowest average risk.
  5. Shortest travel time.
"""

from __future__ import annotations

from typing import Any


def _route_sort_key(route: dict[str, Any]) -> tuple:
    summary = route["risk_summary"]
    return (
        1 if summary["has_no_travel"] else 0,
        float(summary["no_travel_miles"]),
        float(summary["severe_miles"]),
        float(summary["high_miles"]),
        float(summary["average_risk"]),
        float(route["duration_minutes"]),
    )


def _format_duration(minutes: float) -> str:
    total_mins = max(0, int(round(minutes)))
    hours = total_mins // 60
    mins = total_mins % 60
    if hours == 0:
        return f"{mins}m"
    return f"{hours}h {mins}m"


def _explain_winner(winner: dict[str, Any], others: list[dict[str, Any]]) -> str:
    w_sum = winner["risk_summary"]
    if w_sum["has_no_travel"]:
        return (
            f"UNSAFE — NO SAFE ROUTE AVAILABLE: All route options encounter "
            f"No Travel conditions. {winner['name']} has the fewest No Travel "
            f"miles ({w_sum['no_travel_miles']:.1f} mi), {w_sum['severe_miles']:.1f} "
            f"Severe miles, and {w_sum['high_miles']:.1f} High-risk miles, but "
            f"dispatch is NOT recommended until weather clears."
        )

    if not others:
        return (
            f"{winner['name']} is safe with {w_sum['severe_miles']:.1f} Severe miles, "
            f"{w_sum['high_miles']:.1f} High-risk miles, and an average risk score "
            f"of {w_sum['average_risk']:.2f}."
        )

    reasons: list[str] = []
    unsafe_others = [r for r in others if r["risk_summary"]["has_no_travel"]]
    safe_others = [r for r in others if not r["risk_summary"]["has_no_travel"]]

    if unsafe_others:
        names = ", ".join(r["name"] for r in unsafe_others)
        reasons.append(f"avoids No Travel conditions affecting {names}")

    if safe_others:
        # Determine highest-priority criterion that differentiates winner from safe alternatives
        min_other_severe = min(r["risk_summary"]["severe_miles"] for r in safe_others)
        min_other_high = min(r["risk_summary"]["high_miles"] for r in safe_others)
        min_other_avg = min(r["risk_summary"]["average_risk"] for r in safe_others)

        if w_sum["severe_miles"] < min_other_severe:
            reasons.append(
                f"has the fewest Severe-risk miles ({w_sum['severe_miles']:.1f} mi vs "
                f"{min_other_severe:.1f}+ mi on alternatives)"
            )
        elif w_sum["high_miles"] < min_other_high:
            reasons.append(
                f"ties for fewest Severe miles ({w_sum['severe_miles']:.1f} mi) and has "
                f"the fewest High-risk miles ({w_sum['high_miles']:.1f} mi vs "
                f"{min_other_high:.1f}+ mi)"
            )
        elif w_sum["average_risk"] < min_other_avg:
            reasons.append(
                f"ties on Severe ({w_sum['severe_miles']:.1f} mi) and High-risk "
                f"({w_sum['high_miles']:.1f} mi) miles, with the lowest average risk "
                f"score ({w_sum['average_risk']:.2f} vs {min_other_avg:.2f}+)"
            )
        else:
            reasons.append(
                f"matches alternatives on Severe ({w_sum['severe_miles']:.1f} mi), "
                f"High ({w_sum['high_miles']:.1f} mi), and average risk "
                f"({w_sum['average_risk']:.2f}), and offers the shortest travel time "
                f"({_format_duration(winner['duration_minutes'])})"
            )

    explanation = (
        f"Recommended: {winner['name']} because it " + " and ".join(reasons) + "."
    )
    if w_sum["unknown_checkpoints"] > 0:
        explanation += (
            f" Note: {w_sum['unknown_checkpoints']} checkpoint(s) had unavailable "
            f"weather forecast data."
        )
    return explanation


def recommend_routes(routes: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Rank routes strictly by safety & risk priority and select the recommended route.

    Mutates copies of route dicts with `rank`, `is_recommended`, `unsafe_reason`,
    and returns a structured recommendation payload.
    """
    if not routes:
        raise ValueError("At least one route is required for recommendation.")

    ranked = sorted(routes, key=_route_sort_key)
    winner = ranked[0]
    others = ranked[1:]

    for idx, route in enumerate(ranked, start=1):
        route["rank"] = idx
        route["is_recommended"] = idx == 1
        summary = route["risk_summary"]
        if summary["has_no_travel"]:
            route["safety_status"] = "UNSAFE - NO TRAVEL"
            route["unsafe_reason"] = (
                f"Contains {summary['no_travel_checkpoints']} No Travel checkpoint(s) "
                f"({summary['no_travel_miles']:.1f} mi): "
                + " | ".join(summary["safety_warnings"][:3])
            )
        else:
            route["safety_status"] = "SAFE"
            route["unsafe_reason"] = None

    all_unsafe = all(r["risk_summary"]["has_no_travel"] for r in ranked)
    explanation = _explain_winner(winner, others)

    return {
        "recommended_route_id": winner["id"],
        "recommended_route_name": winner["name"],
        "all_routes_unsafe": all_unsafe,
        "explanation": explanation,
        "priority_order": [
            "No Travel exclusion (unsafe routes flagged & deprioritized)",
            "1. Fewest Severe miles",
            "2. Fewest High-risk miles",
            "3. Lowest average risk",
            "4. Shortest travel time",
        ],
        "ranked_routes": ranked,
    }
