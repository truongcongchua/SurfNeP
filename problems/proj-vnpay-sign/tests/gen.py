"""Sinh test cho proj-vnpay-sign. Chạy: python judge/judge.py gentests problems/proj-vnpay-sign
Oracle độc lập: hashlib/hmac của Python + urlencode kiểu PHP (giữ chữ, số và -_. ; khoảng trắng thành '+'; mọi byte khác thành %XX in hoa)."""
import datetime
import hashlib
import hmac

TRUNC = 1002
SECRET = "SECRETKEYSECRETKEYSECRETKEY123456"
TMN = "ABC12345"
PAY = "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html"
RET = "http://localhost:8081/vnpay/return"
HOLD = 900


def H(b):
    if isinstance(b, str):
        b = b.encode()
    return b.hex() if b else "."


def U(h):
    return b"" if h == "." else bytes.fromhex(h)


def urlencode(b):
    if isinstance(b, str):
        b = b.encode()
    out = []
    for c in b:
        if chr(c).isalnum() and c < 128 or chr(c) in "-_.":
            out.append(chr(c))
        elif c == 0x20:
            out.append("+")
        else:
            out.append("%%%02X" % c)
    return "".join(out)


def stamp(t):
    return (datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=t + 25200)).strftime("%Y%m%d%H%M%S")


def sign(secret, data):
    return hmac.new(secret.encode(), data.encode(), hashlib.sha512).hexdigest()


def build(tmn, secret, pay, ret, hold, order, amount, created, ip, info, size=1 << 20):
    """Trả (mã, url)."""
    if order < 1 or amount < 1 or amount > 9999999999:
        return 200, None
    params = {"vnp_Amount": str(amount * 100), "vnp_Command": "pay", "vnp_CreateDate": stamp(created), "vnp_CurrCode": "VND",
              "vnp_ExpireDate": stamp(created + hold), "vnp_IpAddr": ip, "vnp_Locale": "vn", "vnp_OrderInfo": info, "vnp_OrderType": "other",
              "vnp_ReturnUrl": ret, "vnp_TmnCode": tmn, "vnp_TxnRef": "%d-%d" % (order, created), "vnp_Version": "2.1.0"}
    data = "&".join("%s=%s" % (k, urlencode(v)) for k, v in sorted(params.items()) if v != "")
    url = "%s?%s&vnp_SecureHash=%s" % (pay, data, sign(secret, data))
    if len(url.encode()) + 1 > size:
        return TRUNC, None
    return 0, url


def decode_value(s):
    out, i = bytearray(), 0
    raw = s.replace("+", " ").encode("latin-1", "replace")
    while i < len(raw):
        if raw[i] == 0x25:
            h = raw[i + 1:i + 3].decode("latin-1")
            if len(h) < 2 or any(ch not in "0123456789abcdefABCDEF" for ch in h) or int(h, 16) == 0:
                return None
            out.append(int(h, 16))
            i += 3
        else:
            out.append(raw[i])
            i += 1
    return bytes(out)


def verify(secret, query):
    if query == "":
        return False
    pairs = {}
    for part in query.split("&"):
        if "=" not in part:
            return False
        k, v = part.split("=", 1)
        if k in pairs:
            return False
        d = decode_value(v)
        if d is None:
            return False
        pairs[k] = d
    got = pairs.get("vnp_SecureHash")
    if got is None or len(got) != 128:
        return False
    pairs.pop("vnp_SecureHash")
    pairs.pop("vnp_SecureHashType", None)
    data = "&".join("%s=%s" % (k, urlencode(v)) for k, v in sorted(pairs.items()) if v != b"")
    return sign(secret, data).lower() == got.decode("latin-1").lower()


def expected(data):
    out = []
    for raw in data.decode().split("\n"):
        t = raw.split()
        if not t:
            continue
        if t[0] == "ENC":
            enc = urlencode(U(t[2]))
            out.append("ENC %d" % TRUNC if len(enc) + 1 > int(t[1]) else "ENC 0 " + enc)
        elif t[0] == "BUILD":
            code, url = build(t[2], t[3], t[4], t[5], int(t[6]), int(t[7]), int(t[8]), int(t[9]), t[10], U(t[11]).decode(), int(t[1]))
            out.append("BUILD %d" % code if code else "BUILD 0 " + url)
        elif t[0] == "VERIFY":
            out.append("VERIFY %d" % (1 if verify(t[1], U(t[2]).decode("latin-1")) else 0))
    return "\n".join(out) + "\n"


def case(*lines):
    return ("\n".join(lines) + "\n").encode()


def E(b, size=4096):
    return "ENC %d %s" % (size, H(b))


def B(order=55, amount=2500000, created=1797300100, ip="127.0.0.1", info="Thanh toan don 55", size=4096, hold=HOLD, tmn=TMN, secret=SECRET, pay=PAY, ret=RET):
    return "BUILD %d %s %s %s %s %d %d %d %d %s %s" % (size, tmn, secret, pay, ret, hold, order, amount, created, ip, H(info))


def V(query, secret=SECRET):
    return "VERIFY %s %s" % (secret, H(query))


def good(**kw):
    a = dict(order=55, amount=2500000, created=1797300100, ip="127.0.0.1", info="Thanh toan don 55")
    a.update(kw)
    code, url = build(TMN, SECRET, PAY, RET, HOLD, a["order"], a["amount"], a["created"], a["ip"], a["info"])
    return url.split("?", 1)[1]


def swap(query, old, new):
    assert old in query
    return query.replace(old, new, 1)


def generate(rng):
    T = []
    T.append(("basic_urlencode", case(E(b"hello"), E(b"a b"), E(b"a&b=c"), E("Thanh toán đơn 55".encode()), E(b"~!*()'\"%+/:?#"))))
    T.append(("basic_build_url", case(B(), B(order=1, amount=1000), B(order=99999, amount=1850000, ip="192.168.1.20", info="Ve may bay HAN-SGN"))))
    T.append(("basic_verify_good_and_bad", case(V(good()), V(good(), "OTHERSECRET"), V(swap(good(), "vnp_Amount=250000000", "vnp_Amount=100")),
                                              V(good() + "&extra=1"), V(good()[:-1]))))
    T.append(("edge_urlencode_all_bytes", case(*[E(bytes([c])) for c in range(1, 256) if c not in (0x0A, 0x0D)])))
    T.append(("edge_urlencode_sizes", case(*[E(b"a b%", n) for n in range(0, 8)] + [E(b"~", n) for n in range(0, 5)] + [E(b" ", n) for n in range(0, 4)] + [E(b"a b", n) for n in range(0, 5)] + [E(b"", n) for n in range(0, 3)])))
    T.append(("edge_build_empty_info_omitted", case(B(info=""), B(info="x"), B(info="   "))))
    T.append(("edge_build_special_chars", case(
        B(info="Đơn hàng #55: 100% & \"ok\" ~+/?="), B(ret="http://x.vn/ret?a=1&b=2#f"), B(ip="::1"), B(info="a" * 200),
        B(tmn="T-M_N.1"), B(pay="https://x.vn/pay?lang=vn"))))
    T.append(("edge_build_time_zone", case(
        B(created=1797355800), B(created=1797292800 - 1), B(created=1797292800 - 25200), B(created=1797292800 - 25201), B(created=0),
        B(created=951782400), B(created=1735689599), B(created=4102444799))))
    T.append(("edge_build_expire", case(B(hold=1), B(hold=60), B(hold=900), B(hold=86400), B(hold=86399, created=1797355800), B(hold=3600, created=1797405599))))
    T.append(("edge_build_amount_range", case(
        B(amount=0), B(amount=-5), B(amount=1), B(amount=9999999999), B(amount=10000000000), B(order=0), B(order=-1), B(order=1), B(order=2147483647),
        B(order=3000000000, amount=1))))
    T.append(("edge_build_sizes", case(*[B(size=n) for n in (0, 1, 100, 400, 500, 520, 530, 560, 600, 700)])))
    exact = len(build(TMN, SECRET, PAY, RET, HOLD, 55, 2500000, 1797300100, "127.0.0.1", "Thanh toan don 55")[1].encode())
    T.append(("edge_build_exact_fit", case(B(size=exact), B(size=exact + 1), B(size=exact - 1), B(size=exact + 16))))
    T.append(("edge_verify_hash_variants", case(
        V(good().replace(good().split("vnp_SecureHash=")[1], good().split("vnp_SecureHash=")[1].upper())),
        V(good() + "&vnp_SecureHashType=HmacSHA512"),
        V("vnp_SecureHashType=SHA512&" + good()),
        V(good().split("&vnp_SecureHash=")[0]),
        V(good().replace("vnp_SecureHash=", "vnp_SecureHash=0")),
        V(good()[:-10]),
        V("vnp_SecureHash=" + "0" * 128))))
    q = good()
    parts = q.split("&")
    T.append(("edge_verify_param_order_free", case(V(q), V("&".join(reversed(parts))), V("&".join(parts[3:] + parts[:3])), V("&".join(sorted(parts))))))
    T.append(("edge_verify_plus_and_percent", case(
        V(good(info="a b c")), V(good(info="a b c").replace("+", "%20")), V(good(info="é ~ !").replace("%C3%A9", "%c3%a9")),
        V(good(info="100%").replace("%25", "%2525")), V(good(info="x").replace("vnp_OrderInfo=x", "vnp_OrderInfo=%78")))))
    T.append(("edge_verify_empty_values", case(
        V(good(info="")), V(good(info="") + "&vnp_Extra="), V(good() + "&vnp_Empty="), V(good(info="").replace("&vnp_OrderType", "&vnp_OrderInfo=&vnp_OrderType")))))
    T.append(("edge_verify_malformed", case(
        V(""), V("&"), V("a"), V(good() + "&"), V("&" + good()), V(good() + "&novalue"), V(good().replace("&", "&&", 1)), V(good() + "&x=%zz"),
        V(good() + "&x=%"), V(good() + "&x=%00"), V(good() + "&vnp_OrderInfo=dup"), V("vnp_SecureHash=" + "a" * 127), V("vnp_SecureHash=" + "g" * 128))))
    T.append(("edge_verify_signed_but_invalid", case(
        V("a=1&a=2&vnp_SecureHash=" + sign(SECRET, "a=1&a=2")), V("a=1&a=1&vnp_SecureHash=" + sign(SECRET, "a=1&a=1")),
        V("x=%zz&vnp_SecureHash=" + sign(SECRET, "x=%25zz")), V("x=%&vnp_SecureHash=" + sign(SECRET, "x=%25")), V("x=%4&vnp_SecureHash=" + sign(SECRET, "x=%254")),
        V("x=%00&vnp_SecureHash=" + sign(SECRET, "x=%00")), V("x&vnp_SecureHash=" + sign(SECRET, "x=")), V("x=1&vnp_SecureHash=" + sign(SECRET, "x=1")))))
    T.append(("edge_verify_secret_cases", case(V(good(), SECRET.lower()), V(good(), SECRET + "x"), V(good(), SECRET[:-1]), V(good(), "ZZ"))))
    T.append(("edge_verify_unknown_params_signed", case(
        V(good().replace("&vnp_SecureHash", "&abc=1&vnp_SecureHash")),   # tham số lạ không có trong chữ ký → sai
        V("%s&vnp_SecureHash=%s" % ("a=1&b=2", sign(SECRET, "a=1&b=2"))), V("%s&vnp_SecureHash=%s" % ("b=2&a=1", sign(SECRET, "a=1&b=2"))),
        V("%s&vnp_SecureHash=%s" % ("a=x+y", sign(SECRET, "a=x+y"))), V("%s&vnp_SecureHash=%s" % ("a=x%20y", sign(SECRET, "a=x+y"))),
        V("%s&vnp_SecureHash=%s" % ("A=1&a=2", sign(SECRET, "A=1&a=2"))))))
    lines = []
    for _ in range(40):
        order = rng.randint(1, 10 ** 6)
        amount = rng.randint(1, 10 ** 8)
        created = rng.randint(1700000000, 1900000000)
        info = "".join(rng.choice("abc XYZ019&=+%~!é-_.") for _ in range(rng.randint(0, 30)))
        ip = rng.choice(["127.0.0.1", "10.0.0.5", "::1", "203.0.113.9"])
        hold = rng.choice([1, 120, 900, 3600])
        lines.append(B(order, amount, created, ip, info, 4096, hold))
        query = good(order=order, amount=amount, created=created, ip=ip, info=info)
        query = build(TMN, SECRET, PAY, RET, hold, order, amount, created, ip, info)[1].split("?", 1)[1]
        k = rng.randrange(4)
        if k == 1:
            i = rng.randrange(len(query))
            query = query[:i] + ("0" if query[i] != "0" else "1") + query[i + 1:]
        elif k == 2:
            query = "&".join(rng.sample(query.split("&"), len(query.split("&"))))
        elif k == 3:
            query += "&junk=1"
        lines.append(V(query))
    T.append(("robust_random_roundtrips", case(*lines)))
    return T
