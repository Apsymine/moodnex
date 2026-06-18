from __future__ import annotations

import random
import sys
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import List


sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.security import get_password_hash  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import AdsMetric, DailyMetric, Insight, LocalMetric, Location, Tenant, User  # noqa: E402


DEMO_EMAIL = "demo@moodnex.com"
DEMO_PASSWORD = "Password123!"
DEMO_COMPANY_NAME = "Moodnex Demo Group"
DEMO_LOCATION_PREFIX = "Moodnex Demo"
PLATFORMS = ["google_ads", "meta_ads"]


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def ratio(numerator, denominator) -> Decimal:
    denominator_decimal = Decimal(denominator)
    if denominator_decimal == 0:
        return Decimal("0.0000")
    return (Decimal(numerator) / denominator_decimal).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def get_or_create_demo_tenant(db) -> Tenant:
    user = db.query(User).filter(User.email == DEMO_EMAIL).first()
    if user is not None:
        tenant = db.query(Tenant).filter(Tenant.id == user.tenant_id).first()
        if tenant is not None:
            tenant.name = DEMO_COMPANY_NAME
            tenant.industry = "Hospitality"
            user.hashed_password = get_password_hash(DEMO_PASSWORD)
            user.full_name = "Moodnex Demo Admin"
            user.role = "admin"
            user.is_active = True
            db.commit()
            return tenant

    tenant = db.query(Tenant).filter(Tenant.name == DEMO_COMPANY_NAME).first()
    if tenant is None:
        tenant = Tenant(name=DEMO_COMPANY_NAME, industry="Hospitality", plan="starter")
        db.add(tenant)
        db.flush()

    user = User(
        tenant_id=tenant.id,
        email=DEMO_EMAIL,
        hashed_password=get_password_hash(DEMO_PASSWORD),
        full_name="Moodnex Demo Admin",
        role="admin",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(tenant)
    return tenant


def delete_existing_demo_data(db, tenant: Tenant) -> None:
    demo_location_ids = [
        row[0]
        for row in (
            db.query(Location.id)
            .filter(Location.tenant_id == tenant.id, Location.name.like(f"{DEMO_LOCATION_PREFIX}%"))
            .all()
        )
    ]
    if not demo_location_ids:
        return

    db.query(DailyMetric).filter(DailyMetric.tenant_id == tenant.id, DailyMetric.location_id.in_(demo_location_ids)).delete(
        synchronize_session=False
    )
    db.query(AdsMetric).filter(AdsMetric.tenant_id == tenant.id, AdsMetric.location_id.in_(demo_location_ids)).delete(
        synchronize_session=False
    )
    db.query(LocalMetric).filter(LocalMetric.tenant_id == tenant.id, LocalMetric.location_id.in_(demo_location_ids)).delete(
        synchronize_session=False
    )
    db.query(Insight).filter(Insight.tenant_id == tenant.id, Insight.location_id.in_(demo_location_ids)).delete(
        synchronize_session=False
    )
    db.query(Location).filter(Location.tenant_id == tenant.id, Location.id.in_(demo_location_ids)).delete(
        synchronize_session=False
    )
    db.commit()


def create_demo_locations(db, tenant: Tenant) -> List[Location]:
    locations_data = [
        ("Casablanca Maarif", "Casablanca", "Morocco"),
        ("Rabat Agdal", "Rabat", "Morocco"),
        ("Marrakech Gueliz", "Marrakech", "Morocco"),
        ("Tanger Marina", "Tangier", "Morocco"),
        ("Fes Medina", "Fes", "Morocco"),
        ("Agadir Bay", "Agadir", "Morocco"),
        ("Paris Opera", "Paris", "France"),
        ("Lyon Part-Dieu", "Lyon", "France"),
        ("Madrid Centro", "Madrid", "Spain"),
        ("Barcelona Eixample", "Barcelona", "Spain"),
    ]

    locations = []
    for index, (name, city, country) in enumerate(locations_data, start=1):
        location = Location(
            tenant_id=tenant.id,
            name=f"{DEMO_LOCATION_PREFIX} - {name}",
            brand="Moodnex Demo",
            city=city,
            country=country,
            website=f"https://demo-{index}.moodnex.com",
            ga4_property_id=f"GA4-DEMO-{index:03d}",
            google_ads_customer_id=f"ADS-DEMO-{index:03d}",
            meta_account_id=f"META-DEMO-{index:03d}",
            google_business_profile_id=f"GBP-DEMO-{index:03d}",
            is_active=True,
        )
        db.add(location)
        locations.append(location)

    db.commit()
    for location in locations:
        db.refresh(location)
    return locations


def seed_metrics(db, tenant: Tenant, locations: List[Location]) -> None:
    random.seed(20260521)
    end_date = date.today()
    start_date = end_date - timedelta(days=29)

    for location_index, location in enumerate(locations, start=1):
        size_factor = Decimal("0.75") + (Decimal(location_index) * Decimal("0.08"))
        for day_offset in range(30):
            metric_date = start_date + timedelta(days=day_offset)
            weekday_multiplier = Decimal("1.18") if metric_date.weekday() in (4, 5) else Decimal("1.00")

            sessions = int(random.randint(500, 8000) * size_factor * weekday_multiplier)
            sessions = max(500, min(sessions, 8000))
            users = int(sessions * random.uniform(0.58, 0.84))
            pageviews = int(sessions * random.uniform(1.6, 3.4))
            conversions = random.randint(5, min(250, max(6, int(sessions * 0.055))))
            revenue = money(random.uniform(1000, 50000))
            spend = money(random.uniform(100, 8000))
            ads_conversions = random.randint(3, min(180, max(4, int(conversions * random.uniform(0.35, 0.85)))))
            impressions = random.randint(12000, 240000)
            clicks = random.randint(max(ads_conversions, 80), max(ads_conversions + 1, int(impressions * 0.08)))
            views = random.randint(700, 22000)
            calls = random.randint(15, 420)
            website_clicks = random.randint(40, 1400)
            directions = random.randint(25, 900)
            reviews_count = random.randint(0, 9)
            average_rating = money(random.uniform(4.0, 4.9))

            db.add(
                DailyMetric(
                    tenant_id=tenant.id,
                    location_id=location.id,
                    date=metric_date,
                    source="mock_ga4",
                    sessions=sessions,
                    users=users,
                    pageviews=pageviews,
                    conversions=conversions,
                    revenue=revenue,
                    conversion_rate=ratio(conversions, sessions),
                )
            )
            db.add(
                AdsMetric(
                    tenant_id=tenant.id,
                    location_id=location.id,
                    date=metric_date,
                    platform=random.choice(PLATFORMS),
                    campaign_name=f"{location.city} acquisition",
                    impressions=impressions,
                    clicks=clicks,
                    spend=spend,
                    conversions=ads_conversions,
                    cpa=ratio(spend, ads_conversions),
                    roas=ratio(revenue, spend),
                )
            )
            db.add(
                LocalMetric(
                    tenant_id=tenant.id,
                    location_id=location.id,
                    date=metric_date,
                    views=views,
                    calls=calls,
                    website_clicks=website_clicks,
                    directions=directions,
                    reviews_count=reviews_count,
                    average_rating=average_rating,
                )
            )

    db.commit()


def main() -> None:
    db = SessionLocal()
    try:
        tenant = get_or_create_demo_tenant(db)
        delete_existing_demo_data(db, tenant)
        locations = create_demo_locations(db, tenant)
        seed_metrics(db, tenant, locations)
        print("Mock data seeded successfully.")
        print(f"Tenant: {tenant.name}")
        print(f"Demo login: {DEMO_EMAIL} / {DEMO_PASSWORD}")
        print(f"Locations: {len(locations)}")
        print("Metric days per location: 30")
    finally:
        db.close()


if __name__ == "__main__":
    main()
