"""Deterministic Decimal-only BOQ & Construction Cost Estimation engine.

No binary floating-point arithmetic is used anywhere in this module.
All monetary values are quantized with ROUND_HALF_UP.

Explicit formula contract:
- Cost components attached to a BOQ item represent costs **per 1 BOQ unit**.
  - material: adjusted_qty = qty * (1 + wastage_percent / 100); amount = adjusted_qty * unit_rate
  - equipment: amount = (qty * unit_rate * rental_duration) + operating_cost
  - labor / subcontractor / direct / indirect / overhead / contingency: amount = qty * unit_rate
- If a BOQ item has cost components:
  - direct_unit_cost = sum(component.amount)
  - item_total_cost = boq_quantity * direct_unit_cost
- If a BOQ item has no cost components (simple rate mode):
  - direct_unit_cost = unit_cost
  - item_total_cost = boq_quantity * unit_cost

Estimate roll-up order:
1. direct_cost = sum(item.total_cost)
2. overhead_amount = direct_cost * (overhead_percent / 100)
3. contingency_amount = direct_cost * (contingency_percent / 100)
4. pre_tax_total = direct_cost + overhead_amount + contingency_amount
5. profit_amount:
   - markup: pre_tax_total * (profit_percent / 100)
   - margin: pre_tax_total * (profit_percent / (100 - profit_percent))  [requires profit_percent < 100]
6. selling_price_before_tax = pre_tax_total + profit_amount
7. tax_amount (only when tax_applicable is True):
   - tax_base == 'selling_price': selling_price_before_tax * (tax_percent / 100)
   - tax_base == 'pre_tax_total': pre_tax_total * (tax_percent / 100)
8. final_total = selling_price_before_tax + tax_amount
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP

MONEY_Q = Decimal("0.0001")
QTY_Q = Decimal("0.0001")
PCT_Q = Decimal("0.0001")
HUNDRED = Decimal("100")
ZERO = Decimal("0")
ONE = Decimal("1")


def _q(val: Decimal, quantum: Decimal = MONEY_Q) -> Decimal:
    return val.quantize(quantum, rounding=ROUND_HALF_UP)


def _d(val: Decimal | int | str | None, default: Decimal = ZERO) -> Decimal:
    if val is None:
        return default
    if isinstance(val, Decimal):
        return val
    return Decimal(str(val))


def round_currency(val: Decimal, decimal_places: int = 2) -> Decimal:
    places = max(0, min(decimal_places, 4))
    q = Decimal("1") if places == 0 else Decimal("1." + ("0" * places))
    return _q(_d(val), q)


@dataclass(frozen=True)
class ComponentInput:
    component_type: str
    quantity: Decimal
    unit_rate: Decimal
    wastage_percent: Decimal = ZERO
    rental_duration: Decimal = ONE
    operating_cost: Decimal = ZERO


@dataclass(frozen=True)
class ComponentResult:
    component_type: str
    adjusted_quantity: Decimal
    amount: Decimal


@dataclass(frozen=True)
class ItemInput:
    quantity: Decimal
    unit_cost: Decimal
    components: list[ComponentInput] = field(default_factory=list)


@dataclass(frozen=True)
class ItemResult:
    has_detailed_components: bool
    material_unit_cost: Decimal
    labor_unit_cost: Decimal
    equipment_unit_cost: Decimal
    subcontractor_unit_cost: Decimal
    other_direct_unit_cost: Decimal
    direct_unit_cost: Decimal
    total_cost: Decimal
    component_results: list[ComponentResult]


@dataclass(frozen=True)
class EstimateCalculationResult:
    material_cost_total: Decimal
    labor_cost_total: Decimal
    equipment_cost_total: Decimal
    subcontractor_cost_total: Decimal
    other_direct_cost_total: Decimal
    direct_cost: Decimal
    overhead_amount: Decimal
    contingency_amount: Decimal
    pre_tax_total: Decimal
    profit_method: str
    profit_amount: Decimal
    selling_price_before_tax: Decimal
    tax_applicable: bool
    tax_base: str
    tax_amount: Decimal
    final_total: Decimal
    gross_margin_percent: Decimal
    markup_percent: Decimal
    item_results: list[ItemResult]


def calculate_component(comp: ComponentInput) -> ComponentResult:
    qty = _d(comp.quantity)
    rate = _d(comp.unit_rate)
    wastage = _d(comp.wastage_percent)
    rental = _d(comp.rental_duration, ONE)
    operating = _d(comp.operating_cost, ZERO)

    if qty < ZERO:
        raise ValueError("Component quantity cannot be negative.")
    if rate < ZERO:
        raise ValueError("Component unit rate cannot be negative.")
    if wastage < ZERO or wastage > Decimal("1000"):
        raise ValueError("Wastage percentage must be between 0 and 1000.")
    if rental < ZERO:
        raise ValueError("Rental duration cannot be negative.")
    if operating < ZERO:
        raise ValueError("Operating cost cannot be negative.")

    ctype = comp.component_type.lower()
    if ctype == "material":
        adjusted_qty = _q(qty * (ONE + wastage / HUNDRED), QTY_Q)
        amount = _q(adjusted_qty * rate, MONEY_Q)
    elif ctype == "equipment":
        adjusted_qty = _q(qty * rental, QTY_Q)
        amount = _q((adjusted_qty * rate) + operating, MONEY_Q)
    else:
        adjusted_qty = _q(qty, QTY_Q)
        amount = _q(adjusted_qty * rate, MONEY_Q)

    return ComponentResult(
        component_type=ctype,
        adjusted_quantity=adjusted_qty,
        amount=amount,
    )


def calculate_item(item: ItemInput) -> ItemResult:
    boq_qty = _d(item.quantity)
    fallback_unit_cost = _d(item.unit_cost)

    if boq_qty < ZERO:
        raise ValueError("BOQ item quantity cannot be negative.")
    if fallback_unit_cost < ZERO:
        raise ValueError("BOQ item unit cost cannot be negative.")

    if not item.components:
        unit_cost = _q(fallback_unit_cost, MONEY_Q)
        return ItemResult(
            has_detailed_components=False,
            material_unit_cost=ZERO.quantize(MONEY_Q),
            labor_unit_cost=ZERO.quantize(MONEY_Q),
            equipment_unit_cost=ZERO.quantize(MONEY_Q),
            subcontractor_unit_cost=ZERO.quantize(MONEY_Q),
            other_direct_unit_cost=unit_cost,
            direct_unit_cost=unit_cost,
            total_cost=_q(boq_qty * unit_cost, MONEY_Q),
            component_results=[],
        )

    mat = ZERO
    lab = ZERO
    eqp = ZERO
    sub = ZERO
    oth = ZERO
    comp_results: list[ComponentResult] = []

    for c in item.components:
        res = calculate_component(c)
        comp_results.append(res)
        if res.component_type == "material":
            mat += res.amount
        elif res.component_type == "labor":
            lab += res.amount
        elif res.component_type == "equipment":
            eqp += res.amount
        elif res.component_type == "subcontractor":
            sub += res.amount
        else:
            oth += res.amount

    direct_unit = _q(mat + lab + eqp + sub + oth, MONEY_Q)
    return ItemResult(
        has_detailed_components=True,
        material_unit_cost=_q(mat, MONEY_Q),
        labor_unit_cost=_q(lab, MONEY_Q),
        equipment_unit_cost=_q(eqp, MONEY_Q),
        subcontractor_unit_cost=_q(sub, MONEY_Q),
        other_direct_unit_cost=_q(oth, MONEY_Q),
        direct_unit_cost=direct_unit,
        total_cost=_q(boq_qty * direct_unit, MONEY_Q),
        component_results=comp_results,
    )


def calculate_estimate(
    items: list[ItemInput],
    *,
    overhead_percent: Decimal = ZERO,
    contingency_percent: Decimal = ZERO,
    profit_percent: Decimal = ZERO,
    profit_method: str = "markup",
    tax_applicable: bool = False,
    tax_percent: Decimal = ZERO,
    tax_base: str = "selling_price",
) -> EstimateCalculationResult:
    oh_pct = _d(overhead_percent)
    ct_pct = _d(contingency_percent)
    pr_pct = _d(profit_percent)
    tx_pct = _d(tax_percent)

    for label, pct in [
        ("overhead_percent", oh_pct),
        ("contingency_percent", ct_pct),
        ("profit_percent", pr_pct),
        ("tax_percent", tx_pct),
    ]:
        if pct < ZERO:
            raise ValueError(f"{label} cannot be negative.")

    if profit_method not in {"markup", "margin"}:
        raise ValueError("profit_method must be 'markup' or 'margin'.")
    if profit_method == "margin" and pr_pct >= HUNDRED:
        raise ValueError("Gross margin percentage must be less than 100.")
    if tax_base not in {"selling_price", "pre_tax_total"}:
        raise ValueError("tax_base must be 'selling_price' or 'pre_tax_total'.")

    item_results: list[ItemResult] = []
    mat_total = ZERO
    lab_total = ZERO
    eqp_total = ZERO
    sub_total = ZERO
    oth_total = ZERO
    direct_cost = ZERO

    for item in items:
        res = calculate_item(item)
        item_results.append(res)
        boq_qty = _d(item.quantity)
        if res.has_detailed_components:
            mat_total += _q(boq_qty * res.material_unit_cost, MONEY_Q)
            lab_total += _q(boq_qty * res.labor_unit_cost, MONEY_Q)
            eqp_total += _q(boq_qty * res.equipment_unit_cost, MONEY_Q)
            sub_total += _q(boq_qty * res.subcontractor_unit_cost, MONEY_Q)
            oth_total += _q(boq_qty * res.other_direct_unit_cost, MONEY_Q)
        else:
            oth_total += res.total_cost
        direct_cost += res.total_cost

    direct_cost = _q(direct_cost, MONEY_Q)
    overhead_amount = _q(direct_cost * (oh_pct / HUNDRED), MONEY_Q)
    contingency_amount = _q(direct_cost * (ct_pct / HUNDRED), MONEY_Q)
    pre_tax_total = _q(direct_cost + overhead_amount + contingency_amount, MONEY_Q)

    if profit_method == "markup":
        profit_amount = _q(pre_tax_total * (pr_pct / HUNDRED), MONEY_Q)
    else:
        profit_amount = _q(pre_tax_total * (pr_pct / (HUNDRED - pr_pct)), MONEY_Q)

    selling_price_before_tax = _q(pre_tax_total + profit_amount, MONEY_Q)

    if tax_applicable and tx_pct > ZERO:
        base_amount = (
            selling_price_before_tax if tax_base == "selling_price" else pre_tax_total
        )
        tax_amount = _q(base_amount * (tx_pct / HUNDRED), MONEY_Q)
    else:
        tax_amount = ZERO.quantize(MONEY_Q)

    final_total = _q(selling_price_before_tax + tax_amount, MONEY_Q)

    if selling_price_before_tax > ZERO:
        gross_margin_pct = _q(
            (profit_amount / selling_price_before_tax) * HUNDRED, PCT_Q
        )
    else:
        gross_margin_pct = ZERO.quantize(PCT_Q)

    if pre_tax_total > ZERO:
        markup_pct = _q((profit_amount / pre_tax_total) * HUNDRED, PCT_Q)
    else:
        markup_pct = ZERO.quantize(PCT_Q)

    return EstimateCalculationResult(
        material_cost_total=_q(mat_total, MONEY_Q),
        labor_cost_total=_q(lab_total, MONEY_Q),
        equipment_cost_total=_q(eqp_total, MONEY_Q),
        subcontractor_cost_total=_q(sub_total, MONEY_Q),
        other_direct_cost_total=_q(oth_total, MONEY_Q),
        direct_cost=direct_cost,
        overhead_amount=overhead_amount,
        contingency_amount=contingency_amount,
        pre_tax_total=pre_tax_total,
        profit_method=profit_method,
        profit_amount=profit_amount,
        selling_price_before_tax=selling_price_before_tax,
        tax_applicable=tax_applicable,
        tax_base=tax_base,
        tax_amount=tax_amount,
        final_total=final_total,
        gross_margin_percent=gross_margin_pct,
        markup_percent=markup_pct,
        item_results=item_results,
    )
