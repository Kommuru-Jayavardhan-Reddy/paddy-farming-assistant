"""
Paddy Farming Assistant - Admin API Schemas
Pydantic schemas for administrative overview, farmer management, analytics, and audit logging.
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class TrendDataPoint(BaseModel):
    date: str
    label: str
    count: int


class DiseaseDistributionItem(BaseModel):
    disease: str
    label: str
    count: int
    percentage: float


class RecentFarmerItem(BaseModel):
    id: str
    username: str
    name: str
    mobile_number: str
    village: str
    registered_on: str
    is_active: bool


class SystemComponentStatus(BaseModel):
    name: str
    status: str
    state: str  # "operational", "connected", "loaded", "warning", "error"
    detail: Optional[str] = None
    latency_ms: Optional[float] = None


class AdminOverviewResponse(BaseModel):
    total_farmers: int
    active_farmers: int
    inactive_farmers: int
    farmers_7d_delta: int
    total_predictions: int
    healthy_predictions: int
    healthy_percentage: float
    disease_predictions: int
    disease_percentage: float
    predictions_7d_delta: int
    legacy_predictions: int = 0
    farmer_predictions: int = 0
    benchmark_fields: int = 0
    farmer_fields: int = 0
    total_fields: int = 0
    trend_30_days: List[TrendDataPoint]
    disease_distribution: List[DiseaseDistributionItem]
    recent_farmers: List[RecentFarmerItem]
    system_status: Dict[str, SystemComponentStatus]


class FarmerListItem(BaseModel):
    id: str
    username: str
    full_name: Optional[str] = None
    farm_name: Optional[str] = None
    mobile_number: Optional[str] = None
    masked_mobile: Optional[str] = None
    village: Optional[str] = None
    registered_on: str
    created_at: datetime
    is_active: bool
    role: str
    total_predictions: int = 0
    total_fields: int = 0


class FarmerListResponse(BaseModel):
    items: List[FarmerListItem]
    total: int
    active_count: int
    inactive_count: int
    page: int
    page_size: int


class FarmerStatusUpdateRequest(BaseModel):
    is_active: bool
    reason: Optional[str] = None


class FarmerDetailResponse(BaseModel):
    id: str
    username: str
    full_name: Optional[str] = None
    farm_name: Optional[str] = None
    mobile_number: Optional[str] = None
    masked_mobile: Optional[str] = None
    village: Optional[str] = None
    role: str
    is_active: bool
    schema_name: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    total_predictions: int
    total_fields: int
    recent_predictions: List[Dict[str, Any]] = []


class AuditLogItem(BaseModel):
    id: str
    admin_username: str
    action: str
    target_type: Optional[str] = None
    target_id: Optional[str] = None
    details: Optional[str] = None
    ip_address: Optional[str] = None
    created_at: datetime


class AuditLogResponse(BaseModel):
    items: List[AuditLogItem]
    total: int


class DiseaseAnalyticsResponse(BaseModel):
    total_predictions: int
    healthy_count: int
    diseased_count: int
    disease_breakdown: List[Dict[str, Any]]
    confidence_brackets: Dict[str, int]
    mode_breakdown: Dict[str, int]
    monthly_trend: List[Dict[str, Any]]


class AnalyticsDiseasesResponse(BaseModel):
    total_predictions: int
    legacy_predictions_count: int
    farmer_predictions_count: int
    most_frequent_disease: Optional[str] = None
    diseases: List[Dict[str, Any]]


class AnalyticsPredictionsResponse(BaseModel):
    total_predictions: int
    healthy_count: int
    healthy_percentage: float
    diseased_count: int
    diseased_percentage: float
    confidence_brackets: Dict[str, int]
    mode_breakdown: Dict[str, int]
    legacy_count: int
    farmer_count: int


class AnalyticsTrendsResponse(BaseModel):
    monthly_trends: List[Dict[str, Any]]
    daily_timeline: List[TrendDataPoint]


class AdminReportItem(BaseModel):
    id: str
    field_id: Optional[str] = None
    prediction_id: Optional[str] = None
    report_type: str
    title: str
    summary: Optional[str] = None
    status: str
    file_format: str
    file_size_bytes: Optional[int] = None
    created_at: datetime


class AdminReportListResponse(BaseModel):
    items: List[AdminReportItem]
    total: int
    status_counts: Dict[str, int]


class AdminFieldSatelliteItem(BaseModel):
    id: str
    external_field_id: str
    field_name: Optional[str] = None
    farmer_id: Optional[str] = None
    farmer_username: Optional[str] = None
    farmer_name: Optional[str] = None
    is_user_created: bool = False
    latitude: float
    longitude: float
    area_hectares: Optional[float] = None
    crop_variety: Optional[str] = None
    obs_count: int = 0
    latest_date: Optional[str] = None
    latest_ndvi: Optional[float] = None
    latest_ndre: Optional[float] = None
    latest_gndvi: Optional[float] = None
    latest_cloud: Optional[float] = None
    health_status: str = "Awaiting Scan"


class AdminSatelliteOverviewResponse(BaseModel):
    total_fields: int
    benchmark_fields: int
    farmer_fields: int
    total_observations: int
    healthy_count: int
    attention_count: int
    high_risk_count: int
    average_ndvi: float
    latest_acquisition_date: Optional[str] = None
    sensor_name: str = "Sentinel-2 L2A Multispectral Optical"
    fields: List[AdminFieldSatelliteItem]


class AdminObservationItem(BaseModel):
    id: int
    time_step: Optional[int] = None
    observation_date: str
    ndvi: float
    ndre: float
    gndvi: float
    cloud_coverage_pct: Optional[float] = None
    is_interpolated: bool = False
    data_source: str = "Sentinel-2 L2A"


class AdminFieldTimeSeriesResponse(BaseModel):
    field_id: str
    external_field_id: str
    field_name: Optional[str] = None
    latitude: float
    longitude: float
    area_hectares: Optional[float] = None
    crop_variety: Optional[str] = None
    observations: List[AdminObservationItem]


class AdminMarketPriceItem(BaseModel):
    id: int
    market_name: str
    district: str
    state: str
    commodity: str
    variety: str
    grade: Optional[str] = None
    min_price: float
    max_price: float
    modal_price: float
    price_date: str


class AdminBuyerItem(BaseModel):
    id: str
    business_name: str
    buyer_type: str
    district: str
    state: str
    address_summary: Optional[str] = None
    contact_person: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    preferred_varieties: List[str] = []
    min_procurement_quintals: Optional[float] = None
    verification_status: str = "pending"
    verification_notes: Optional[str] = None
    is_active: bool = True


class AdminMarketOverviewResponse(BaseModel):
    total_quotations: int
    avg_modal_price: float
    min_modal_price: float
    max_modal_price: float
    highest_price_market: Optional[str] = None
    lowest_price_market: Optional[str] = None
    total_mandis: int
    total_districts: int
    districts: List[str]
    varieties: List[str]
    quotations: List[AdminMarketPriceItem]
    buyers: List[AdminBuyerItem]
    total_buyers: int
    verified_buyers_count: int
    buyer_type_breakdown: Dict[str, int]

