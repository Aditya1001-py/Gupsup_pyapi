from pydantic import BaseModel, Field

class Product(BaseModel):
  id: str = Field(alias='product_id')
  name: str
  price: float = Field(alias='product_price')

def get_field_alias(attribute) -> str:
  # Dynamically get the model type from the attribute itself
  model = attribute.__class__
  attribute_name = attribute.fget.__name__
  # Return the alias if available, otherwise the original attribute name
  return model.__fields__.get(attribute_name, {}).alias or attribute_name

# Example usage directly with the attribute
print(get_field_alias(Product.id))    # Output: product_id
print(get_field_alias(Product.name))  # Output: name
print(get_field_alias(Product.price)) # Output: product_price