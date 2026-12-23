#!/usr/bin/env python3
"""Macro calculator and 10-day adjuster following the method distilled from
谭成义's diet videos (see references/diet-kb.md). Standard library only.

Usage:
  python macro_calc.py plan --weight 105 --height 185 --sex m --sessions 4 --goal cut
  python macro_calc.py adjust --weight-start 105 --weight-end 104.2 --days 10 \
      --carbs 260 --hunger slight [--training-drop]

  plan options:  --goal cut|maintain|bulk   --build easy_gain|normal|easy_lean
  adjust options: --hunger very|slight|none   (很饿 / 微微饿 / 不饿发沉)
Add --json for machine-readable output.
"""
import argparse, json, sys

# 001: per-kg factors by weekly training sessions (2,3,4,5+)
TABLE = {
    "m": {"carb": [2.2, 2.5, 3.0, 3.5], "fat": [0.8, 0.9, 1.0, 1.0]},
    "f": {"carb": [2.0, 2.2, 2.5, 3.0], "fat": [1.0, 1.1, 1.15, 1.2]},
}
PROTEIN = [1.4, 1.6, 1.7, 1.8]
CARB_SPLIT = [("早餐", 0.20), ("午餐", 0.30), ("练前餐", 0.30), ("练后餐", 0.20)]


def tier(sessions):
    return min(max(sessions, 2), 5) - 2


def plan(a):
    i = tier(a.sessions)
    carb_f, fat_f, pro_f = TABLE[a.sex]["carb"][i], TABLE[a.sex]["fat"][i], PROTEIN[i]
    notes = []
    bmi = a.weight / (a.height / 100) ** 2 if a.height else None
    heavy = (bmi is not None and bmi >= 28) or a.build == "easy_gain"

    warnings = []
    if heavy and a.goal in ("maintain", "bulk"):
        # 大体重维持/增肌同样不能直接套低体脂系数
        carb_f = min(carb_f, 2.5)
        pro_f = max(pro_f, 1.6)
        fat_f = 0.65 if a.sex == "m" else 0.75
        notes.append("BMI≥28 或易胖：维持/增肌也套用大体重修正（碳水≤2.5、蛋白≥1.6、脂肪0.65/女0.75），不直接套低体脂人群系数。")
        if a.goal == "bulk":
            warnings.append("BMI≥28 时不建议直接增肌：先减脂或维持、保训练强度，体脂降下来再谈增肌。")
    elif a.goal == "cut" and heavy:
        # 031: 易胖从 2.5 起步；整理者调整：大体重减脂期蛋白偏高、脂肪取 0.6–0.8 区间
        carb_f = min(carb_f, 2.5)
        pro_f = max(pro_f, 1.6)
        fat_f = 0.65 if a.sex == "m" else 0.75
        notes.append("BMI≥28 或易胖：碳水取 2.5 起步，蛋白不低于 1.6，脂肪取 0.65（女 0.75）——系数原本来自低体脂人群，大体重直接套会偏多。")
    elif a.goal == "maintain":
        carb_f += 0.5
        notes.append("维持：在减脂表基础上碳水 +0.5，按体重稳定与否再微调。")
    elif a.goal == "bulk":
        carb_f = max(carb_f + 0.5, 3.5 if a.build == "easy_lean" else 3.0)
        pro_f, fat_f = 1.6, (0.7 if a.sex == "m" else 0.8)
        notes.append("增肌：他的说法是增肌靠训练强度而不是猛吃，碳水按饥饿感波浪式上调，保持微微饥饿。")

    c, p, f = round(a.weight * carb_f), round(a.weight * pro_f), round(a.weight * fat_f)
    kcal = c * 4 + p * 4 + f * 9
    floor = 1600 if a.sex == "m" else 1200
    if kcal < floor:
        warnings.append(f"⚠️ 算出约 {kcal} kcal，低于粗略下限 {floor} kcal（{'男' if a.sex=='m' else '女'}）。不要直接执行：先把热量抬到下限以上（优先加碳水），或咨询医生/营养师。")
    meals = [(n, round(c * s)) for n, s in CARB_SPLIT]
    out = {
        "weight": a.weight, "bmi": round(bmi, 1) if bmi else None,
        "factors_g_per_kg": {"carb": carb_f, "protein": pro_f, "fat": fat_f},
        "daily_g": {"carb": c, "protein": p, "fat": f}, "kcal": kcal,
        "rest_day_carb_g": round(c * 0.75),
        "carb_by_meal_g": meals, "protein_per_meal_g": round(p / 4),
        "notes": notes, "warnings": warnings,
    }
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2)); return
    print(f"体重 {a.weight} kg" + (f"，BMI {out['bmi']}" if bmi else ""))
    print(f"系数(g/kg)：碳水 {carb_f} / 蛋白 {pro_f} / 脂肪 {fat_f}")
    print(f"每天：碳水 {c} g，蛋白 {p} g，脂肪 {f} g，约 {kcal} kcal")
    print(f"休息日碳水：约 {out['rest_day_carb_g']} g（很饿就不减）")
    print("碳水分餐：" + "，".join(f"{n} {g} g" for n, g in meals) + f"；蛋白每餐约 {out['protein_per_meal_g']} g")
    for n in notes:
        print("注：" + n)
    for w in warnings:
        print(w)


def adjust(a):
    loss = a.weight_start - a.weight_end
    pct_week = loss / a.weight_start * 100 / a.days * 7
    step = round(a.weight_end * 0.25)  # 他的规则：每次调 0.2–0.3 g/kg
    if a.training_drop or pct_week > 1.0:
        delta, why = step, "掉得太快或训练重量明显下滑：先保训练强度，碳水往回加。"
    elif pct_week < 0.4 and a.hunger != "very":
        delta, why = -step, "掉得太慢且不是很饿：碳水下调一档。"
    elif pct_week < 0.4 and a.hunger == "very":
        delta, why = 0, "掉得慢但很饿：先不动，检查是否有吃多/记录不准，再观察 10 天。"
    elif a.hunger == "very":
        delta, why = step // 2, "速度合适但很饿：碳水小幅上调，波浪式地拉高。"
    elif a.hunger == "none":
        delta, why = -(step // 2), "速度合适但一直不饿、发沉：碳水小幅下调，养一养。"
    else:
        delta, why = 0, "速度合适、微微饥饿：最佳状态，不动。"
    new = a.carbs + delta
    out = {"weekly_loss_pct": round(pct_week, 2), "weekly_loss_kg": round(loss / a.days * 7, 2),
           "carb_change_g": delta, "new_carb_g": new, "reason": why,
           "recalc_hint": "体重比起始时变化≥3 kg，用新体重重新跑 plan。" if abs(loss) >= 3 else ""}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2)); return
    print(f"每周变化：{out['weekly_loss_kg']} kg（体重的 {out['weekly_loss_pct']}%）")
    print(f"建议：碳水 {a.carbs} → {new} g（{delta:+d} g）")
    print("理由：" + why)
    if out["recalc_hint"]:
        print(out["recalc_hint"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--weight", type=float, required=True)
    p.add_argument("--height", type=float)
    p.add_argument("--sex", choices=["m", "f"], default="m")
    p.add_argument("--sessions", type=int, default=4, help="每周训练次数")
    p.add_argument("--goal", choices=["cut", "maintain", "bulk"], default="cut")
    p.add_argument("--build", choices=["easy_gain", "normal", "easy_lean"], default="normal")
    p.add_argument("--json", action="store_true")
    d = sub.add_parser("adjust")
    d.add_argument("--weight-start", type=float, required=True)
    d.add_argument("--weight-end", type=float, required=True)
    d.add_argument("--days", type=int, default=10)
    d.add_argument("--carbs", type=int, required=True, help="当前每日碳水 g")
    d.add_argument("--hunger", choices=["very", "slight", "none"], default="slight")
    d.add_argument("--training-drop", action="store_true")
    d.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if a.cmd == "plan" and (a.weight <= 0 or (a.height is not None and a.height <= 0) or a.sessions < 0):
        ap.error("体重/身高必须为正数，训练次数不能为负")
    if a.cmd == "adjust" and (a.weight_start <= 0 or a.weight_end <= 0 or a.days <= 0 or a.carbs < 0):
        ap.error("体重、天数必须为正数，碳水不能为负")
    plan(a) if a.cmd == "plan" else adjust(a)


if __name__ == "__main__":
    main()
