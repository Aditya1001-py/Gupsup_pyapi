from jose import jwt
import time
from datetime import datetime, timezone, timedelta

key = "66f3c25dac08200a04cb6ce6"
dt = datetime.now(timezone.utc)
exp = dt + timedelta(days=1)
payload = {"sub": "689daafe1192486f55b31a02", "jti": "68a6f7e1b043baa97a202737", "iat": dt.timestamp() , "exp": exp.timestamp()}
token = jwt.encode(payload, key, algorithm="HS256")
print(f"Encode token: {token}")
start = time.perf_counter()
decoded = jwt.decode(token, key, algorithms=["HS256"])
elapsed = (time.perf_counter() - start) * 1000
print(f"Decode time: {elapsed:.3f} ms")