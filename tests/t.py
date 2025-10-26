from typing import Tuple, Union
from jose import jwt, ExpiredSignatureError, JWTError
from datetime import datetime, timezone, timedelta

class JwtPayload:
  def __init__(self,
    sub: str,
    user_id: str,
    expire_days: int
  ) -> None:
    iat = datetime.now(timezone.utc)

    self.sub = sub
    self.uid = user_id
    self.iat = iat
    self.exp = iat + timedelta(days=expire_days)

  def to_dict(self) -> dict:
    """Convert the JwtPayload instance to a dictionary."""
    return {
      "sub": self.sub,
      "uid": self.uid,
      "iat": int(self.iat.timestamp()),  # Convert datetime to string format
      "exp": int(self.exp.timestamp())  # Convert datetime to string format
    }
  
  @classmethod
  def from_dict(cls, data: dict) -> 'JwtPayload':
    """Create a JwtPayload instance from a dictionary."""
    payload = cls(
      sub=data.get('sub'),
      user_id=data.get('uid'),
      expire_days=0
    )

    iat_timestamp = data.get('iat')
    exp_timestamp = data.get('exp')
    if iat_timestamp is not None:
      payload.iat = datetime.fromtimestamp(iat_timestamp, tz=timezone.utc)
    
    if exp_timestamp is not None:
      payload.exp = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
    
    return payload

JWT_SECRET = '66f3c25dac08200a04cb6ce6'
JWT_ALGO = 'HS256'
def _generate_jwt_token(payload: JwtPayload) -> str:
    return jwt.encode(
      claims=payload.to_dict(),
      key=JWT_SECRET,
      algorithm=JWT_ALGO
    )
  
def _validate_jwt_token( 
  token: str, 
  verify_exp: bool = True
) -> Tuple[bool, Union[JwtPayload, str]]:
  try:
    decoded_payload = jwt.decode(
      token=token,
      key=JWT_SECRET,
      algorithms=[JWT_ALGO],
      options={'verify_exp': verify_exp}
    )
    
    payload = JwtPayload.from_dict(decoded_payload)
    
    return True, payload
  
  except ExpiredSignatureError:
    return False, "Token has expired."
  except JWTError as e:
    print("Err:", e)
    return False, "Invalid token."
  except Exception as e:
    return False, f"An error occurred during token validation: {str(e)}"
  

token =  _generate_jwt_token(JwtPayload(
  sub='Manohar',
  user_id='123456',
  expire_days=10
))

print("Token:", token)

verify_tkn = _validate_jwt_token(token, True)
print("With Exp:", verify_tkn)

verify_tkn = _validate_jwt_token(token, False)
print("Without Exp:", verify_tkn)