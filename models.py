from datetime import date, time
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class Transaction(BaseModel):
    #Pydantic representation of a sales transaction, with types matching the CSV and MongoDB JSON schema.
    Transaction_ID: str = Field(pattern=r"^T\d+$")  # "T" + digits, the digits drive DB routing
    Order_ID: str
    Customer_ID: str
    Customer_Name: Optional[str]
    Customer_Age: Optional[int]
    Customer_Gender: Optional[str]
    Customer_Segment: str
    Order_Date: date
    Order_Time: time
    Sales_Channel: str
    Store_ID: str
    Store_Name: str
    Country: str
    Region: str
    City: str
    Product_ID: str
    Product_Name: Optional[str]
    Product_Category: str
    Product_Subcategory: str
    Quantity: int
    Unit_Price: float
    Discount_Percentage: float
    Sales_Amount: float
    Cost_Amount: float
    Profit: float
    Payment_Method: Optional[str]
    Order_Status: str
    Shipping_Method: str
    Delivery_Days: Optional[int]
    Return_Flag: str
    Return_Reason: Optional[str]
    Sales_Representative: str
    Promotion_Code: Optional[str]
    Customer_Rating: Optional[float]
    Inventory_Level: Optional[int]
    Order_Year: int

    @field_validator("*", mode="before")
    @classmethod
    def empty_to_none(cls, value):
        # Empty cells -> None
        return None if value == "" else value
