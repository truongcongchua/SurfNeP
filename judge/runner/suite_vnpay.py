"""Hàm dựng/ký chuỗi query VNPAY phía bộ chấm (oracle độc lập): urlencode kiểu PHP + HMAC-SHA512, dùng cho proj-ipn, proj-querydr, proj-mini-server."""
import hashlib
import hmac

SECRET = "IPNSECRETKEY0123456789ABCDEFGHIJ"
TMN = "ABC12345"


def urlencode(v):
    b = v if isinstance(v, bytes) else str(v).encode("utf-8")
    out = []
    for c in b:
        if (chr(c).isalnum() and c < 128) or chr(c) in "-_.":
            out.append(chr(c))
        elif c == 0x20:
            out.append("+")
        else:
            out.append("%%%02X" % c)
    return "".join(out)


def sign(secret, data):
    return hmac.new(secret.encode(), data.encode(), hashlib.sha512).hexdigest()


def signed_query(params, secret=SECRET, upper=False, hash_type=False, shuffle=None):
    """params: dict tên → giá trị. Trả chuỗi query có vnp_SecureHash (dữ liệu ký: tham số sắp xếp theo tên, bỏ giá trị rỗng)."""
    data = "&".join("%s=%s" % (k, urlencode(v)) for k, v in sorted(params.items()) if str(v) != "")
    h = sign(secret, data)
    if upper:
        h = h.upper()
    pairs = ["%s=%s" % (k, urlencode(v)) for k, v in params.items()]
    if shuffle is not None:
        shuffle.shuffle(pairs)
    pairs.append("vnp_SecureHash=" + h)
    if hash_type:
        pairs.insert(0, "vnp_SecureHashType=HmacSHA512")
    return "&".join(pairs)


def ipn_params(order_id, created, amount_vnd, response="00", status="00", **extra):
    """Các tham số của một IPN thật (rút gọn): số tiền theo VND (sẽ nhân 100)."""
    p = {"vnp_Amount": str(amount_vnd * 100), "vnp_BankCode": "NCB", "vnp_BankTranNo": "VNP14012345", "vnp_CardType": "ATM",
         "vnp_OrderInfo": "Thanh toan don %d" % order_id, "vnp_PayDate": "20261215091000", "vnp_ResponseCode": response, "vnp_TmnCode": TMN,
         "vnp_TransactionNo": "14012345", "vnp_TransactionStatus": status, "vnp_TxnRef": "%d-%d" % (order_id, created)}
    p.update(extra)
    return p
