from datetime import datetime
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    Float,
    ForeignKey,
    UniqueConstraint,
    Index,
    JSON,
    Boolean,
)

from sqlalchemy.orm import relationship

from core.db import Base


class RawVendorSearchResult(Base):
    __tablename__ = "vendor_search_results"
    __table_args__ = (
        UniqueConstraint(
            "source",
            "keyword",
            "raw_name",
            "raw_address",
            name="uq_raw_vendor_result"
        ),
        {"schema": "raw"},
    )

    id = Column(Integer, primary_key=True)

    keyword = Column(String(255), nullable=False)
    product_group = Column(String(100), nullable=True)

    source = Column(String(100), nullable=False)  # google_maps, google_search, facebook

    raw_name = Column(String(500), nullable=True)
    raw_address = Column(Text, nullable=True)
    raw_phone = Column(String(100), nullable=True)
    raw_website = Column(Text, nullable=True)
    raw_category = Column(String(255), nullable=True)

    rating = Column(Float, nullable=True)
    review_count = Column(Integer, nullable=True)
    detail_scraped = Column(Boolean, default=False)
    opening_hours = Column(Text, nullable=True)
    plus_code = Column(Text, nullable=True)
    facebook_url = Column(Text, nullable=True)
    instagram_url = Column(Text, nullable=True)
    email = Column(Text, nullable=True)
    enriched_at = Column(DateTime, nullable=True)

    raw_json = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)


class VendorCandidate(Base):
    __tablename__ = "vendor_candidates"
    __table_args__ = (
        UniqueConstraint(
            "normalized_name",
            "phone",
            "address",
            name="uq_vendor_candidate_identity"
        ),
        Index("ix_vendor_candidates_normalized_name", "normalized_name"),
        {"schema": "staging"},
    )

    id = Column(Integer, primary_key=True)

    raw_id = Column(
        Integer,
        ForeignKey("raw.vendor_search_results.id"),
        nullable=True
    )

    name = Column(String(500), nullable=False)
    normalized_name = Column(String(500), nullable=False)

    phone = Column(String(100), nullable=True)
    address = Column(Text, nullable=True)
    website = Column(Text, nullable=True)

    product_keyword = Column(String(255), nullable=True)
    product_group = Column(String(100), nullable=True)

    source = Column(String(100), nullable=True)
    confidence_score = Column(Float, default=0)

    entity_type = Column(String(50), nullable=True)
    quality_score = Column(Float, default=0)
    supplier_probability = Column(Float, default=0)
    buyer_probability = Column(Float, default=0)
    reject_reason = Column(Text, nullable=True)
    review_priority = Column(Integer, default=0)
    has_phone = Column(Boolean, default=False)
    has_website = Column(Boolean, default=False)
    is_generic_name = Column(Boolean, default=False)

    status = Column(String(50), default="new")  # new, reviewed, promoted, rejected

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)

    raw_result = relationship("RawVendorSearchResult")


class Vendor(Base):
    __tablename__ = "vendors"
    __table_args__ = (
        UniqueConstraint("normalized_name", "phone", name="uq_vendor_core_identity"),
        Index("ix_vendors_normalized_name", "normalized_name"),
        {"schema": "core"},
    )

    id = Column(Integer, primary_key=True)

    name = Column(String(500), nullable=False)
    normalized_name = Column(String(500), nullable=False)

    phone = Column(String(100), nullable=True)
    address = Column(Text, nullable=True)
    website = Column(Text, nullable=True)

    category = Column(String(100), nullable=True)  # beer, liquor, tobacco, cigar
    tax_code = Column(String(100), nullable=True)

    email = Column(Text, nullable=True)
    facebook_url = Column(Text, nullable=True)
    zalo_phone = Column(Text, nullable=True)
    whatsapp_phone = Column(Text, nullable=True)
    telegram_url = Column(Text, nullable=True)
    last_enriched_at = Column(DateTime, nullable=True)

    preferred_supplier = Column(Boolean, default=False)
    blacklist = Column(Boolean, default=False)
    notes = Column(Text, nullable=True)
    last_contacted_at = Column(DateTime, nullable=True)
    response_score = Column(Integer, default=0)

    vendor_type = Column(String(50), nullable=True)
    quality_score = Column(Float, default=0)
    supplier_probability = Column(Float, default=0)
    buyer_probability = Column(Float, default=0)
    reject_reason = Column(Text, nullable=True)
    is_verified = Column(Boolean, default=False)

    status = Column(String(50), default="active")  # active, inactive, blacklist

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


class CrawlJob(Base):
    __tablename__ = "crawl_jobs"
    __table_args__ = {"schema": "core"}

    id = Column(Integer, primary_key=True)

    name = Column(String(255), nullable=False)
    seed_file = Column(Text, nullable=True)

    status = Column(String(50), default="pending")  # pending, running, done, failed
    total_items = Column(Integer, default=0)
    completed_items = Column(Integer, default=0)
    failed_items = Column(Integer, default=0)

    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)


class CrawlJobItem(Base):
    __tablename__ = "crawl_job_items"
    __table_args__ = (
        UniqueConstraint(
            "job_id",
            "keyword",
            name="uq_crawl_job_item"
        ),
        {"schema": "core"},
    )

    id = Column(Integer, primary_key=True)

    job_id = Column(
        Integer,
        ForeignKey("core.crawl_jobs.id"),
        nullable=False
    )

    product_group = Column(String(100), nullable=False)
    keyword = Column(String(255), nullable=False)

    status = Column(String(50), default="pending")  # pending, running, done, failed
    error = Column(Text, nullable=True)

    result_count = Column(Integer, default=0)

    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)

    job = relationship("CrawlJob")
