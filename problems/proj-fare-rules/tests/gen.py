"""Sinh test cho proj-fare-rules. Chạy: python judge/judge.py gentests problems/proj-fare-rules
Oracle độc lập viết lại theo docs/business-rules.md mục 4–5."""
HOUR = 3600
FEE_CANCEL = {"ECONOMY": 500000, "BUSINESS": 300000}
FEE_CHANGE = {"ECONOMY": 350000, "BUSINESS": 0}
RANK = {"ECONOMY": 0, "BUSINESS": 1}
STATUSES = ("SCHEDULED", "DELAYED", "CANCELLED", "RESCHEDULED")
TICKET_STATES = ("ISSUED", "CANCEL_REQUESTED", "REFUNDING", "REFUNDED", "REFUND_REJECTED", "EXCHANGED")


def airline_event(status, delay):
    return status in ("CANCELLED", "RESCHEDULED") or (status == "DELAYED" and delay >= 3 * HOUR)


def cancel(cls, price, secs, status, delay, state):
    if state != "ISSUED":
        return "ERR 245"
    event = airline_event(status, delay)
    if event:
        if secs <= 0:
            return "ERR 241"
        return "OK 0 %d" % price
    if secs < 3 * HOUR or (cls == "ECONOMY" and secs < 24 * HOUR):
        return "ERR 241"
    fee = FEE_CANCEL[cls]
    return "OK %d %d" % (fee, max(0, price - fee))


def change(cls, price, secs, status, delay, state, same_route, new_cls, new_price):
    if state != "ISSUED":
        return "ERR 245"
    event = airline_event(status, delay)
    if event:
        if secs <= 0:
            return "ERR 242"
    elif secs < 3 * HOUR:
        return "ERR 242"
    if not same_route:
        return "ERR 243"
    if RANK[new_cls] < RANK[cls]:
        return "ERR 244"
    if event and new_cls == cls:
        return "OK 0 0 0"
    fee = 0 if event else FEE_CHANGE[cls]
    diff = max(0, new_price - price)
    return "OK %d %d %d" % (fee, diff, fee + diff)


def expected(data):
    out = []
    for raw in data.decode().split("\n")[:-1]:
        t = raw.split()
        if not t:
            out.append("ERR 200")
            continue
        try:
            if t[0] == "CANCEL" and len(t) == 7:
                cls, price, secs, status, delay, state = t[1], int(t[2]), int(t[3]), t[4], int(t[5]), t[6]
                bad = cls not in RANK or price < 0 or status not in STATUSES or delay < 0
                out.append("ERR 200" if bad else cancel(cls, price, secs, status, delay, state))
            elif t[0] == "CHANGE" and len(t) == 10:
                cls, price, secs, status, delay, state = t[1], int(t[2]), int(t[3]), t[4], int(t[5]), t[6]
                same, new_cls, new_price = t[7], t[8], int(t[9])
                bad = (cls not in RANK or new_cls not in RANK or price < 0 or new_price < 0 or status not in STATUSES or delay < 0 or same not in ("0", "1"))
                out.append("ERR 200" if bad else change(cls, price, secs, status, delay, state, same == "1", new_cls, new_price))
            else:
                out.append("ERR 200")
        except ValueError:
            out.append("ERR 200")
    return "\n".join(out) + "\n"


def case(*lines):
    return ("\n".join(lines) + "\n").encode()


def C(cls="ECONOMY", price=1000000, secs=90000, status="SCHEDULED", delay=0, state="ISSUED"):
    return "CANCEL %s %d %d %s %d %s" % (cls, price, secs, status, delay, state)


def X(cls="ECONOMY", price=1000000, secs=90000, status="SCHEDULED", delay=0, state="ISSUED", same=1, new_cls="ECONOMY", new_price=1200000):
    return "CHANGE %s %d %d %s %d %s %d %s %d" % (cls, price, secs, status, delay, state, same, new_cls, new_price)


def generate(rng):
    T = []
    T.append(("basic_cancel_economy", case(C(secs=90000), C(secs=90000, price=400000), C(secs=90000, price=500000), C(secs=90000, price=600000))))
    T.append(("basic_cancel_business", case(C("BUSINESS", 2000000, 90000), C("BUSINESS", 300000, 90000), C("BUSINESS", 200000, 90000), C("BUSINESS", 2000000, 20000))))
    T.append(("basic_change_economy", case(X(), X(new_price=1000000), X(new_price=800000), X(new_cls="BUSINESS", new_price=2400000))))
    T.append(("basic_change_business", case(X("BUSINESS", 2400000, new_cls="BUSINESS", new_price=2400000), X("BUSINESS", 2400000, new_cls="BUSINESS", new_price=3000000),
                                          X("BUSINESS", 2400000, new_cls="ECONOMY", new_price=500000))))
    T.append(("basic_airline_cancelled", case(C(status="CANCELLED", secs=2 * HOUR), C("BUSINESS", 3000000, 100, "CANCELLED"), C(status="RESCHEDULED", secs=HOUR),
                                              X(status="CANCELLED", secs=2 * HOUR, new_price=5000000))))
    cancel_secs = [-1000, -1, 0, 1, 60, 3 * HOUR - 1, 3 * HOUR, 3 * HOUR + 1, 12 * HOUR, 24 * HOUR - 1, 24 * HOUR, 24 * HOUR + 1, 7 * 86400]
    T.append(("edge_cancel_time_window_economy", case(*[C("ECONOMY", 1000000, s) for s in cancel_secs])))
    T.append(("edge_cancel_time_window_business", case(*[C("BUSINESS", 1000000, s) for s in cancel_secs])))
    T.append(("edge_change_time_window", case(*[X(cls, 1000000, s) for cls in ("ECONOMY", "BUSINESS") for s in cancel_secs])))
    prices = [0, 1, 299999, 300000, 300001, 499999, 500000, 500001, 800000, 10 ** 7]
    T.append(("edge_cancel_fee_vs_price_economy", case(*[C("ECONOMY", p) for p in prices])))
    T.append(("edge_cancel_fee_vs_price_business", case(*[C("BUSINESS", p) for p in prices])))
    T.append(("edge_change_price_difference", case(*[X(price=p, new_price=q) for p, q in ((1000, 1000), (1000, 999), (1000, 1001), (0, 0), (0, 5), (5, 0), (10 ** 7, 10 ** 7 + 1))])))
    T.append(("edge_ticket_state", case(*[C(state=s) for s in TICKET_STATES] + [X(state=s) for s in TICKET_STATES] + [C(state="issued"), C(state="ISSUED2")])))
    T.append(("edge_state_checked_before_time", case(C(state="REFUNDED", secs=-5), X(state="EXCHANGED", secs=-5, same=0), C(state="CANCEL_REQUESTED", secs=50, status="CANCELLED"))))
    T.append(("edge_change_error_order", case(
        X(secs=100, same=0, new_cls="ECONOMY"), X(secs=100000, same=0), X("BUSINESS", 2000000, 100000, same=0, new_cls="ECONOMY"),
        X("BUSINESS", 2000000, 100000, same=1, new_cls="ECONOMY"), X("BUSINESS", 2000000, 100, same=1, new_cls="ECONOMY"), X(state="REFUNDED", same=0, new_cls="ECONOMY"))))
    T.append(("edge_airline_delay_threshold", case(
        *[C(status="DELAYED", delay=d, secs=2 * HOUR) for d in (0, 1, 3 * HOUR - 1, 3 * HOUR, 3 * HOUR + 1, 86400)]
        + [C("BUSINESS", 500000, 2 * HOUR, "DELAYED", d) for d in (3 * HOUR - 1, 3 * HOUR)]
        + [X(status="DELAYED", delay=d, secs=2 * HOUR) for d in (3 * HOUR - 1, 3 * HOUR)])))
    T.append(("edge_airline_event_needs_future_departure", case(
        *[C(status=st, delay=0, secs=s) for st in ("CANCELLED", "RESCHEDULED") for s in (-100, 0, 1, 10)]
        + [X(status=st, secs=s) for st in ("CANCELLED", "RESCHEDULED") for s in (-100, 0, 1, 10)])))
    T.append(("edge_airline_event_refund_is_full_price", case(
        C("ECONOMY", 123456, 500, "CANCELLED"), C("BUSINESS", 0, 500, "CANCELLED"), C("ECONOMY", 10 ** 8, 9999999, "RESCHEDULED"))))
    T.append(("edge_airline_change_is_free_same_class", case(
        X("ECONOMY", 1000000, 500, "CANCELLED", new_price=9000000), X("BUSINESS", 3000000, 500, "RESCHEDULED", new_cls="BUSINESS", new_price=9000000),
        X("ECONOMY", 1000000, 500, "CANCELLED", new_cls="BUSINESS", new_price=2400000), X("ECONOMY", 1000000, 500, "CANCELLED", same=0),
        X("BUSINESS", 3000000, 500, "CANCELLED", new_cls="ECONOMY", new_price=1), X("ECONOMY", 1000000, 500, "SCHEDULED"))))
    T.append(("robust_invalid_input", case(
        "", "CANCEL", "CANCEL ECONOMY 1000", C("FIRST"), C(price=-1), "CANCEL ECONOMY abc 90000 SCHEDULED 0 ISSUED", C(status="LATE"), C(delay=-5),
        "CANCEL ECONOMY 1000 90000 SCHEDULED 0 ISSUED extra", X(same=2), X(new_cls="FIRST"), X(new_price=-1), "CHANGE ECONOMY 1 2 3", "HUH ECONOMY 1 2 3 4 5 6", "cancel ECONOMY 1000 90000 SCHEDULED 0 ISSUED")))
    lines = []
    for _ in range(600):
        if rng.random() < 0.5:
            lines.append(C(rng.choice(["ECONOMY", "BUSINESS"]), rng.choice([0, 100000, 300000, 500000, rng.randint(0, 5000000)]),
                           rng.choice([rng.randint(-100000, 400000), rng.choice([3 * HOUR - 1, 3 * HOUR, 24 * HOUR - 1, 24 * HOUR])]),
                           rng.choice(STATUSES), rng.choice([0, 3 * HOUR - 1, 3 * HOUR, rng.randint(0, 10 ** 5)]), rng.choice(TICKET_STATES[:2] + ("ISSUED",) * 6)))
        else:
            lines.append(X(rng.choice(["ECONOMY", "BUSINESS"]), rng.randint(0, 4000000), rng.choice([rng.randint(-100000, 400000), rng.choice([3 * HOUR - 1, 3 * HOUR])]),
                           rng.choice(STATUSES), rng.choice([0, 3 * HOUR - 1, 3 * HOUR, rng.randint(0, 10 ** 5)]), rng.choice(TICKET_STATES[:2] + ("ISSUED",) * 6),
                           rng.choice([0, 1, 1, 1]), rng.choice(["ECONOMY", "BUSINESS"]), rng.randint(0, 4000000)))
    T.append(("stress_random_grid_a", case(*lines[:300])))
    T.append(("stress_random_grid_b", case(*lines[300:])))
    return T
