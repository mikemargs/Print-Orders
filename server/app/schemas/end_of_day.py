from decimal import Decimal
from typing import Annotated

from pydantic import Field

from .assets import StrictBody

Count = Annotated[int, Field(strict=True, ge=0, le=1_000_000_000)]
Money = Annotated[Decimal, Field(ge=0, le=Decimal('999999999.99'), max_digits=11, decimal_places=2, allow_inf_nan=False)]
Initials = Annotated[str, Field(max_length=20)]


class DayTotals(StrictBody):
    mon_fri: Count | None = None
    sat: Count | None = None
    sun: Count | None = None


class CMSTotals(StrictBody):
    ups_ground: DayTotals = Field(default_factory=DayTotals)
    ups_air: DayTotals = Field(default_factory=DayTotals)
    ups_three_day: DayTotals = Field(default_factory=DayTotals)
    ups_dropoffs: DayTotals = Field(default_factory=DayTotals)
    amazon_consolidated: DayTotals = Field(default_factory=DayTotals)
    high_values: DayTotals = Field(default_factory=DayTotals)
    post_office: DayTotals = Field(default_factory=DayTotals)


class PackageTotals(StrictBody):
    ups: DayTotals = Field(default_factory=DayTotals)
    amazon: DayTotals = Field(default_factory=DayTotals)
    post_office: DayTotals = Field(default_factory=DayTotals)
    fed_ex: DayTotals = Field(default_factory=DayTotals)


class TaskInitials(StrictBody):
    garbage_removal: Initials = ''
    sanitize_counters: Initials = ''
    air_tracking_am: Initials = ''
    air_tracking_pm: Initials = ''
    access_point_returns: Initials = ''
    clean_floors: Initials = ''
    amazon_bags: Initials = ''
    rfid_printers: Initials = ''
    retail_rack: Initials = ''


class SupplyLine(StrictBody):
    item: str = Field(default='', max_length=200)
    quantity: str = Field(default='', max_length=120)


class RegisterDeposit(StrictBody):
    cash: Money | None = None
    checks: Money | None = None


class DepositTotals(RegisterDeposit):
    total: Money | None = None


class AdditionalItems(StrictBody):
    cash_bags: Count | None = None
    coin_bags: Count | None = None
    stamp_books: Count | None = None
    mailbox_notices: Count | None = None


class SalesTotals(StrictBody):
    register_1: Money | None = None
    register_2: Money | None = None
    register_3: Money | None = None
    final_total: Money | None = None


class EndOfDayData(StrictBody):
    cms: CMSTotals = Field(default_factory=CMSTotals)
    packages: PackageTotals = Field(default_factory=PackageTotals)
    tasks: TaskInitials = Field(default_factory=TaskInitials)
    supplies: list[SupplyLine] = Field(default_factory=lambda: [SupplyLine() for _ in range(4)], min_length=4, max_length=4)
    register_deposits: list[RegisterDeposit] = Field(default_factory=lambda: [RegisterDeposit() for _ in range(3)], min_length=3, max_length=3)
    deposit: DepositTotals = Field(default_factory=DepositTotals)
    person_responsible: str = Field(default='', max_length=120)
    additional: AdditionalItems = Field(default_factory=AdditionalItems)
    sales: SalesTotals = Field(default_factory=SalesTotals)


class EndOfDaySave(StrictBody):
    version: int = Field(strict=True, ge=0)
    data: EndOfDayData
