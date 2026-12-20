
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()


class CustomerResponse(BaseModel):
    customer_name: str
    email: str


@app.get("/customers", response_model=CustomerResponse)
def get_customers():
    return {
        "customer_id": 101,
        "customer_name": "John",
        "email": "john@example.com"
    }
