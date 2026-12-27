"""
models.py – Pydantic schemas for data validation and API request/response models.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class ProductBase(BaseModel):
    name: str = Field(..., min_length=1, description="Product display name")
    category: str = Field(..., description="Product category (Dairy, Bakery, Produce, etc.)")
    store_id: str = Field("S01", description="Store identifier (e.g. S01, S02)")
    price: float = Field(0.0, ge=0.0, description="Unit retail price")
    current_stock: int = Field(0, ge=0, description="Available stock on hand")
    unit: str = Field("units", description="Unit of measurement (units, kg, L, pack)")
    description: str = Field("", description="Optional product details")
    reorder_point: int = Field(20, ge=0, description="Stock level triggering reorder alert")
    safety_stock: int = Field(15, ge=0, description="Buffer inventory level")


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    store_id: Optional[str] = None
    price: Optional[float] = Field(None, ge=0.0)
    current_stock: Optional[int] = Field(None, ge=0)
    unit: Optional[str] = None
    description: Optional[str] = None
    reorder_point: Optional[int] = Field(None, ge=0)
    safety_stock: Optional[int] = Field(None, ge=0)
    status: Optional[str] = None


class ProductOut(ProductBase):
    product_id: str
    status: str = "active"
    recorded: Optional[float] = 0.0
    estimated: Optional[float] = 0.0
    stockout_freq: Optional[int] = 0
    forecast_7d: Optional[float] = 0.0
    restock_status: Optional[str] = "Low"
    days_cover: Optional[float] = 99.0
    stock_status: Optional[str] = "In Stock"
    demand_risk: Optional[str] = "Low"
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class StockUpdatePayload(BaseModel):
    quantity: int = Field(..., ge=0, description="New stock level")
    reason: Optional[str] = Field("manual_adjustment", description="Reason for adjustment")


class InventoryRecord(BaseModel):
    product_id: str
    store_id: str
    stock_level: int
    reorder_point: int
    safety_stock: int
    last_updated: datetime


class PredictionRecord(BaseModel):
    product_id: str
    store_id: str
    horizon_days: int
    forecast_values: List[Dict[str, Any]]
    total_predicted: float
    trend: str
    trend_pct: float
    created_at: datetime


class RestockRecommendation(BaseModel):
    product_id: str
    name: str
    store_id: str
    predicted_demand: float
    safety_stock: int
    current_inventory: int
    incoming_inventory: int
    recommended_qty: int
    days_cover: float
    stockout_risk: int
    urgency: str
    calculated_at: datetime
