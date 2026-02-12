from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text, BigInteger
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class HoldingsTypeConfig(Base):
    __tablename__ = "holdings_type_config"

    holdings_type_config_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    holdings_type_name: Mapped[str] = mapped_column(String(100))
    holdings_type_desc: Mapped[Optional[str]] = mapped_column(String(500))
    notes: Mapped[Optional[str]] = mapped_column(String(1000))
    
    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class HoldingsClassConfig(Base):
    __tablename__ = "holdings_class_config"
    
    holdings_class_config_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    holdings_class_name: Mapped[str] = mapped_column(String(100))
    holdings_class_desc: Mapped[Optional[str]] = mapped_column(String(500))
    notes: Mapped[Optional[str]] = mapped_column(String(1000))

    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class HoldingsEventsConfig(Base):
    __tablename__ = "holdings_events_config"

    holdings_events_config_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    holdings_events_name: Mapped[str] = mapped_column(String(150))
    holdings_event_desc: Mapped[Optional[str]] = mapped_column(String(500))
    event_calc_type: Mapped[Optional[str]] = mapped_column(String(20))
    default_sign: Mapped[Optional[int]] = mapped_column(BigInteger) # SMALLINT mapped to int
    notes: Mapped[Optional[str]] = mapped_column(String(1000))

    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class HoldingsTypeClassEventConfig(Base):
    __tablename__ = "holdings_type_class_event_config"

    holdings_type_class_event_config_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    holdings_tce_config_name: Mapped[Optional[str]] = mapped_column(String(200)) # Derived?
    
    holdings_type_config_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("holdings_type_config.holdings_type_config_id"))
    holdings_class_config_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("holdings_class_config.holdings_class_config_id"))
    holdings_events_config_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("holdings_events_config.holdings_events_config_id"))
    
    event_calc_type: Mapped[Optional[str]] = mapped_column(String(20))
    default_sign: Mapped[Optional[int]] = mapped_column(BigInteger) # DB says smallint, but mapping to int/BigInt is fine for ORM
    
    is_active: Mapped[Optional[str]] = mapped_column(String(1))
    notes: Mapped[Optional[str]] = mapped_column(String(1000))

    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    holdings_type: Mapped["HoldingsTypeConfig"] = relationship()
    holdings_class: Mapped["HoldingsClassConfig"] = relationship()
    holdings_event: Mapped["HoldingsEventsConfig"] = relationship()


class Holding(Base):
    __tablename__ = "holdings"

    holdings_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    holdings_name: Mapped[str] = mapped_column(String(250))
    
    holdings_type_config_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("holdings_type_config.holdings_type_config_id"))
    holdings_class_config_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("holdings_class_config.holdings_class_config_id"))
    account_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("account.account_id"))
    
    description: Mapped[Optional[str]] = mapped_column(String(2000))
    start_date: Mapped[Optional[date]] = mapped_column(Date)
    location: Mapped[Optional[str]] = mapped_column(String(500))
    fully_paid: Mapped[Optional[str]] = mapped_column(String(1))
    expected_closure_date: Mapped[Optional[date]] = mapped_column(Date)
    actual_closure_date: Mapped[Optional[date]] = mapped_column(Date)
    is_active: Mapped[Optional[str]] = mapped_column(String(1))
    
    holdings_associated_with: Mapped[Optional[int]] = mapped_column(BigInteger) # Self-referencing FK?
    
    notes: Mapped[Optional[str]] = mapped_column(String(1000))

    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    holdings_type: Mapped["HoldingsTypeConfig"] = relationship()
    holdings_class: Mapped["HoldingsClassConfig"] = relationship()
    account: Mapped["Account"] = relationship()


class HoldingsEvent(Base):
    __tablename__ = "holdings_events"

    holdings_events_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    holdings_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("holdings.holdings_id"))
    
    event_date: Mapped[Optional[date]] = mapped_column(Date)
    description: Mapped[Optional[str]] = mapped_column(String(2000))
    
    holdings_type_class_event_config_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("holdings_type_class_event_config.holdings_type_class_event_config_id"))
    holdings_events_config_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("holdings_events_config.holdings_events_config_id"))
    
    input_currency: Mapped[Optional[str]] = mapped_column(String(10))
    input_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))
    amount_usd: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))
    amount_inr: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))
    
    status: Mapped[Optional[str]] = mapped_column(String(50))
    notes: Mapped[Optional[str]] = mapped_column(String(1000))

    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    holding: Mapped["Holding"] = relationship()
    type_class_event_config: Mapped["HoldingsTypeClassEventConfig"] = relationship()
    events_config: Mapped["HoldingsEventsConfig"] = relationship()


class HoldingsEventsStaging(Base):
    __tablename__ = "holdings_events_staging"

    holdings_events_staging_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    
    event_date: Mapped[Optional[date]] = mapped_column(Date)
    holdings_name: Mapped[Optional[str]] = mapped_column(String(250))
    holdings_events_name: Mapped[Optional[str]] = mapped_column(String(150))
    
    input_currency: Mapped[Optional[str]] = mapped_column(String(10))
    input_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))
    
    description: Mapped[Optional[str]] = mapped_column(String(2000))
    status: Mapped[Optional[str]] = mapped_column(String(50))
    notes: Mapped[Optional[str]] = mapped_column(String(1000))

    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class HoldingsEventsStagingArchive(Base):
    __tablename__ = "holdings_events_staging_archive"

    holdings_events_staging_archive_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True) # inferred
    
    event_date: Mapped[Optional[date]] = mapped_column(Date)
    holdings_name: Mapped[Optional[str]] = mapped_column(String(250))
    holdings_events_name: Mapped[Optional[str]] = mapped_column(String(150))
    
    input_currency: Mapped[Optional[str]] = mapped_column(String(10))
    input_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))
    
    description: Mapped[Optional[str]] = mapped_column(String(2000))
    status: Mapped[Optional[str]] = mapped_column(String(50))
    notes: Mapped[Optional[str]] = mapped_column(String(1000))

    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class Account(Base):
    __tablename__ = "account"

    account_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    account_name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    bank_name: Mapped[Optional[str]] = mapped_column(String(255))
    account_type: Mapped[Optional[str]] = mapped_column(String(100))
    account_number: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    open_date: Mapped[Optional[date]] = mapped_column(Date)
    active: Mapped[Optional[str]] = mapped_column(String(20))
    location: Mapped[Optional[str]] = mapped_column(String(255))
    currency: Mapped[Optional[str]] = mapped_column(String(10))
    close_date: Mapped[Optional[date]] = mapped_column(Date)
    notes: Mapped[Optional[str]] = mapped_column(String(2000))

    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships (optional; handy for future)
    transaction_entries: Mapped[list["TransactionEntry"]] = relationship(
        back_populates="account_rel", primaryjoin="Account.account_id==foreign(TransactionEntry.account_id)", viewonly=True
    )
    transaction_types: Mapped[list["TransactionType"]] = relationship(
        back_populates="account_rel", primaryjoin="Account.account_id==foreign(TransactionType.account_id)", viewonly=True
    )
    # AcctTDCRMOverrideMapConfig relationship
    # No back_populates needed on Account side unless we add it, but 'account_rel' on Override side exists.


class Staging(Base):
    __tablename__ = "transaction_staging"

    transaction_staging_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    batch_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    file_name: Mapped[Optional[str]] = mapped_column(String(500))
    account_name: Mapped[Optional[str]] = mapped_column(String(255))
    currency: Mapped[Optional[str]] = mapped_column(String(10))
    transaction_date: Mapped[Optional[date]] = mapped_column(Date)

    credit_debit: Mapped[Optional[str]] = mapped_column(String(20))
    description: Mapped[Optional[str]] = mapped_column(String(255))
    transaction_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))
    balance: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))

    processed_status: Mapped[Optional[str]] = mapped_column(String(50))
    prediction_percentage: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))

    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class StagingArchive(Base):
    __tablename__ = "transaction_staging_archive"

    # You added UNIQUE(staging_id) in DB; we model it as PK for ORM convenience.
    transaction_staging_archive_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)

    batch_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    file_name: Mapped[Optional[str]] = mapped_column(String(500))
    account_name: Mapped[Optional[str]] = mapped_column(String(255))
    currency: Mapped[Optional[str]] = mapped_column(String(10))
    transaction_date: Mapped[Optional[date]] = mapped_column(Date)

    credit_debit: Mapped[Optional[str]] = mapped_column(String(20))
    description: Mapped[Optional[str]] = mapped_column(String(255))
    transaction_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))
    balance: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))

    processed_status: Mapped[Optional[str]] = mapped_column(String(50))
    prediction_percentage: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))

    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class TransactionEntry(Base):
    __tablename__ = "transaction_entries"

    transaction_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    account_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("account.account_id"), nullable=True)
    # account_name removed per user request 

    currency: Mapped[Optional[str]] = mapped_column(String(10))
    transaction_date: Mapped[Optional[date]] = mapped_column(Date)
    transaction_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))
    usd_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))
    inr_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))

    category: Mapped[Optional[str]] = mapped_column(String(255))
    sub_category: Mapped[Optional[str]] = mapped_column(String(255))
    role: Mapped[Optional[str]] = mapped_column(String(255))
    sub_role: Mapped[Optional[str]] = mapped_column(String(255))
    description: Mapped[Optional[str]] = mapped_column(String(255))
    short_description: Mapped[Optional[str]] = mapped_column(String(255))

    segment: Mapped[Optional[str]] = mapped_column(String(255))
    notes: Mapped[Optional[str]] = mapped_column(String(2000))
    processed_status: Mapped[Optional[str]] = mapped_column(String(50))

    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    @property
    def account_name(self):
        return self.account_rel.account_name if self.account_rel else None

    account_rel: Mapped["Account"] = relationship(back_populates="transaction_entries", viewonly=True, primaryjoin="Account.account_id==foreign(TransactionEntry.account_id)")


class TransactionType(Base):
    __tablename__ = "acct_tran_desc_category_role_map_config"

    acct_tran_desc_category_role_map_config_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    account_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("account.account_id"), nullable=True)
    # account_name removed per user request

    category: Mapped[Optional[str]] = mapped_column(String(255))
    subcategory: Mapped[Optional[str]] = mapped_column(String(255))
    role: Mapped[Optional[str]] = mapped_column(String(255))
    sub_role: Mapped[Optional[str]] = mapped_column(String(255))
    description: Mapped[Optional[str]] = mapped_column(String(2000))
    short_description: Mapped[Optional[str]] = mapped_column(String(2000))
    notes: Mapped[Optional[str]] = mapped_column(String(2000))

    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    account_rel: Mapped["Account"] = relationship(back_populates="transaction_types", viewonly=True, primaryjoin="Account.account_id==foreign(TransactionType.account_id)")

    @property
    def transaction_type_id(self):
        return self.acct_tran_desc_category_role_map_config_id

    @property
    def account_name(self):
        return self.account_rel.account_name if self.account_rel else None


class CategoryMappingConfig(Base):
    __tablename__ = "category_mapping_config"

    category_mapping_config_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    category: Mapped[str] = mapped_column(String(255), nullable=False)
    subcategory: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[Optional[str]] = mapped_column(String(255))
    sub_role: Mapped[Optional[str]] = mapped_column(String(255))
    active: Mapped[Optional[str]] = mapped_column(String(20), default="Y")
    notes: Mapped[Optional[str]] = mapped_column(String(2000))

    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class ExchangeRate(Base):
    __tablename__ = "exchange_rates"

    exchange_rates_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    
    # Stores date (1st of month)
    rate_period: Mapped[date] = mapped_column(Date, nullable=False) 
    
    from_currency: Mapped[str] = mapped_column(String(10), nullable=False)
    to_currency: Mapped[str] = mapped_column(String(10), nullable=False)
    conversion_factor: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    
    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class AcctTDCRMOverrideMapConfig(Base):
    __tablename__ = "acct_tdcrm_override_map_config"

    acct_tdcrm_override_map_config_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    account_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("account.account_id"), nullable=True)
    # account_name removed per user request
    
    account_rel: Mapped["Account"] = relationship(viewonly=True, primaryjoin="Account.account_id==foreign(AcctTDCRMOverrideMapConfig.account_id)")
    transaction_date: Mapped[Optional[date]] = mapped_column(Date)
    description: Mapped[Optional[str]] = mapped_column(String(2000))

    # Overrides
    category: Mapped[Optional[str]] = mapped_column(String(255))
    subcategory: Mapped[Optional[str]] = mapped_column(String(255))
    role: Mapped[Optional[str]] = mapped_column(String(255))
    sub_role: Mapped[Optional[str]] = mapped_column(String(255))
    
    short_description: Mapped[Optional[str]] = mapped_column(String(255))

    notes: Mapped[Optional[str]] = mapped_column(String(2000))

    created_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated_dttm: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    @property
    def account_name(self):
        return self.account_rel.account_name if self.account_rel else None
