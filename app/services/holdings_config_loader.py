import logging
import pandas as pd
import yaml
import re
from typing import Dict, Any, List, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import select, func, text
from datetime import datetime

from app.models import (
    HoldingsTypeConfig,
    HoldingsClassConfig,
    HoldingsEventsConfig,
    HoldingsTypeClassEventConfig
)

logger = logging.getLogger(__name__)

def load_yaml_config(path: str) -> Dict[str, Any]:
    with open(path, 'r') as f:
        return yaml.safe_load(f)

def clean_text(s: Any, uppercase: bool = False) -> Any:
    if pd.isna(s) or s is None:
        return None
    
    # Handle float-as-int (e.g. 1.0 -> 1) to avoid "1.0" string
    if isinstance(s, float) and s.is_integer():
        s = int(s)
        
    s_str = str(s).strip()
    
    # Explicitly check for "nan" string which can happen if CSV has literals or pandas glitch
    if s_str == "" or s_str.lower() == "nan":
        return None

    s_str = re.sub(r'\s+', ' ', s_str)
    
    if uppercase:
        s_str = s_str.upper()
        
    return s_str

def normalize_df(df: pd.DataFrame, table_config: Dict[str, Any], global_normalization: Dict[str, Any]) -> pd.DataFrame:
    # Rename columns based on mapping
    col_map = {v: k for k, v in table_config.get("columns", {}).items()}
    
    # Strip whitespace from headers
    df.columns = [c.strip() for c in df.columns]
    
    # Check required columns
    required = table_config.get("required_columns", [])
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")
        
    df = df.rename(columns=col_map)
    
    # Apply normalization
    uppercase_names = global_normalization.get("uppercase_names", False)
    
    # Apply normalization (cleaning) to ALL columns
    uppercase_names = global_normalization.get("uppercase_names", False)
    
    for col in df.columns:
        # Uppercase only if enabled and column seems to be a 'name' column
        should_upper = uppercase_names and "_name" in col
        df[col] = df[col].apply(lambda x: clean_text(x, uppercase=should_upper))
        
    # Apply defaults
    defaults = table_config.get("defaults", {})
    for col, val in defaults.items():
        if col not in df.columns:
            df[col] = val
        else:
            df[col] = df[col].fillna(val)
            
    # Final cleanup: ensure no NaN/NaT remain (convert to None for DB)
    df = df.where(pd.notnull(df), None)
            
    return df

def sanitize_data_dict(d: Dict[str, Any]) -> Dict[str, Any]:
    """Final safety check to remove any lingering 'NaN' strings or float NaNs."""
    for k, v in d.items():
        # Check for float NaN / numpy NaN
        if pd.isna(v):
            d[k] = None
        elif isinstance(v, str) and v.lower() == 'nan':
            d[k] = None
        elif v == "":
            d[k] = None
    return d

def load_simple_config_table(
    db: Session,
    csv_path: str,
    table_name: str,
    config: Dict[str, Any],
    dry_run: bool = False,
    truncate: bool = False
) -> Dict[str, Any]:
    
    table_conf = config["tables"][table_name]
    
    # Use dtype=str and fillna("") to avoid NaN issues
    # Added engine='python' for more robust handling of separators if needed, but default c engine is usually valid.
    # We stick to default engine but strict string typing.
    df = pd.read_csv(csv_path, dtype=str).fillna("")
    
    logger.info(f"Loaded {len(df)} rows from {csv_path}. Columns: {list(df.columns)}")
    
    df = normalize_df(df, table_conf, config.get("normalization", {}))
    
    # Map table_name to Model
    model_map = {
        "holdings_type_config": (HoldingsTypeConfig, "holdings_type_name"),
        "holdings_class_config": (HoldingsClassConfig, "holdings_class_name"),
        "holdings_events_config": (HoldingsEventsConfig, "holdings_events_name"),
    }
    
    Model, unique_col = model_map[table_name]
    
    stats = {
        "file": csv_path,
        "rows_in_file": len(df),
        "inserted": 0,
        "updated": 0,
        "skipped": 0,
        "failed": 0,
        "dry_run": dry_run
    }
    
    if truncate and not dry_run:
        logger.info(f"Truncating {table_name}...")
        db.execute(text(f"TRUNCATE TABLE {table_name} RESTART IDENTITY CASCADE"))
        db.commit() # Ensure truncate is committed before proceeding
    
    # Load existing
    existing_map = {}
    if not truncate:
        objs = db.scalars(select(Model)).all()
        for o in objs:
            key = getattr(o, unique_col)
            existing_map[key] = o
            
    for i, row in df.iterrows():
        key_val = row[unique_col]
        if not key_val:
            stats["skipped"] += 1
            continue
            
        data = row.to_dict()
        data = sanitize_data_dict(data)
        
        # Check diff
        if key_val in existing_map:
            obj = existing_map[key_val]
            changed = False
            for k, v in data.items():
                if k == unique_col: continue
                if hasattr(obj, k):
                    current_v = getattr(obj, k)
                    # Convert DB None to None for comparison? (Usually usually match)
                    if current_v != v:
                        if not dry_run:
                            setattr(obj, k, v)
                        changed = True
            
            if changed:
                stats["updated"] += 1
                if not dry_run:
                    obj.last_updated_dttm = datetime.utcnow()
            else:
                stats["skipped"] += 1 
        else:
            # Insert
            if not dry_run:
                obj = Model(**data)
                db.add(obj)
            stats["inserted"] += 1
            
    if not dry_run:
        db.commit()
        
    return stats

def load_rules_config_table(
    db: Session,
    csv_path: str,
    config: Dict[str, Any],
    dry_run: bool = False,
    truncate: bool = False
) -> Dict[str, Any]:
    
    table_name = "holdings_type_class_event_config"
    table_conf = config["tables"][table_name]
    table_conf = config["tables"][table_name]
    # Use dtype=str and fillna("") to avoid NaN issues
    df = pd.read_csv(csv_path, dtype=str).fillna("")
    df = normalize_df(df, table_conf, config.get("normalization", {}))
    
    stats = {
        "file": csv_path,
        "rows_in_file": len(df),
        "inserted": 0,
        "updated": 0,
        "skipped": 0,
        "failed": 0,
        "dry_run": dry_run
    }
    
    if truncate and not dry_run:
        db.execute(text(f"TRUNCATE TABLE {table_name} RESTART IDENTITY CASCADE"))
        db.commit()

    # Load lookup maps
    types = {x.holdings_type_name: x.holdings_type_config_id for x in db.scalars(select(HoldingsTypeConfig)).all()}
    classes = {x.holdings_class_name: x.holdings_class_config_id for x in db.scalars(select(HoldingsClassConfig)).all()}
    events = {x.holdings_events_name: x.holdings_events_config_id for x in db.scalars(select(HoldingsEventsConfig)).all()}
    
    # Existing rules for upsert
    # Key is (type_id, class_id, event_id) OR config name.
    # Prompt says: "unique triple... OR config name"
    # I'll build a map by triple since that's strict, and also map by name?
    # If a rule with same name exists but different triple, it's a conflict or rename.
    # Let's assume unique triple is the primary identity, name is just a property.
    # Actually DB constraint says `uq_tce_triple UNIQUE (type, class, event)`.
    # And `holdings_tce_config_name UNIQUE`.
    # So we have two unique keys.
    # I'll index by triple.
    
    existing_map = {}
    if not truncate:
        objs = db.scalars(select(HoldingsTypeClassEventConfig)).all()
        for o in objs:
            k = (o.holdings_type_config_id, o.holdings_class_config_id, o.holdings_events_config_id)
            existing_map[k] = o

    for _, row in df.iterrows():
        # Resolve FKs
        t_name = row.get("holdings_type_name")
        c_name = row.get("holdings_class_name")
        e_name = row.get("holdings_events_name")
        
        if t_name not in types:
            logger.error(f"Missing Type: {t_name}")
            stats["failed"] += 1
            continue
        if c_name not in classes:
            logger.error(f"Missing Class: {c_name}")
            stats["failed"] += 1
            continue
        if e_name not in events:
            logger.error(f"Missing Event: {e_name}")
            stats["failed"] += 1
            continue
            
        t_id, c_id, e_id = types[t_name], classes[c_name], events[e_name]
        
        triple_key = (t_id, c_id, e_id)
        
        data = row.to_dict()
        # Drop logic-only name columns
        data.pop("holdings_type_name", None)
        data.pop("holdings_class_name", None)
        data.pop("holdings_events_name", None)
        
        data["holdings_type_config_id"] = t_id
        data["holdings_class_config_id"] = c_id
        data["holdings_events_config_id"] = e_id
        
        # Ensure default_sign is integer if present (it comes as string from clean_text/read_csv)
        ds = data.get("default_sign")
        if ds is not None and str(ds).strip() != "":
            try:
                data["default_sign"] = int(float(ds))
            except:
                data["default_sign"] = None
        
        data = sanitize_data_dict(data)
        
        if triple_key in existing_map:
            # Update
            obj = existing_map[triple_key]
            changed = False
            for k, v in data.items():
                if hasattr(obj, k):
                    curr = getattr(obj, k)
                    # Strict eq check might fail on float vs Decimal.
                    # Ignore fine-grained check for now or cast?
                    # Let's trust SQLAlchemy or simple check.
                    # Special check for NaN/None
                    if v is None and curr is not None:
                        if not dry_run: setattr(obj, k, None)
                        changed = True
                    elif v is not None:
                        if curr != v: # Might need str conversion for Decimals
                            if not dry_run: setattr(obj, k, v)
                            changed = True
            
            if changed:
                stats["updated"] += 1
                if not dry_run: obj.last_updated_dttm = datetime.utcnow()
            else:
                stats["skipped"] += 1
        else:
            # Insert
            if not dry_run:
                obj = HoldingsTypeClassEventConfig(**data)
                db.add(obj)
            stats["inserted"] += 1
            
    if not dry_run:
        db.commit()
        
    return stats
